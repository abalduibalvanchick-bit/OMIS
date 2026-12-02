from dataclasses import replace
from datetime import datetime, timedelta

from models import HealthMetric, WearableDevice

from .auth import AuthManager
from .data import DataManager


class DeviceManager:
    def __init__(self, dataManager: DataManager, authManager: AuthManager):
        self._dataManager = dataManager
        self._authManager = authManager
        self.connectedDevices: list[WearableDevice] = []
        self._devices = (
            WearableDevice("watch-demo", "Apple Watch Series 8", 84, False, "1.2"),
            WearableDevice("band-demo", "Фитнес-браслет", 63, False, "1.0"),
        )

    def findDevices(self) -> list[WearableDevice]:
        user = self._authManager.getCurrentUser()
        if not user:
            self.connectedDevices.clear()
            return []
        connected = {row["deviceId"] for row in self._dataManager._db.execute(
            "SELECT deviceId FROM connections WHERE userId=?", (user.id,)
        )}
        devices = [replace(device, isConnected=device.id in connected) for device in self._devices]
        self.connectedDevices = [device for device in devices if device.isConnected]
        return devices

    def connectDevice(self, deviceId: str) -> bool:
        user = self._authManager.getCurrentUser()
        if not user or not self.getDeviceStatus(deviceId):
            return False
        with self._dataManager._db:
            self._dataManager._db.execute(
                "INSERT OR IGNORE INTO connections VALUES (?,?)", (user.id, deviceId)
            )
        self.findDevices()
        return True

    def disconnectDevice(self, deviceId: str) -> None:
        user = self._authManager.getCurrentUser()
        if user:
            with self._dataManager._db:
                self._dataManager._db.execute(
                    "DELETE FROM connections WHERE userId=? AND deviceId=?", (user.id, deviceId)
                )
            self.findDevices()

    def readData(self, device: WearableDevice) -> list[HealthMetric]:
        user = self._authManager.getCurrentUser()
        found = self.getDeviceStatus(device.id)
        if not user or not found or not found.isConnected:
            return []
        now = datetime.now().replace(microsecond=0)
        today = now.replace(hour=0, minute=0, second=0)
        offset = 3 if device.id == "band-demo" else 0
        metrics = []
        for days_ago in range(30):
            day = today - timedelta(days=days_ago)
            variation = (day.toordinal() * 13 + offset) % 17
            for hour in (0, 6, 12, 18):
                timestamp = day + timedelta(hours=hour)
                if timestamp > now:
                    continue
                values = {
                    "steps": (hour + 6) * (255 + 7 * variation),
                    "pulse": 64 + variation + hour % 8,
                    "calories": (hour + 6) * (14 + variation),
                    "sleep": round(6.4 + variation / 10, 1),
                }
                metrics.extend(HealthMetric(0, kind, value, timestamp, device.id, user.id)
                               for kind, value in values.items() if kind != "sleep" or hour == 0)
        return metrics

    def getDeviceStatus(self, deviceId: str) -> object:
        return next((device for device in self.findDevices() if device.id == deviceId), None)

    def getConnectedDevices(self) -> list[WearableDevice]:
        self.findDevices()
        return self.connectedDevices.copy()
