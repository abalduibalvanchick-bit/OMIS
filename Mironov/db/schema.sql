BEGIN;
CREATE SCHEMA omis;
SET LOCAL search_path = omis;
CREATE TABLE accounts (
    key text PRIMARY KEY, login text UNIQUE NOT NULL CHECK (login = key),
    name text NOT NULL, role text NOT NULL, active boolean NOT NULL, salt text NOT NULL, digest text NOT NULL);
CREATE TABLE rules (
    key text PRIMARY KEY, "parameterName" text NOT NULL CHECK ("parameterName" = key),
    "ruleId" text UNIQUE NOT NULL, "minThreshold" double precision NOT NULL,
    "maxThreshold" double precision NOT NULL CHECK ("maxThreshold" > "minThreshold"),
    delay integer NOT NULL CHECK (delay >= 0), scenario text NOT NULL, procedure text NOT NULL,
    confirmation boolean NOT NULL, journal boolean NOT NULL, severity text NOT NULL);
CREATE TABLE settings (key text PRIMARY KEY, payload jsonb NOT NULL);
CREATE TABLE gateways (key text PRIMARY KEY, payload jsonb NOT NULL);
CREATE TABLE equipment (key text PRIMARY KEY, payload jsonb NOT NULL);
CREATE TABLE sensors (key text PRIMARY KEY, payload jsonb NOT NULL);
ALTER TABLE rules ADD FOREIGN KEY (key) REFERENCES sensors(key) DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE incidents (key text PRIMARY KEY, payload jsonb NOT NULL);
CREATE TABLE reports (key text PRIMARY KEY, payload jsonb NOT NULL);
CREATE TABLE audit (seq bigint GENERATED ALWAYS AS IDENTITY, key text PRIMARY KEY, payload jsonb NOT NULL);
CREATE TABLE telemetry (
    measured_at timestamp NOT NULL, key text NOT NULL, sensor text NOT NULL, parameter text NOT NULL,
    value double precision NOT NULL, unit text NOT NULL, valid boolean NOT NULL,
    PRIMARY KEY (measured_at, key));
CREATE INDEX ON telemetry(sensor, measured_at DESC);
GRANT USAGE ON SCHEMA omis TO omis_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON accounts,rules,settings,gateways,equipment,sensors,incidents,reports TO omis_app;
GRANT SELECT, INSERT ON audit,telemetry TO omis_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA omis TO omis_app;
CREATE TABLE dispatch_outbox (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message_id uuid NOT NULL UNIQUE, kind text NOT NULL, priority smallint NOT NULL,
    payload jsonb NOT NULL, sent boolean NOT NULL DEFAULT false);
CREATE INDEX ON dispatch_outbox(priority DESC, id) WHERE NOT sent;
CREATE INDEX ON dispatch_outbox ((payload->>'incident'), id DESC) WHERE kind = 'command';
CREATE TABLE gateway_receipts (
    message_id uuid PRIMARY KEY, received_at timestamptz NOT NULL DEFAULT now(),
    kind text NOT NULL, payload jsonb NOT NULL);
CREATE TABLE actuator_state (name text PRIMARY KEY, state text NOT NULL, last_command bigint NOT NULL);
GRANT SELECT, INSERT, UPDATE ON dispatch_outbox, actuator_state TO omis_app;
GRANT SELECT, INSERT ON gateway_receipts TO omis_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA omis TO omis_app;
COMMIT;
