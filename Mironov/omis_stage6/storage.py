"""Доступ к данным учебной системы и согласованные логические копии."""
import gzip
import json
import os
from pathlib import Path
from typing import NamedTuple
from uuid import uuid4
from tempfile import NamedTemporaryFile

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb


COLLECTIONS = ("accounts", "rules", "settings", "gateways", "equipment", "sensors",
               "incidents", "reports", "audit", "telemetry")


FIELDS = {
    "accounts": ("login", "name", "role", "active", "salt", "digest"),
    "rules": ("parameterName", "ruleId", "minThreshold", "maxThreshold", "delay", "scenario",
              "procedure", "confirmation", "journal", "severity"),
}


def payload(collection):
    return sql.SQL("to_jsonb(t) - 'key'") if collection in FIELDS else sql.SQL("payload")


def table(name):
    if name not in COLLECTIONS:
        raise ValueError(f"Неизвестная таблица: {name}")
    return sql.Identifier("omis", name)


class CommandProgress(NamedTuple):
    target: str
    sent: bool
    received: bool
    applied: bool
    confirmed: str | None


class PostgresStore:
    def __init__(self):
        self.connection = psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"), port=os.getenv("PGPORT", "55432"),
            user=os.getenv("PGUSER", "omis_app"), dbname=os.getenv("PGDATABASE", "omis_lab2"),
            connect_timeout=5, autocommit=True)
        self.name = self.connection.info.dbname

    def gateway_enabled(self):
        return self.connection.execute(
            "SELECT current_setting('omis.gateway_enabled', true) = 'on'"
        ).fetchone()[0] is True

    def transaction(self):
        return self.connection.transaction()

    def items(self, collection):
        if collection == "telemetry":
            rows = self.connection.execute("""
                SELECT key, measured_at, sensor, parameter, value, unit, valid
                FROM omis.telemetry ORDER BY measured_at, key""")
            return [(key, dict(timestamp=t.isoformat(), sensorId=s, parameterName=p,
                               value=v, unit=u, isValid=b)) for key,t,s,p,v,u,b in rows]
        order = sql.Identifier("seq" if collection == "audit" else "key")
        return self.connection.execute(sql.SQL("SELECT key, {} FROM {} t ORDER BY {}")
                                       .format(payload(collection), table(collection), order)).fetchall()

    def get(self, collection, key, default=None):
        row = self.connection.execute(sql.SQL("SELECT {} FROM {} t WHERE key=%s")
                                      .format(payload(collection), table(collection)), (key,)).fetchone()
        return row[0] if row else default

    def put(self, collection, key, value):
        if collection == "telemetry":
            self.connection.execute("""
                INSERT INTO omis.telemetry(measured_at,key,sensor,parameter,value,unit,valid)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (value["timestamp"], key, value["sensorId"], value["parameterName"],
                 value["value"], value["unit"], value["isValid"]))
            return
        if collection in FIELDS:
            fields = FIELDS[collection]
            columns = list(map(sql.Identifier, fields))
            statement = sql.SQL("INSERT INTO {} (key,{}) VALUES (%s,{}) "
                                "ON CONFLICT (key) DO UPDATE SET {}").format(
                table(collection), sql.SQL(",").join(columns),
                sql.SQL(",").join(sql.Placeholder() for _ in fields),
                sql.SQL(",").join(sql.SQL("{}=EXCLUDED.{}").format(c,c) for c in columns))
            self.connection.execute(statement, (key, *(value[field] for field in fields)))
            return
        statement = sql.SQL("INSERT INTO {} (key,payload) VALUES (%s,%s)").format(table(collection))
        if collection != "audit":
            statement += sql.SQL(" ON CONFLICT (key) DO UPDATE SET payload=EXCLUDED.payload")
        self.connection.execute(statement, (key, Jsonb(value)))

    def delete(self, collection, key):
        self.connection.execute(sql.SQL("DELETE FROM {} WHERE key=%s").format(table(collection)), (key,))

    def enqueue(self, kind, payload, priority):
        self.connection.execute("""
            INSERT INTO omis.dispatch_outbox(message_id, kind, priority, payload)
            VALUES (%s,%s,%s,%s)""", (uuid4(), kind, priority, Jsonb(payload)))

    def command_progress(self, incident_id):
        """Последняя команда и последнее подтверждённое состояние каждого устройства."""
        rows = self.connection.execute("""
            WITH commands AS (
                SELECT o.id, o.payload->>'device' AS device, o.payload->>'state' AS target,
                    o.sent, r.message_id IS NOT NULL AS received,
                    COALESCE((r.payload->>'applied')::boolean, true) AS applied
                FROM omis.dispatch_outbox o LEFT JOIN omis.gateway_receipts r USING (message_id)
                WHERE o.kind = 'command' AND o.payload->>'incident' = %s
            ), latest AS (
                SELECT DISTINCT ON (device) * FROM commands ORDER BY device, id DESC
            ), executed AS (
                SELECT DISTINCT ON (device) device, target FROM commands
                WHERE received AND applied ORDER BY device, id DESC
            )
            SELECT latest.device, latest.target, sent, received, applied, executed.target
            FROM latest LEFT JOIN executed USING (device)
        """, (incident_id,)).fetchall()
        return {
            device: CommandProgress(target.capitalize(), sent, received, applied,
                                    confirmed.capitalize() if confirmed else None)
            for device, target, sent, received, applied, confirmed in rows
        }

    def backup(self):
        job = BackupJob(self)
        try:
            job.prepare()
            job.copy()
            job.verify()
            return job.publish()
        finally:
            job.cleanup()

    def close(self):
        self.connection.close()


class BackupJob:
    def __init__(self, store):
        self.store = store
        data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        self.target = data / "omis-lab2" / "omis-backup.json.gz"
        self.temp = None

    def prepare(self):
        self.target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.target.parent, delete=False) as handle:
            self.temp = Path(handle.name)

    def copy(self):
        reader = PostgresStore()
        try:
            with reader.transaction():
                reader.connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                with gzip.open(self.temp, "wt", encoding="utf-8") as file:
                    json.dump({name: reader.items(name) for name in COLLECTIONS}, file, ensure_ascii=False)
        finally:
            reader.close()

    def verify(self):
        with gzip.open(self.temp, "rt", encoding="utf-8") as file:
            snapshot = json.load(file)
        if set(snapshot) != set(COLLECTIONS):
            raise ValueError("Неполная резервная копия.")

    def publish(self):
        self.temp.replace(self.target)
        return self.target

    def cleanup(self):
        if self.temp:
            self.temp.unlink(missing_ok=True)
