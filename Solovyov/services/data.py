from datetime import datetime
from pathlib import Path
import sqlite3

from models import HealthMetric, User


class DataManager:
    def __init__(self, path: Path):
        self.metricsCache: list[HealthMetric] = []
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, age INTEGER NOT NULL,
                weight REAL NOT NULL, height REAL NOT NULL, gender TEXT NOT NULL,
                goal TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                passwordHash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY, metricType TEXT NOT NULL, value REAL NOT NULL,
                timestamp TEXT NOT NULL, deviceId TEXT NOT NULL,
                userId INTEGER NOT NULL REFERENCES users(id),
                UNIQUE(userId, deviceId, metricType, timestamp)
            );
            CREATE INDEX IF NOT EXISTS metrics_by_user ON metrics(userId, timestamp);
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, notificationType TEXT NOT NULL,
                timestamp TEXT NOT NULL, isRead INTEGER NOT NULL,
                userId INTEGER NOT NULL REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS connections (
                userId INTEGER NOT NULL REFERENCES users(id), deviceId TEXT NOT NULL,
                PRIMARY KEY(userId, deviceId)
            );
        """)
        schema = Path(__file__).resolve().parents[1] / "extensions.sql"
        self._db.executescript(schema.read_text(encoding="utf-8"))

    def saveMetric(self, metric: HealthMetric) -> None:
        self.saveMetrics([metric])

    def saveMetrics(self, metrics: list[HealthMetric]) -> None:
        rows = [(m.metricType, m.value, m.timestamp.isoformat(), m.deviceId, m.userId) for m in metrics]
        with self._db:
            self._db.executemany(
                """INSERT INTO metrics(metricType, value, timestamp, deviceId, userId)
                   VALUES(?, ?, ?, ?, ?) ON CONFLICT(userId, deviceId, metricType, timestamp)
                   DO UPDATE SET value=excluded.value""", rows
            )
        self.metricsCache.clear()

    def getMetrics(self, userId: int, startDate: datetime, endDate: datetime) -> list[HealthMetric]:
        return _read_metrics(
            self,
            "userId=? AND timestamp>=? AND timestamp<=? ORDER BY timestamp, id",
            (userId, startDate.isoformat(), endDate.isoformat())
        )

    def getLatestMetrics(self, userId: int, count: int) -> list[HealthMetric]:
        return _read_metrics(self, "userId=? ORDER BY timestamp DESC, id DESC LIMIT ?",
                                 (userId, max(0, count)))

    def getMetricsByType(self, userId: int, metricType: str, startDate: datetime, endDate: datetime) -> list[HealthMetric]:
        return _read_metrics(
            self,
            "userId=? AND metricType=? AND timestamp>=? AND timestamp<=? ORDER BY timestamp, id",
            (userId, metricType, startDate.isoformat(), endDate.isoformat())
        )

    def getUserProfile(self, userId: int) -> User | None:
        row = self._db.execute("SELECT * FROM users WHERE id=?", (userId,)).fetchone()
        return User(**dict(row)) if row else None

    def updateProfile(self, user: User) -> bool:
        with self._db:
            result = self._db.execute(
                "UPDATE users SET name=?, age=?, weight=?, height=?, gender=?, goal=? WHERE id=?",
                (user.name, user.age, user.weight, user.height, user.gender, user.goal, user.id)
            )
        return result.rowcount == 1


def _read_metrics(manager, filter_sql: str, params: tuple):
    rows = manager._db.execute(
        "SELECT * FROM metrics WHERE " + filter_sql, params
    )
    manager.metricsCache = [HealthMetric(r["id"], r["metricType"], r["value"],
                         datetime.fromisoformat(r["timestamp"]), r["deviceId"], r["userId"])
            for r in rows]
    return manager.metricsCache.copy()


def _read_rows(db, sql, bindings, model, **converters):
    result = []
    for row in db.execute(sql, bindings):
        fields = dict(row)
        for name, convert in converters.items():
            fields[name] = convert(fields[name])
        result.append(model(**fields))
    return result
