from dataclasses import replace
from datetime import datetime

from extension_models import TrainingPlan, TrainingSession
from models import User

from .data import _read_rows


class TrainingPlanner:
    def __init__(self, dataManager, analyticsService, userId):
        self.plans = []
        self._db = dataManager._db
        self._analytics = analyticsService
        self._userId = userId

    def createPlan(self, user: User, goal: str) -> TrainingPlan:
        goal = goal.strip()
        if not goal:
            raise ValueError("Укажите цель тренировок.")
        now = datetime.now()
        with self._db:
            self._db.execute("UPDATE training_plans SET isActive=0 WHERE userId=?", (user.id,))
            cursor = self._db.execute(
                "INSERT INTO training_plans (name,goal,createdDate,isActive,userId) VALUES (?,?,?,?,?)",
                ("Мой план тренировок", goal, now.isoformat(), 1, user.id),
            )
        return TrainingPlan(cursor.lastrowid, "Мой план тренировок", goal, now, True, user.id)

    def adjustPlan(self, planId: int, progress: object) -> TrainingPlan | None:
        plan = next((item for item in self.getPlanHistory(self._userId) if item.id == planId), None)
        if plan is None:
            return None
        goal = str(progress.get("goal", plan.goal)).strip()
        if not goal:
            raise ValueError("Укажите цель тренировок.")
        with self._db:
            self._db.execute("UPDATE training_plans SET goal=? WHERE id=? AND userId=?",
                             (goal, planId, self._userId))
        return replace(plan, goal=goal)

    def generateWorkout(self, planId: int) -> TrainingSession | None:
        plan = self.getActivePlan(self._userId)
        if plan is None or plan.id != planId:
            return None
        now = datetime.now()
        with self._db:
            cursor = self._db.execute(
                """INSERT INTO training_sessions(planId,sessionDate,duration,trainingType,intensity,caloriesBurned)
                   VALUES (?,?,?,?,?,?)""", (planId, now.isoformat(), 0, "Самостоятельная тренировка", 0, 0),
            )
        return TrainingSession(cursor.lastrowid, planId, now, 0, "Самостоятельная тренировка", 0, 0)

    def getActivePlan(self, userId: int) -> TrainingPlan | None:
        return next((plan for plan in self.getPlanHistory(userId) if plan.isActive), None)

    def getPlanHistory(self, userId: int) -> list:
        self.plans = _read_rows(self._db, "SELECT * FROM training_plans WHERE userId=? ORDER BY id DESC",
                                (userId,), TrainingPlan, createdDate=datetime.fromisoformat, isActive=bool)
        return self.plans.copy()


def training_sessions(planner, planId):
    return list(planner._db.execute(
        """SELECT s.sessionDate,s.duration,s.trainingType FROM training_sessions s
           JOIN training_plans p ON p.id=s.planId WHERE p.id=? AND p.userId=? ORDER BY s.id DESC""",
        (planId, planner._userId),
    ))


def save_workout(planner, sessionId, trainingType, duration):
    kind = trainingType.strip()
    if not kind or duration <= 0:
        raise ValueError("Укажите вид тренировки и положительную длительность.")
    with planner._db:
        planner._db.execute(
            """UPDATE training_sessions SET duration=?,trainingType=? WHERE id=?
               AND planId IN (SELECT id FROM training_plans WHERE userId=?)""",
            (duration, kind, sessionId, planner._userId),
        )


def cancel_workout(planner, sessionId):
    with planner._db:
        planner._db.execute(
            """DELETE FROM training_sessions WHERE id=? AND duration=0
               AND planId IN (SELECT id FROM training_plans WHERE userId=?)""", (sessionId, planner._userId),
        )
