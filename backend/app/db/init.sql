CREATE TABLE IF NOT EXISTS user_profiles (
    id BIGSERIAL PRIMARY KEY,
    vpa_hash VARCHAR(64) UNIQUE NOT NULL,
    masked_vpa VARCHAR(160) NOT NULL,
    onboarded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    baseline_mean NUMERIC(14,2) NOT NULL DEFAULT 2500,
    baseline_std NUMERIC(14,2) NOT NULL DEFAULT 5000,
    is_frozen BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS is_frozen BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS transactions (
    txn_id VARCHAR(128) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    sender_vpa_hash VARCHAR(64) NOT NULL,
    receiver_vpa_hash VARCHAR(64) NOT NULL,
    sender_masked VARCHAR(160) NOT NULL,
    receiver_masked VARCHAR(160) NOT NULL,
    amount NUMERIC(14,2) NOT NULL CHECK (amount >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'INR',
    device_id VARCHAR(160),
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    merchant_category VARCHAR(80) NOT NULL DEFAULT 'P2P_UNCLASSIFIED',
    verdict VARCHAR(20) NOT NULL,
    risk_score SMALLINT NOT NULL,
    feature_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (txn_id, event_time)
) PARTITION BY RANGE (event_time);

CREATE TABLE IF NOT EXISTS transactions_default PARTITION OF transactions DEFAULT;
CREATE INDEX IF NOT EXISTS transactions_sender_time_idx ON transactions (sender_vpa_hash, event_time DESC);
CREATE INDEX IF NOT EXISTS transactions_receiver_time_idx ON transactions (receiver_vpa_hash, event_time DESC);
CREATE INDEX IF NOT EXISTS transactions_verdict_time_idx ON transactions (verdict, event_time DESC);

CREATE TABLE IF NOT EXISTS fraud_alerts (
    id UUID PRIMARY KEY,
    txn_id VARCHAR(128) NOT NULL UNIQUE,
    sender_vpa_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sender_masked VARCHAR(160) NOT NULL,
    receiver_masked VARCHAR(160) NOT NULL,
    amount NUMERIC(14,2) NOT NULL,
    verdict VARCHAR(20) NOT NULL,
    risk_score SMALLINT NOT NULL,
    reason_codes JSONB NOT NULL DEFAULT '[]'::jsonb,
    features JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
    action_by VARCHAR(120)
);
ALTER TABLE fraud_alerts ADD COLUMN IF NOT EXISTS sender_vpa_hash VARCHAR(64);
CREATE INDEX IF NOT EXISTS fraud_alerts_created_idx ON fraud_alerts (created_at DESC);
CREATE INDEX IF NOT EXISTS fraud_alerts_status_idx ON fraud_alerts (status, created_at DESC);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    alert_id UUID,
    action VARCHAR(80) NOT NULL,
    actor VARCHAR(120) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
    prev_hash CHAR(64) NOT NULL,
    entry_hash CHAR(64) NOT NULL UNIQUE
);
CREATE INDEX IF NOT EXISTS audit_logs_time_idx ON audit_logs (timestamp, id);

INSERT INTO user_profiles (vpa_hash, masked_vpa, onboarded_at, baseline_mean, baseline_std)
SELECT md5('sparc-seed-' || n::text), 'user' || n::text || '***@okicic',
       now() - ((n % 1200)::text || ' days')::interval,
       1000 + (n % 9000), 1500 + (n % 8000)
FROM generate_series(1, 200) AS n
ON CONFLICT (vpa_hash) DO NOTHING;
