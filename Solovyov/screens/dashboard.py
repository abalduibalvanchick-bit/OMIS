from datetime import datetime
import tkinter as tk
from tkinter import messagebox

from models import User

from .canvas import BG, _button, _mockup, _plot, _rectangle, _render, _tabs, _text


class DashboardScreen(tk.Frame):
    def __init__(self, parent, dataManager, navigationManager, user: User, syncMetrics):
        super().__init__(parent, bg=BG)
        self.dataManager = dataManager
        self.navigationManager = navigationManager
        self.currentMetrics: list = []
        self._user = user
        self._syncMetrics = syncMetrics
        _mockup(self, "dashboard", _draw_dashboard)
        self.updateDisplay()

    def displayMetrics(self, metrics: list) -> None:
        self.currentMetrics = metrics
        _render(self)

    def onRefreshClick(self) -> None:
        if self._syncMetrics():
            self.updateDisplay()
        else:
            messagebox.showinfo("Обновление", "Подключите устройство в профиле.", parent=self)

    def onNotificationClick(self) -> None:
        self.navigationManager.navigateTo("notifications")

    def onStatsClick(self) -> None:
        self.navigationManager.navigateTo("stats")

    def onProfileClick(self) -> None:
        self.navigationManager.navigateTo("profile")

    def updateDisplay(self) -> None:
        end = datetime.now()
        start = end.replace(hour=0, minute=0, second=0, microsecond=0)
        self.displayMetrics(self.dataManager.getMetrics(self._user.id, start, end))


def _draw_dashboard(screen):
    screen._targets = []
    user = screen._user
    latest = {}
    for item in screen.currentMetrics:
        latest[item.metricType] = item.value
    _text(screen, 162, 107, f"Привет, {user.name.split()[0]}! 👋", 29, True, anchor="w")
    steps = latest.get("steps", 0)
    cells = (
        (278, 257, f"{steps:,.0f} / 10,000"),
        (532, 257, f'{latest.get("pulse", 0):g} уд/мин'),
        (277, 434, f'{latest.get("calories", 0):g} ккал'),
        (532, 435, f'{latest.get("sleep", 0):g} часов'),
    )
    for x, y, value in cells:
        _text(screen, x, y, value, 20, True, "#090909")
    if steps > 0:
        _rectangle(screen, (175, 289, 175 + min(steps / 10_000, 1) * 233, 303), "#326ecd")
    _plot(screen, [item for item in screen.currentMetrics if item.metricType == "steps"],
          (166, 694, 643, 791), "#245bc6", labels=(None, None))
    _button(screen, (538, 81, 586, 130), screen.onNotificationClick)
    _button(screen, (596, 77, 658, 137), screen.onProfileClick)
    _button(screen, (160, 522, 650, 589), screen.onRefreshClick)
    _tabs(screen, screen.navigationManager, (174, 1090, 618, 1185), stats_action=screen.onStatsClick)
