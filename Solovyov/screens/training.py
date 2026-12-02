from datetime import datetime
import tkinter as tk
from tkinter import StringVar, messagebox, ttk

from extension_models import MealEntry
from services.nutrition import nutrition_plans
from services.training import cancel_workout, save_workout, training_sessions

from .canvas import BG
from .forms import _buttons, _fill, _form, _header, _list


class TrainingScreen(tk.Frame):
    def __init__(self, parent, trainingPlanner, nutritionAdvisor, navigation, user):
        super().__init__(parent, bg=BG)
        self.trainingPlanner = trainingPlanner
        self.nutritionAdvisor = nutritionAdvisor
        self._user = user
        self._plan = None
        self._nutrition = None
        panel = _header(self, "Тренировки и питание", navigation)
        self._trainingLabel = StringVar()
        self._nutritionLabel = StringVar()
        self._summaryLabel = StringVar()
        ttk.Label(panel, textvariable=self._trainingLabel, wraplength=330).pack(anchor="w", pady=(6, 3))
        _buttons(panel, ("Создать план", lambda: _form(
            self, "План тренировок", (("Цель", user.goal),), lambda v: self.onCreatePlanClick(v["Цель"]),
        )), ("Изменить цель", lambda: _adjust_goal(self)))
        _buttons(panel, ("Начать тренировку", lambda: self.onStartWorkoutClick(self._plan.id) if self._plan else None),
                 ("История планов", lambda: _training_history(self)))
        self._sessions = _list(panel, "Тренировки по активному плану", 5)
        ttk.Separator(panel).pack(fill="x", pady=12)
        ttk.Label(panel, textvariable=self._nutritionLabel, wraplength=330).pack(anchor="w")
        _buttons(panel, ("Цель питания", lambda: _form(
            self, "Цель питания", (("Ваша цель, ккал за день", ""),), lambda v: _set_nutrition(self, int(v["Ваша цель, ккал за день"])),
        )), ("Записать блюдо", lambda: _meal_form(self)))
        _buttons(panel, ("Сегодня", lambda: _nutrition_summary(self, False)),
                 ("За 7 дней", lambda: _nutrition_summary(self, True)))
        ttk.Label(panel, textvariable=self._summaryLabel, wraplength=330).pack(anchor="w", pady=6)
        self.loadPlans(user.id)

    def displayTrainingPlan(self, plan) -> None:
        self._plan = plan
        self._trainingLabel.set(f"{plan.name}. Цель — {plan.goal}" if plan else "Создайте план тренировок.")
        rows = [] if plan is None else training_sessions(self.trainingPlanner, plan.id)
        _fill(self._sessions, rows,
              lambda r: f"{datetime.fromisoformat(r['sessionDate']):%d.%m %H:%M} · {r['trainingType']} · {r['duration']} мин.")

    def onCreatePlanClick(self, goal: str) -> None:
        self.displayTrainingPlan(self.trainingPlanner.createPlan(self._user, goal))

    def onStartWorkoutClick(self, planId: int) -> None:
        session = self.trainingPlanner.generateWorkout(planId)
        if session is not None:
            _workout_form(self, session)
            self.displayTrainingPlan(self._plan)

    def displayNutritionPlan(self, plan) -> None:
        self._nutrition = plan
        self._nutritionLabel.set(f"Цель питания — {plan.dailyCalories} ккал в день" if plan else "Укажите свою цель питания.")
        _nutrition_summary(self, False)

    def onLogMealClick(self, mealData: object) -> None:
        entry = MealEntry(0, self._nutrition.id, datetime.now(), mealData["Блюдо"], int(mealData["Калории"]),
                          float(mealData["Белки, г"]), float(mealData["Жиры, г"]), float(mealData["Углеводы, г"]))
        self.nutritionAdvisor.trackMeal(entry)
        _nutrition_summary(self, False)

    def loadPlans(self, userId: int) -> None:
        self.displayTrainingPlan(self.trainingPlanner.getActivePlan(userId))
        self.displayNutritionPlan(next((item for item in nutrition_plans(self.nutritionAdvisor, userId) if item.isActive), None))


def _workout_form(screen, session):
    def save(values):
        save_workout(screen.trainingPlanner, session.id, values["Вид тренировки"], int(values["Длительность, мин."]))
        screen.displayTrainingPlan(screen._plan)

    dialog = _form(screen, "Запись тренировки", (("Вид тренировки", session.trainingType),
                   ("Длительность, мин.", "")), save)

    def cancel():
        cancel_workout(screen.trainingPlanner, session.id)
        dialog.destroy()
        screen.displayTrainingPlan(screen._plan)

    dialog.protocol("WM_DELETE_WINDOW", cancel)


def _adjust_goal(screen):
    if screen._plan:
        _form(screen, "Изменить цель", (("Цель", screen._plan.goal),),
              lambda v: screen.displayTrainingPlan(screen.trainingPlanner.adjustPlan(screen._plan.id, {"goal": v["Цель"]})))


def _training_history(screen):
    history = screen.trainingPlanner.getPlanHistory(screen._user.id)
    text = "\n".join(f"{item.createdDate:%d.%m.%Y} · {item.goal}" for item in history)
    messagebox.showinfo("История планов", text or "Планов пока нет.", parent=screen)


def _set_nutrition(screen, calories):
    screen.displayNutritionPlan(screen.nutritionAdvisor.createNutritionPlan(screen._user, calories))


def _meal_form(screen):
    if screen._nutrition:
        _form(screen, "Запись питания", (("Блюдо", ""), ("Калории", "0"), ("Белки, г", "0"),
                                       ("Жиры, г", "0"), ("Углеводы, г", "0")), screen.onLogMealClick)


def _nutrition_summary(screen, weekly):
    if screen._nutrition is None:
        screen._summaryLabel.set("")
        return
    identifier = screen._nutrition.id
    totals = screen.nutritionAdvisor.getWeeklyReport(identifier) if weekly else screen.nutritionAdvisor.getDailySummary(identifier, datetime.now())
    period = "За 7 дней" if weekly else "Сегодня"
    screen._summaryLabel.set(f"{period} · {totals['calories']} ккал · записей {totals['count']}\n"
                             f"Белки {totals['protein']:g} г · жиры {totals['fat']:g} г · углеводы {totals['carbs']:g} г")
