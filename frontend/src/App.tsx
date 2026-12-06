import { useCallback, useEffect, useState } from "react";
import AlertInspector from "./components/AlertInspector";
import AuditIntegrityBar from "./components/AuditIntegrityBar";
import HeaderBar from "./components/HeaderBar";
import KpiRibbon from "./components/KpiRibbon";
import LiveAlertQueue from "./components/LiveAlertQueue";
import MuleGraphPanel from "./components/MuleGraphPanel";
import type { Alert, GraphSummary, HourlyPoint, Summary } from "./types/sparc";

const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const emptySummary: Summary = { gross_volume: 0, blocked_volume: 0, active_alerts: 0, processed: 0, duplicates_dropped: 0, p99_latency_ms: 0 };
const emptyGraph: GraphSummary = { nodes: 0, edges: 0, hubs: [] };

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API}/api/v1${path}`);
  if (!response.ok) throw new Error(`API request failed (${response.status}): ${path}`);
  return response.json() as Promise<T>;
}

export default function App() {
  const [summary, setSummary] = useState(emptySummary);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [selected, setSelected] = useState<Alert | null>(null);
  const [graph, setGraph] = useState(emptyGraph);
  const [hourly, setHourly] = useState<HourlyPoint[]>([]);
  const [audit, setAudit] = useState<{ valid: boolean; verified_records: number } | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [nextSummary, nextAlerts, nextGraph, nextHourly, nextAudit] = await Promise.all([
        fetchJson<Summary>("/analytics/summary"),
        fetchJson<Alert[]>("/alerts?limit=100"),
        fetchJson<GraphSummary>("/analytics/graph"),
        fetchJson<HourlyPoint[]>("/analytics/hourly"),
        fetchJson<{ valid: boolean; verified_records: number }>("/analytics/audit/verify"),
      ]);
      setSummary(nextSummary); setAlerts(nextAlerts); setGraph(nextGraph); setHourly(nextHourly); setAudit(nextAudit);
      setSelected((current) => current ? nextAlerts.find((alert) => alert.id === current.id) ?? current : nextAlerts[0] ?? null);
    } catch (error) {
      console.error("SPARC dashboard refresh failed", error);
    }
  }, []);

  useEffect(() => { void refresh(); const timer = window.setInterval(() => void refresh(), 5000); return () => window.clearInterval(timer); }, [refresh]);

  useEffect(() => {
    let socket: WebSocket;
    let retry: number;
    let closed = false;
    const connect = () => {
      socket = new WebSocket(`${API.replace(/^http/, "ws")}/ws/alerts`);
      socket.onopen = () => setWsConnected(true);
      socket.onclose = () => { setWsConnected(false); if (!closed) retry = window.setTimeout(connect, 1500); };
      socket.onerror = () => socket.close();
      socket.onmessage = (message) => {
        const alert = JSON.parse(message.data) as Alert;
        setAlerts((current) => [alert, ...current.filter((item) => item.id !== alert.id)].slice(0, 150));
        setSelected(alert);
        void refresh();
      };
    };
    connect();
    return () => { closed = true; window.clearTimeout(retry); socket?.close(); };
  }, [refresh]);

  const simulate = async (scenario: string) => {
    try {
      const response = await fetch(`${API}/api/v1/simulate/${scenario}`, { method: "POST" });
      if (!response.ok) throw new Error(`Scenario injection failed (${response.status})`);
      await response.json();
    } catch (error) { console.error("Scenario injection failed", error); }
  };
  const resolve = async (alert: Alert, action: "CONFIRM_FRAUD_FREEZE" | "MARK_FALSE_POSITIVE") => {
    try {
      const response = await fetch(`${API}/api/v1/alerts/${alert.id}/resolve`, {
        method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action, actor: "soc-analyst" }),
      });
      if (!response.ok) throw new Error(`Alert resolution failed (${response.status})`);
      await refresh();
    } catch (error) { console.error("Alert resolution failed", error); }
  };

  return <div className="min-h-screen bg-[#0b1120]">
    <HeaderBar wsConnected={wsConnected} auditValid={audit?.valid ?? null} onSimulate={(scenario) => void simulate(scenario)} />
    <main className="mx-auto max-w-[1600px] space-y-4 p-5 md:p-6">
      <KpiRibbon summary={summary} />
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.8fr)_minmax(360px,1fr)]">
        <LiveAlertQueue alerts={alerts} selected={selected} onSelect={setSelected} onResolve={(alert, action) => void resolve(alert, action)} />
        <aside className="space-y-4"><AlertInspector alert={selected} /><MuleGraphPanel graph={graph} hourly={hourly} /><AuditIntegrityBar valid={audit?.valid ?? null} verifiedRecords={audit?.verified_records ?? 0} /></aside>
      </div>
      <footer className="flex flex-wrap justify-between gap-2 pb-4 text-[10px] text-slate-600"><span>SPARC · Streaming UPI risk operations</span><span className="mono">{summary.processed.toLocaleString()} events scored</span></footer>
    </main>
  </div>;
}
