export type Verdict = "BLOCK" | "STEP_UP_AUTH" | "ALLOW";

export interface Alert {
  id: string;
  txn_id: string;
  created_at: string;
  sender_masked: string;
  receiver_masked: string;
  amount: number;
  verdict: Verdict;
  risk_score: number;
  reason_codes: string[];
  features: Record<string, number | string | boolean | string[]>;
  status: string;
}

export interface Summary {
  gross_volume: number;
  blocked_volume: number;
  active_alerts: number;
  processed: number;
  duplicates_dropped: number;
  p99_latency_ms: number;
}

export interface HourlyPoint {
  hour: string;
  transactions: number;
  alert_count: number;
}

export interface GraphSummary {
  nodes: number;
  edges: number;
  hubs: { entity: string; in_degree: number }[];
}
