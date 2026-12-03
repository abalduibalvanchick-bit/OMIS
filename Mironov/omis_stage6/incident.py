from dataclasses import asdict, dataclass, field
from datetime import datetime
from uuid import uuid4
from training import BY_ID
from telemetry import SeverityLevel


@dataclass
class Incident:
    locationZone: str
    incidentId: str = field(default_factory=lambda: uuid4().hex)
    timestamp: datetime = field(default_factory=datetime.now)
    severity: SeverityLevel = SeverityLevel.CRITICAL_EMERGENCY
    isConfirmed: bool = False
    status: str = "Активна"
    confirmedAt: datetime | None = None
    events: list[tuple[datetime, str, str]] = field(default_factory=list)
    commands: set[str] = field(default_factory=set)
    sensorId: str = "Т-14"
    value: float = 96
    threshold: float = 90
    unit: str = "°C"

    drillId: str = "heat"
    deviceStates: dict[str, str] = field(default_factory=dict)
    gatewayManaged: bool = False

    def to_record(self):
        return asdict(self) | {
            "timestamp": self.timestamp.isoformat(),
            "confirmedAt": self.confirmedAt.isoformat() if self.confirmedAt else None,
            "commands": sorted(self.commands),
            "events": [(stamp.isoformat(), kind, message) for stamp, kind, message in self.events],
        }

    @classmethod
    def from_record(cls, record):
        return cls(**(record | {
            "timestamp": datetime.fromisoformat(record["timestamp"]),
            "confirmedAt": datetime.fromisoformat(record["confirmedAt"]) if record["confirmedAt"] else None,
            "severity": SeverityLevel(record["severity"]),
            "commands": set(record["commands"]),
            "events": [(datetime.fromisoformat(stamp), kind, message) for stamp, kind, message in record["events"]],
        }))

    def record(self, kind, message):
        self.events.append((datetime.now(), kind, message))

    def confirm(self, opId: str):
        if not self.isConfirmed:
            self.isConfirmed = True
            self.status = "Подтверждена"
            self.confirmedAt = datetime.now()
            self.record("Действия операторов", f"{opId}: подтверждение аварии")

    def close(self):
        self.status = "Закрыта"


class User:
    def __init__(self, userId, fullName, role):
        self.userId = userId
        self.fullName = fullName
        self.role = role
        self.signed_in = False

    def login(self):
        self.signed_in = True
        return self.signed_in

    def logout(self):
        self.signed_in = False


class Dispatcher(User):
    def __init__(self, archive, response):
        super().__init__("o.smirnov", "Олег Смирнов", "диспетчер")
        self.shiftNumber = 1
        self.archive = archive
        self.response = response
        self.incidents = archive.incidents

    def confirmAlarm(self, id: str):
        incident = self.incidents[id]
        if incident.isConfirmed:
            return
        incident.confirm(self.userId)
        with self.archive.store.transaction():
            self.archive.save_incident(incident)
            self.archive.logOperatorAction(self.userId, f"Подтверждена авария {id}")

    def manualOverride(self, incident, actionId, reverse=False):
        device = next((d for d in BY_ID[incident.drillId].devices if d.name == actionId), None)
        if device is None or (reverse and not device.reverse):
            return False
        if incident.gatewayManaged:
            progress = self.archive.store.command_progress(incident.incidentId).get(actionId)
            if progress is not None and not progress.received:
                return False
            detail = f"{actionId} · {device.reverse if reverse else device.command} · команда поставлена в очередь"
            incident.record("Действия операторов", detail)
            try:
                with self.archive.store.transaction():
                    self.response.overrideManual(actionId, reverse, incident=incident)
                    self.archive.save_incident(incident)
                    self.archive.logOperatorAction(self.userId, detail)
            except Exception:
                incident.events.pop()
                raise
            return True
        if self.response.overrideManual(actionId, reverse):
            incident.commands.add(actionId)
            state = self.response.actions[actionId].actuator.state.capitalize()
            incident.deviceStates[actionId] = state
            detail = f"{actionId} · {state}"
            incident.record("Действия операторов", detail)
            with self.archive.store.transaction():
                self.archive.save_incident(incident)
                self.archive.logOperatorAction(self.userId, detail)
            return True
        return False
