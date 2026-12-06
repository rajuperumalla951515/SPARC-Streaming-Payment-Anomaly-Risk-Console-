# SPARC — Streaming Payment Anomaly & Risk Console

SPARC is a local, end-to-end UPI telemetry and risk-operations stack. It accepts validated payment events over HTTP, publishes them to Redpanda, performs normalization/deduplication and hybrid risk analysis in an asynchronous consumer, persists outcomes in PostgreSQL, uses Redis for velocity/idempotency state, and broadcasts actionable alerts over WebSockets.

## Run on Windows with Docker Desktop

From the repository root in PowerShell:

```powershell
docker compose build
docker compose up -d
docker compose ps
Invoke-RestMethod http://localhost:8000/health
```

Open the console at http://localhost:5173. API docs are at http://localhost:8000/docs and Prometheus metrics at http://localhost:8000/metrics. To stop the stack, run `docker compose down` (use `docker compose down -v` only when intentionally clearing persistent data).

Submit an event:

```powershell
$event = @{
  txn_id = [guid]::NewGuid().ToString()
  sender_vpa = "payer1@okicici"
  receiver_vpa = "merchant1@okaxis"
  amount = 49000
  currency = "INR"
  timestamp = [DateTimeOffset]::UtcNow.ToString("o")
  device_id = "device-demo"
  latitude = 17.385
  longitude = 78.4867
  merchant_category = "P2P"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/transactions/ingest -ContentType "application/json" -Body $event
```

Trigger a typology demo:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/simulate/impossible_travel
```

Available scenarios: `impossible_travel`, `mule_ring`, `smurfing_burst`, and `dirty_etl_storm`. Analytics and alert endpoints are under `/api/v1`; live alerts are available at `ws://localhost:8000/ws/alerts`.

## Services and operations

The Compose stack includes Redpanda, Redis 7, PostgreSQL 16, the FastAPI API/stream worker, and the Vite/React console. The API creates its tables from `backend/app/db/init.sql` at startup, and seeded development personas are included. `docker compose down` stops services; add `-v` only when intentionally discarding the local database and broker state.

The load script is in `k6/load_test.js`. Install k6, start the stack, then run:

```powershell
k6 run .\k6\load_test.js
```

Its thresholds check the measured request rate and p99 ingestion response latency; the API's 202 response measures broker acceptance, not end-to-end scoring latency.

## Risk and data handling notes

This is a runnable development reference, not a certified payment-control product. Use synthetic data only. VPA values are normalized, masked for display and salted-hashed before persistence; do not expose raw payment identifiers in production logs. Tune policy thresholds and model calibration against an approved dataset before any real decisioning. Protect the API, WebSocket, Redis, broker and database with production authentication, authorization, TLS, secret management and operational controls before deployment.
