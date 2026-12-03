BEGIN;
CREATE EXTENSION IF NOT EXISTS timescaledb WITH SCHEMA public;
SELECT create_hypertable('omis.telemetry', 'measured_at', chunk_time_interval => INTERVAL '1 day');
ALTER TABLE omis.telemetry SET (timescaledb.compress, timescaledb.compress_segmentby = 'sensor');
SELECT add_compression_policy('omis.telemetry', INTERVAL '7 days');
SELECT add_retention_policy('omis.telemetry', INTERVAL '90 days');
COMMIT;
