from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from math import isfinite
from time import monotonic


class SeverityLevel(str, Enum):
    WARNING = "WARNING"
    LOCAL_INCIDENT = "LOCAL_INCIDENT"
    CRITICAL_EMERGENCY = "CRITICAL_EMERGENCY"


@dataclass(frozen=True)
class TelemetryData:
    timestamp: datetime
    sensorId: str
    parameterName: str
    value: float
    unit: str
    isValid: bool = True

    def validate(self):
        return self.isValid and bool(self.sensorId and self.parameterName) and isfinite(self.value)


class ITelemetrySource(ABC):
    @abstractmethod
    def readTelemetry(self): ...

    @abstractmethod
    def ping(self): ...


@dataclass
class Sensor(ITelemetrySource):
    sensorId: str
    sensorType: str
    location: tuple
    gateway: str = ""
    lastValue: float = 0.0
    isOnline: bool = True
    offset: float = 0.0

    def readTelemetry(self):
        units = {"Температура": "°C", "Газ": "% НКПР", "Дым": "%", "Давление": "бар"}
        return TelemetryData(datetime.now(), self.sensorId, self.sensorType,
                             self.lastValue + self.offset, units[self.sensorType], self.isOnline)

    def ping(self):
        return self.isOnline

    def calibrate(self, offset=0.0):
        self.offset = offset


class DataCollectionService:
    def __init__(self, sources, archive, detection, clock=monotonic):
        self.sources = sources
        self.archive = archive
        self.detection = detection
        self.noiseThreshold = 0.0
        self.pollRateMs = 1000
        self.clock = clock
        self.pending = {}
        self.triggered = set()
        self.latest = {}

    def reset(self, sensor_id):
        self.pending.pop(sensor_id, None)
        self.triggered.discard(sensor_id)

    def remaining(self, sensor_id):
        pending = self.pending.get(sensor_id)
        return max(0, pending[0] - self.clock()) if pending else 0

    def pollDevices(self):
        return [s.readTelemetry() for s in self.sources if s.ping()]

    def filterNoise(self, raw):
        if abs(raw.value) < self.noiseThreshold:
            return replace(raw, value=0.0)
        return raw

    def broadcast(self, drill=None):
        incidents = []
        self.latest = {}
        now = self.clock()
        for raw in self.pollDevices():
            if not raw.validate():
                continue
            reading = self.filterNoise(raw)
            sensor_id = reading.sensorId
            self.latest[sensor_id] = reading
            self.archive.appendMetricTimeSeries(reading)
            rule = self.detection.engineer.rules.get(sensor_id)
            if rule is None or not rule.isViolated(reading.value):
                self.reset(sensor_id)
                continue
            if sensor_id in self.triggered:
                continue
            pending = self.pending.get(sensor_id)
            if pending is None or pending[1] != rule:
                pending = (now + rule.delay, rule)
                self.pending[sensor_id] = pending
            if now >= pending[0]:
                incident = self.detection.evaluateStream(reading, drill)
                self.pending.pop(sensor_id, None)
                if incident is not None:
                    self.triggered.add(sensor_id)
                    incidents.append(incident)
        for sensor_id in self.pending.keys() | self.triggered:
            if sensor_id not in self.latest:
                self.reset(sensor_id)
        return incidents
