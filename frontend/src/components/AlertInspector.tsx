import { ArrowDownLeft, ArrowUpRight, MapPin, Smartphone } from "lucide-react";
import type { Alert } from "../types/sparc";

export default function AlertInspector({ alert }: { alert: Alert | null }) {
  if (!alert) return <section className="panel grid min-h-[240px] place-items-center p-5 text-center text-sm text-slate-500"><div><MapPin className="mx-auto mb-2 opacity-40" /><p>Select an alert to inspect its telemetry</p></div></section>;
  const features = alert.features;
  return <section className="panel p-5">
    <div className="flex items-start justify-between"><div><p className="text-[10px] font-bold uppercase tracking-widest text-slate-500">Alert inspector</p><h2 className="mt-1 font-semibold text-white">{alert.reason_codes.join(" · ").replaceAll("_", " ") || "Model anomaly"}</h2></div><span className="mono rounded bg-slate-900 px-2 py-1 text-xs text-rose-300">{alert.risk_score}/100</span></div>
    <div className="mt-5 grid grid-cols-2 gap-3">
      <div className="rounded-lg bg-slate-900/80 p-3"><div className="flex items-center gap-2 text-[10px] text-slate-500"><ArrowUpRight size={13} /> SENDER</div><div className="mt-2 truncate text-xs text-slate-200">{alert.sender_masked}</div></div>
      <div className="rounded-lg bg-slate-900/80 p-3"><div className="flex items-center gap-2 text-[10px] text-slate-500"><ArrowDownLeft size={13} /> RECEIVER</div><div className="mt-2 truncate text-xs text-slate-200">{alert.receiver_masked}</div></div>
    </div>
    <div className="mt-4 grid grid-cols-2 gap-y-3 border-t border-slate-800 pt-4 text-xs">
      <span className="text-slate-500">Amount</span><span className="mono text-right text-white">₹{alert.amount.toLocaleString("en-IN")}</span>
      <span className="text-slate-500">Geo distance</span><span className="mono flex items-center justify-end gap-1 text-right text-amber-300"><MapPin size={12} /> {Number(features.geo_distance_km ?? 0).toFixed(1)} km</span>
      <span className="text-slate-500">Geo speed</span><span className="mono text-right text-slate-200">{Number(features.geo_speed_kmh ?? 0).toFixed(0)} km/h</span>
      <span className="text-slate-500">Velocity (5m)</span><span className="mono text-right text-slate-200">{features.sender_txn_5m ?? 0} txns</span>
      <span className="text-slate-500">User baseline avg</span><span className="mono text-right text-slate-200">₹{Number(features.baseline_mean ?? 0).toLocaleString("en-IN")}</span>
      <span className="text-slate-500">Spend deviation</span><span className="mono text-right text-slate-200">{Number(features.spend_zscore ?? 0).toFixed(1)}σ</span>
      <span className="text-slate-500">Device</span><span className="flex items-center justify-end gap-1 text-slate-200"><Smartphone size={12} /> {features.new_device ? "New device" : "Known/unknown"}</span>
      <span className="text-slate-500">Model contributors</span><span className="text-right text-emerald-300">{Array.isArray(features.ml_contributors) ? features.ml_contributors.join(", ") : "—"}</span>
    </div>
  </section>;
}
