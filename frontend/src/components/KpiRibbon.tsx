import { Activity, IndianRupee, ShieldAlert, Timer, CopyX } from "lucide-react";
import type { Summary } from "../types/sparc";

const money = (value: number) => `₹${value.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

export default function KpiRibbon({ summary }: { summary: Summary }) {
  const items = [
    { label: "Gross volume", value: money(summary.gross_volume), icon: IndianRupee, accent: "text-slate-100" },
    { label: "Fraud blocked", value: money(summary.blocked_volume), icon: ShieldAlert, accent: "text-rose-400" },
    { label: "Active alerts", value: summary.active_alerts.toLocaleString(), icon: Activity, accent: "text-amber-300" },
    { label: "ETL duplicates", value: summary.duplicates_dropped.toLocaleString(), icon: CopyX, accent: "text-sky-300" },
    { label: "Scoring latency", value: `${summary.p99_latency_ms.toFixed(1)} ms`, icon: Timer, accent: "text-emerald-300" },
  ];
  return <section className="grid grid-cols-2 gap-3 xl:grid-cols-5">
    {items.map(({ label, value, icon: Icon, accent }) => <article key={label} className="panel px-4 py-4">
      <div className="flex items-center justify-between text-xs text-slate-400"><span>{label}</span><Icon size={16} className={accent} /></div>
      <div className={`mono mt-3 text-xl font-medium ${accent}`}>{value}</div>
    </article>)}
  </section>;
}
