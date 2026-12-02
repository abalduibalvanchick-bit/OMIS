from datetime import datetime

from extension_models import Achievement
from models import Notification


_ACHIEVEMENTS = {
    1: ("Первые измерения", "Сохранено хотя бы одно измерение", "metrics"),
    2: ("Цель по шагам", "Достигнуто 7 500 шагов", "steps"),
}


class AchievementSystem:
    def __init__(self, dataManager, notificationManager):
        self.achievements = []
        self._db = dataManager._db
        self._notification = notificationManager

    def checkAchievements(self, userId: int, metrics: list) -> list:
        metrics = [item for item in metrics if item.userId == userId]
        earned = {item.id for item in self.getUserAchievements(userId)}
        eligible = {1} if metrics else set()
        if any(item.metricType == "steps" and item.value >= 7500 for item in metrics):
            eligible.add(2)
        return [self.awardAchievement(userId, identifier) for identifier in sorted(eligible - earned)]

    def awardAchievement(self, userId: int, achievementId: int) -> Achievement:
        name, description, condition = _ACHIEVEMENTS[achievementId]
        now = datetime.now()
        with self._db:
            cursor = self._db.execute("INSERT OR IGNORE INTO achievements VALUES (?,?,?)",
                                      (userId, achievementId, now.isoformat()))
        if cursor.rowcount:
            self._notification.sendNotification(Notification(
                0, f"Получено достижение «{name}».", "achievement", now, False, userId,
            ))
        return next(item for item in self.getUserAchievements(userId) if item.id == achievementId)

    def getUserAchievements(self, userId: int) -> list:
        self.achievements = [
            Achievement(row["achievementId"], name, description, "★", condition,
                        datetime.fromisoformat(row["earnedDate"]), userId)
            for row in self._db.execute("SELECT achievementId,earnedDate FROM achievements WHERE userId=? ORDER BY achievementId", (userId,))
            if (definition := _ACHIEVEMENTS.get(row["achievementId"]))
            for name, description, condition in (definition,)
        ]
        return self.achievements.copy()

    def getAvailableAchievements(self, userId: int) -> list:
        earned = {item.id for item in self.getUserAchievements(userId)}
        return [Achievement(identifier, name, description, "★", condition, None, userId)
                for identifier, (name, description, condition) in _ACHIEVEMENTS.items() if identifier not in earned]
