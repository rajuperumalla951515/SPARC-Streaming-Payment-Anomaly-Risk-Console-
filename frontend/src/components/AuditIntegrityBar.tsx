import { ShieldCheck, ShieldX } from "lucide-react";

interface Props { valid: boolean | null; verifiedRecords: number; }
export default function AuditIntegrityBar({ valid, verifiedRecords }: Props) {
  const good = valid === true;
  return <div className={`flex items-center justify-between rounded-lg border px-4 py-3 ${good ? "border-emerald-500/20 bg-emerald-500/5" : "border-amber-500/20 bg-amber-500/5"}`}>
    <div className="flex items-center gap-2">{good ? <ShieldCheck size={16} className="text-emerald-400" /> : <ShieldX size={16} className="text-amber-300" />}<span className={`text-xs font-semibold ${good ? "text-emerald-300" : "text-amber-200"}`}>SHA-256 audit chain {good ? "verified" : "checking"}</span></div>
    <span className="mono text-[10px] text-slate-500">{verifiedRecords.toLocaleString()} records verified</span>
  </div>;
}
