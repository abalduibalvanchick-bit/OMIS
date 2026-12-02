from datetime import datetime, timedelta

from extension_models import MealEntry, NutritionPlan
from models import User

from .data import _read_rows
from .validation import _number


class NutritionAdvisor:
    def __init__(self, dataManager, userId):
        self.nutritionPlans = []
        self._db = dataManager._db
        self._userId = userId

    def createNutritionPlan(self, user: User, calories: int) -> NutritionPlan:
        _number(calories, 1)
        now = datetime.now()
        with self._db:
            self._db.execute("UPDATE nutrition_plans SET isActive=0 WHERE userId=?", (user.id,))
            cursor = self._db.execute(
                "INSERT INTO nutrition_plans(name,dailyCalories,createdDate,isActive,userId) VALUES (?,?,?,?,?)",
                ("Мой план питания", calories, now.isoformat(), 1, user.id),
            )
        return NutritionPlan(cursor.lastrowid, "Мой план питания", calories, now, True, user.id)

    def trackMeal(self, entry: MealEntry) -> None:
        if not entry.foodName.strip():
            raise ValueError("Укажите название блюда.")
        for value in (entry.calories, entry.protein, entry.fat, entry.carbs):
            _number(value)
        with self._db:
            self._db.execute(
                """INSERT INTO meals(planId,mealTime,foodName,calories,protein,fat,carbs)
                   SELECT id,?,?,?,?,?,? FROM nutrition_plans WHERE id=? AND userId=?""",
                (entry.mealTime.isoformat(), entry.foodName.strip(), entry.calories,
                 entry.protein, entry.fat, entry.carbs, entry.planId, self._userId),
            )

    def getDailySummary(self, planId: int, date: datetime) -> object:
        return _meal_summary(self._db, self._userId, planId, date, date + timedelta(days=1))

    def getWeeklyReport(self, planId: int) -> object:
        today = datetime.now()
        return _meal_summary(self._db, self._userId, planId, today - timedelta(days=6), today + timedelta(days=1))


def _meal_summary(db, userId, planId, start, end):
    row = db.execute(
        """SELECT COUNT(*) AS count, COALESCE(SUM(m.calories),0) AS calories,
                  COALESCE(SUM(m.protein),0) AS protein, COALESCE(SUM(m.fat),0) AS fat,
                  COALESCE(SUM(m.carbs),0) AS carbs
           FROM meals m JOIN nutrition_plans p ON p.id=m.planId
           WHERE p.id=? AND p.userId=? AND m.mealTime>=? AND m.mealTime<?""",
        (planId, userId, start.date().isoformat(), end.date().isoformat()),
    ).fetchone()
    return dict(row)


def nutrition_plans(advisor, userId):
    advisor.nutritionPlans = _read_rows(
        advisor._db, "SELECT * FROM nutrition_plans WHERE userId=? ORDER BY id DESC",
        (userId,), NutritionPlan, createdDate=datetime.fromisoformat, isActive=bool,
    )
    return advisor.nutritionPlans.copy()
