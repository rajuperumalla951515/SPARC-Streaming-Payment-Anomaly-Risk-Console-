import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { GraphSummary, HourlyPoint } from "../types/sparc";

interface Props { graph: GraphSummary; hourly: HourlyPoint[]; }
export default function MuleGraphPanel({ graph, hourly }: Props) {
  const chartData = hourly.map((point) => ({ hour: new Date(point.hour).toLocaleTimeString([], { hour: "2-digit" }), alerts: point.alert_count }));
  return <section className="panel p-5">
    <div className="flex items-start justify-between"><div><h2 className="font-semibold text-white">Mule graph &amp; anomaly trend</h2><p className="mt-1 text-xs text-slate-500">Rolling in-memory graph · last 60 minutes</p></div><span className="rounded-full bg-emerald-500/10 px-2.5 py-1 text-[10px] text-emerald-300">{graph.nodes} entities</span></div>
    <div className="mt-4 flex gap-5 text-xs"><span className="text-slate-500">Edges <b className="ml-1 text-slate-200">{graph.edges}</b></span><span className="text-slate-500">Top hub degree <b className="ml-1 text-amber-300">{graph.hubs[0]?.in_degree ?? 0}</b></span></div>
    <div className="mt-4 h-40">
      <ResponsiveContainer width="100%" height="100%"><BarChart data={chartData}>
        <CartesianGrid stroke="#1f2937" vertical={false} />
        <XAxis dataKey="hour" tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
        <YAxis hide /><Tooltip contentStyle={{ background: "#111827", border: "1px solid #334155", borderRadius: 8, color: "#e5e7eb" }} />
        <Bar dataKey="alerts" fill="#10b981" radius={[4, 4, 0, 0]} />
      </BarChart></ResponsiveContainer>
    </div>
    <div className="mt-4 border-t border-slate-800 pt-3">
      <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-500">High fan-in hubs</div>
      {graph.hubs.length ? graph.hubs.slice(0, 4).map((hub) => <div key={hub.entity} className="flex justify-between py-1 text-xs"><span className="mono text-slate-400">{hub.entity}…</span><span className="text-amber-300">{hub.in_degree} inflows</span></div>) : <div className="text-xs text-slate-600">No active high fan-in hubs</div>}
    </div>
  </section>;
}
