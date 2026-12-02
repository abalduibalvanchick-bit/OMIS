from datetime import datetime, timedelta

from models import Notification

from .data import DataManager


class NotificationManager:
    def __init__(self, dataManager: DataManager):
        self._dataManager = dataManager
        self.notificationsQueue: list[Notification] = []

    def sendNotification(self, notification: Notification) -> None:
        with self._dataManager._db:
            self._dataManager._db.execute(
                "INSERT INTO notifications(text, notificationType, timestamp, isRead, userId) VALUES(?,?,?,?,?)",
                (notification.text, notification.notificationType, notification.timestamp.isoformat(),
                 notification.isRead, notification.userId)
            )

    def getUnread(self, userId: int) -> list[Notification]:
        return [item for item in self.getAllNotifications(userId) if not item.isRead]

    def markAsRead(self, notificationId: int) -> None:
        with self._dataManager._db:
            self._dataManager._db.execute("UPDATE notifications SET isRead=1 WHERE id=?", (notificationId,))

    def getAllNotifications(self, userId: int) -> list[Notification]:
        rows = self._dataManager._db.execute(
            "SELECT * FROM notifications WHERE userId=? ORDER BY timestamp DESC, id DESC", (userId,)
        )
        self.notificationsQueue = [Notification(r["id"], r["text"], r["notificationType"],
                             datetime.fromisoformat(r["timestamp"]), bool(r["isRead"]), r["userId"])
                for r in rows]
        return self.notificationsQueue.copy()

    def clearOldNotifications(self, userId: int, days: int) -> None:
        cutoff = datetime.now() - timedelta(days=max(0, days))
        with self._dataManager._db:
            self._dataManager._db.execute(
                "DELETE FROM notifications WHERE userId=? AND timestamp<?", (userId, cutoff.isoformat())
            )


def remove_notification(manager, userId, notificationId):
    db = manager._dataManager._db
    with db:
        db.execute("DELETE FROM notifications WHERE id=? AND userId=?", (notificationId, userId))


def emit_scheduled_notification(manager, userId, key, text, kind, now):
    db = manager._dataManager._db
    with db:
        cursor = db.execute("INSERT OR IGNORE INTO scheduled_events VALUES (?,?)", (userId, key))
        if not cursor.rowcount:
            return False
        # Выполняем обе записи в одной транзакции.
        db.execute(
            """INSERT INTO notifications(text,notificationType,timestamp,isRead,userId) VALUES (?,?,?,?,?)""",
            (text, kind, now.isoformat(), False, userId),
        )
    return True
