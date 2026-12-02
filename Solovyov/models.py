from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class User:
    id: int = 0
    name: str = ""
    age: int = 0
    weight: float = 0
    height: float = 0
    gender: str = ""
    goal: str = ""
    email: str = ""
    passwordHash: str = ""


@dataclass
class WearableDevice:
    id: str
    deviceType: str
    batteryLevel: int
    isConnected: bool
    firmwareVersion: str


@dataclass
class HealthMetric:
    id: int
    metricType: str
    value: float
    timestamp: datetime
    deviceId: str
    userId: int


@dataclass
class Notification:
    id: int
    text: str
    notificationType: str
    timestamp: datetime
    isRead: bool
    userId: int


@dataclass
class HealthReport:
    id: int
    startDate: datetime
    endDate: datetime
    summary: str
    recommendations: list[str] = field(default_factory=list)
    userId: int = 0
