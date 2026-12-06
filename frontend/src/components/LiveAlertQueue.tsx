import { Check, Crosshair, Filter } from "lucide-react";
import { useMemo, useState } from "react";
import type { Alert } from "../types/sparc";

type FilterKey = "ALL" | "BLOCKED" | "STEP-UP" | "RESOLVED";
interface Props {
  alerts: Alert[];
  selected: Alert | null;
  onSelect: (alert: Alert) => void;
  onResolve: (alert: Alert, action: "CONFIRM_FRAUD_FREEZE" | "MARK_FALSE_POSITIVE") => void;
}
const tabs: FilterKey[] = ["ALL", "BLOCKED", "STEP-UP", "RESOLVED"];

export default function LiveAlertQueue({ alerts, selected, onSelect, onResolve }: Props) {
  const [filter, setFilter] = useState<FilterKey>("ALL");
  const visible = useMemo(() => alerts.filter((alert) => {
    if (filter === "BLOCKED") return alert.verdict === "BLOCK" && alert.status === "OPEN";
    if (filter === "STEP-UP") return alert.verdict === "STEP_UP_AUTH" && alert.status === "OPEN";
    if (filter === "RESOLVED") return alert.status !== "OPEN";
    return true;
  }), [alerts, filter]);
  return <section className="panel flex min-h-[580px] flex-col overflow-hidden">
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-5 py-4">
      <div><h2 className="font-semibold text-white">Real-time alert queue</h2><p className="mt-1 text-xs text-slate-500">Streaming risk decisions · newest first</p></div>
      <div className="flex items-center gap-1 rounded-lg bg-slate-900 p-1">{tabs.map((tab) => <button key={tab} onClick={() => setFilter(tab)} className={`rounded-md px-2.5 py-1.5 text-[10px] font-bold ${filter === tab ? "bg-slate-700 text-white" : "text-slate-500 hover:text-slate-200"}`}>{tab}</button>)}</div>
    </div>
    <div className="scrollbar flex-1 overflow-y-auto">
      {visible.length === 0 ? <div className="grid h-56 place-items-center text-sm text-slate-500"><div className="text-center"><Filter className="mx-auto mb-2 opacity-40" /><p>Waiting for high-risk events</p></div></div> :
        visible.map((alert) => <article key={alert.id} onClick={() => onSelect(alert)} className={`cursor-pointer border-b border-slate-800/80 px-5 py-4 transition hover:bg-slate-800/40 ${selected?.id === alert.id ? "bg-slate-800/50" : ""}`}>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2"><span className={`rounded px-2 py-0.5 text-[10px] font-bold ${alert.verdict === "BLOCK" ? "bg-rose-500/15 text-rose-400" : "bg-amber-500/15 text-amber-300"}`}>{alert.verdict === "STEP_UP_AUTH" ? "STEP-UP" : alert.verdict}</span><span className="mono text-[10px] text-slate-500">{new Date(alert.created_at).toLocaleTimeString()}</span></div>
              <div className="mt-2 truncate text-sm font-medium text-slate-200">{alert.sender_masked} <span className="text-slate-600">→</span> {alert.receiver_masked}</div>
              <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-slate-800"><div className={`h-full rounded-full ${alert.risk_score >= 80 ? "bg-rose-500" : "bg-amber-400"}`} style={{ width: `${alert.risk_score}%` }} /></div>
              <div className="mt-2 flex flex-wrap gap-1.5">{alert.reason_codes.map((reason) => <span key={reason} className="rounded border border-slate-700 px-2 py-0.5 text-[10px] text-slate-400">{reason.replaceAll("_", " ")}</span>)}</div>
            </div>
            <div className="text-right"><div className="mono text-sm text-white">₹{alert.amount.toLocaleString("en-IN")}</div><div className="mt-1 flex items-center justify-end gap-1 text-xs text-rose-300"><Crosshair size={12} /> Risk {alert.risk_score}</div></div>
          </div>
          {alert.status === "OPEN" && <div className="mt-3 flex gap-2">
            <button onClick={(event) => { event.stopPropagation(); onResolve(alert, "CONFIRM_FRAUD_FREEZE"); }} className="flex items-center gap-1 rounded border border-rose-500/30 px-2.5 py-1 text-[10px] font-semibold text-rose-300 hover:bg-rose-500/10"><Check size={12} /> Freeze account</button>
            <button onClick={(event) => { event.stopPropagation(); onResolve(alert, "MARK_FALSE_POSITIVE"); }} className="rounded border border-slate-700 px-2.5 py-1 text-[10px] text-slate-400 hover:text-white">False positive</button>
          </div>}
        </article>)}
    </div>
  </section>;
}
