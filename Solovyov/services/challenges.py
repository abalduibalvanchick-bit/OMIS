from dataclasses import replace
from datetime import datetime

from extension_models import Challenge, ChallengeParticipation
from settings import METRICS

from .data import _read_rows
from .validation import _number


class ChallengeManager:
    def __init__(self, dataManager, userId):
        self.challenges = []
        self._db = dataManager._db
        self._userId = userId

    def createChallenge(self, challenge: Challenge) -> Challenge:
        _number(challenge.targetValue, 1)
        if not challenge.name.strip() or challenge.targetMetric not in METRICS or challenge.startDate >= challenge.endDate:
            raise ValueError("Проверьте название, показатель и даты соревнования.")
        with self._db:
            cursor = self._db.execute(
                """INSERT INTO challenges(name,description,challengeType,startDate,endDate,targetMetric,targetValue)
                   VALUES (?,?,?,?,?,?,?)""",
                (challenge.name.strip(), challenge.description, challenge.challengeType,
                 challenge.startDate.isoformat(), challenge.endDate.isoformat(), challenge.targetMetric,
                 challenge.targetValue),
            )
        return replace(challenge, id=cursor.lastrowid)

    def joinChallenge(self, userId: int, challengeId: int) -> ChallengeParticipation | None:
        if userId != self._userId:
            return None
        challenge = next((item for item in self.getActiveChallenges(userId) if item.id == challengeId), None)
        if challenge is None:
            return None
        with self._db:
            self._db.execute(
                """INSERT OR IGNORE INTO participation(challengeId,userId,currentProgress,status)
                   VALUES(?,?,0,'active')""", (challengeId, userId),
            )
        return next(row for row in self.getLeaderboard(challengeId) if row.userId == userId)

    def updateProgress(self, participationId: int, progress: float) -> None:
        _number(progress)
        with self._db:
            self._db.execute(
                """UPDATE participation SET currentProgress=?, status=CASE
                       WHEN ?>=(SELECT targetValue FROM challenges WHERE id=challengeId)
                       THEN 'completed' ELSE 'active' END WHERE id=? AND userId=?""",
                (progress, progress, participationId, self._userId),
            )

    def getLeaderboard(self, challengeId: int) -> list:
        return _read_rows(self._db, """SELECT id,challengeId,userId,currentProgress,status,
                          RANK() OVER (ORDER BY currentProgress DESC) AS rank
                          FROM participation WHERE challengeId=? ORDER BY rank,id""",
                          (challengeId,), ChallengeParticipation)

    def getActiveChallenges(self, userId: int) -> list:
        now = datetime.now().isoformat()
        self.challenges = _read_rows(
            self._db, "SELECT * FROM challenges WHERE startDate<=? AND endDate>? ORDER BY endDate,id",
            (now, now), Challenge, startDate=datetime.fromisoformat, endDate=datetime.fromisoformat,
        )
        return self.challenges.copy()


def sync_challenge_progress(challenges, user_id, data_manager, challenge_manager):
    for challenge in challenges:
        members = challenge_manager.getLeaderboard(challenge.id)
        member = next((item for item in members if item.userId == user_id), None)
        if member is None:
            continue
        metrics = data_manager.getMetricsByType(
            user_id, challenge.targetMetric, challenge.startDate, challenge.endDate,
        )
        daily = {}
        for metric in metrics:
            day = metric.timestamp.date()
            daily[day] = max(daily.get(day, 0), metric.value)
        challenge_manager.updateProgress(member.id, sum(daily.values()))
