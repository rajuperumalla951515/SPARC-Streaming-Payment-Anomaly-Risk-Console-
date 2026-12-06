import { Activity, CircleAlert, Radio, ShieldCheck, Zap } from "lucide-react";

const scenarios = [
  ["impossible_travel", "Impossible travel"],
  ["mule_ring", "Mule ring"],
  ["smurfing_burst", "Smurfing burst"],
  ["dirty_etl_storm", "Dirty ETL storm"],
  ["traffic/start", "Start traffic"],
  ["traffic/stop", "Stop traffic"],
];

interface Props {
  wsConnected: boolean;
  auditValid: boolean | null;
  onSimulate: (scenario: string) => void;
}

export default function HeaderBar({ wsConnected, auditValid, onSimulate }: Props) {
  return <header className="border-b border-slate-800 bg-[#0b1120] px-6 py-4">
    <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <div className="grid h-11 w-11 place-items-center rounded-xl bg-emerald-500/10 text-emerald-400"><Activity size={23} /></div>
        <div><h1 className="text-xl font-bold tracking-[0.18em] text-white">SPARC</h1><p className="text-xs text-slate-400">Streaming Payment Anomaly &amp; Risk Console</p></div>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-[10px] font-semibold tracking-wider">
        <span className="flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-emerald-400"><Radio size={13} /> REDPANDA STREAM: ACTIVE</span>
        <span className={`flex items-center gap-1.5 rounded-full border px-3 py-2 ${auditValid === true ? "border-emerald-500/20 bg-emerald-500/5 text-emerald-400" : "border-amber-500/20 bg-amber-500/5 text-amber-300"}`}><ShieldCheck size={13} /> AUDIT: {auditValid === true ? "VERIFIED" : "CHECKING"}</span>
        <span className={`flex items-center gap-1.5 rounded-full border px-3 py-2 ${wsConnected ? "border-emerald-500/20 bg-emerald-500/5 text-emerald-400" : "border-amber-500/20 bg-amber-500/5 text-amber-300"}`}><CircleAlert size={13} /> WS: {wsConnected ? "CONNECTED" : "RECONNECTING"}</span>
      </div>
    </div>
    <div className="mx-auto mt-4 flex max-w-[1600px] flex-wrap items-center gap-2">
      <span className="mr-1 flex items-center gap-1 text-[10px] font-bold uppercase tracking-widest text-slate-500"><Zap size={12} /> Inject scenario</span>
      {scenarios.map(([key, label]) => <button key={key} onClick={() => onSimulate(key)} className="rounded-md border border-slate-700 px-3 py-1.5 text-xs text-slate-300 transition hover:border-emerald-500/60 hover:text-emerald-300">{label}</button>)}
    </div>
  </header>;
}
