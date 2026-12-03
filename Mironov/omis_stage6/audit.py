from dataclasses import asdict, dataclass, field
from datetime import datetime
from hashlib import sha256
from uuid import uuid4
import json


from telemetry import TelemetryData


@dataclass(frozen=True)
class AuditLogEntry:
    eventSource: str
    details: str
    entryId: str = field(default_factory=lambda: uuid4().hex)
    timestamp: datetime = field(default_factory=datetime.now)
    checksumSha256: str = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, "checksumSha256", self._checksum())

    def _checksum(self):
        fields = [self.entryId, self.timestamp.isoformat(), self.eventSource, self.details]
        return sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()

    def verifyIntegrity(self):
        return self.checksumSha256 == self._checksum()


class AuditArchiveService:
    def __init__(self, store):
        from incident import Incident
        self.store = store
        self.dbConnectionString = self.store.name
        self.entries = []
        for _, record in self.store.items("audit"):
            stored_hash = record.pop("checksumSha256")
            record["timestamp"] = datetime.fromisoformat(record["timestamp"])
            entry = AuditLogEntry(**record)
            object.__setattr__(entry, "checksumSha256", stored_hash)
            self.entries.append(entry)
        self.metrics = []
        for _, record in self.store.items("telemetry"):
            record["timestamp"] = datetime.fromisoformat(record["timestamp"])
            self.metrics.append(TelemetryData(**record))
        self.incidents = {key: Incident.from_record(record) for key, record in self.store.items("incidents")}

    def appendMetricTimeSeries(self, t):
        self.store.put("telemetry", uuid4().hex, asdict(t) | {"timestamp": t.timestamp.isoformat()})
        self.metrics.append(t)

    def logOperatorAction(self, u, act):
        entry = AuditLogEntry(u, act)
        self.store.put("audit", entry.entryId, asdict(entry) | {"timestamp": entry.timestamp.isoformat()})
        self.entries.append(entry)

    def save_incident(self, inc):
        self.store.put("incidents", inc.incidentId, inc.to_record())
        self.incidents[inc.incidentId] = inc

    def logIncidentRecord(self, inc):
        with self.store.transaction():
            self.save_incident(inc)
            self.logOperatorAction(inc.incidentId, inc.status)
