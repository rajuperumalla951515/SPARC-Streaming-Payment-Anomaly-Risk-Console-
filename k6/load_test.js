import http from "k6/http";
import { check } from "k6";
import { Counter, Rate, Trend } from "k6/metrics";

const accepted = new Counter("sparc_ingestion_accepted");
const failures = new Rate("sparc_ingestion_failures");
const latency = new Trend("sparc_ingestion_latency", true);
const baseUrl = __ENV.SPARC_URL || "http://localhost:8000";

export const options = {
  scenarios: {
    ingestion: {
      executor: "constant-arrival-rate",
      rate: 1000,
      timeUnit: "1s",
      duration: "30s",
      preAllocatedVUs: 300,
      maxVUs: 1200,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    sparc_ingestion_latency: ["p(99)<150"],
    sparc_ingestion_accepted: ["count>=30000"],
  },
};

export default function () {
  const id = `${__VU}-${__ITER}-${Date.now()}`;
  const event = {
    txn_id: id,
    sender_vpa: `load${__VU}@okicici`,
    receiver_vpa: `merchant${(__ITER % 1000) + 1}@okaxis`,
    amount: 125 + (__ITER % 9000),
    currency: "INR",
    timestamp: new Date().toISOString(),
    device_id: `load-device-${__VU}`,
    latitude: 19.076,
    longitude: 72.8777,
    merchant_category: "LOAD_TEST",
  };
  const response = http.post(`${baseUrl}/api/v1/transactions/ingest`, JSON.stringify(event), {
    headers: { "Content-Type": "application/json" },
    tags: { endpoint: "ingest" },
  });
  latency.add(response.timings.duration);
  const ok = check(response, { "accepted by broker": (res) => res.status === 202 });
  failures.add(!ok);
  if (ok) accepted.add(1);
}
