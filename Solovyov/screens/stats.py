from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

from settings import METRICS

from .canvas import BG, BLUE, INK, _button, _mockup, _plot, _rectangle, _render, _tabs, _text, _xy


PERIODS = {"День": 1, "Неделя": 7, "Месяц": 30}


class StatsScreen(tk.Frame):
    def __init__(self, parent, dataManager, analyticsService, navigationManager, userId: int):
        super().__init__(parent, bg=BG)
        self.dataManager = dataManager
        self.analyticsService = analyticsService
        self.selectedPeriod: str = "День"
        self._navigation = navigationManager
        self._userId = userId
        self._metricType = "pulse"
        self._summary = {}
        self._series = []
        _mockup(self, "stats", _draw_stats)
        self.loadData()

    def displayChart(self, metricType: str, period: str) -> None:
        self._metricType, self.selectedPeriod = metricType, period
        metrics = self.dataManager.getMetricsByType(self._userId, metricType, *_dates(period))
        self._series = metrics
        self._summary = self.analyticsService.calculateDailyStats(metrics).get(metricType, {})
        _render(self)

    def onPeriodChange(self, period: str) -> None:
        self.displayChart(self._metricType, period)

    def onMetricTypeChange(self, metricType: str) -> None:
        self.displayChart(metricType, self.selectedPeriod)

    def exportReport(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt",
                                            filetypes=[("Текстовый отчёт", "*.txt")])
        if not path:
            return
        report = self.analyticsService.generateReport(self._userId, *_dates(self.selectedPeriod))
        try:
            contents = "\n".join((report.summary, *report.recommendations))
            Path(path).write_text(contents + "\n", encoding="utf-8")
        except OSError:
            messagebox.showerror("Экспортировать отчёт", "Не удалось сохранить файл.", parent=self)

    def loadData(self) -> None:
        self.displayChart(self._metricType, self.selectedPeriod)


def _dates(period):
    end = datetime.now()
    midnight = end.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight - timedelta(days=PERIODS[period] - 1), end


def _select_metric(screen):
    menu = tk.Menu(screen, tearoff=False)
    for kind, data in METRICS.items():
        menu.add_command(label=data[0], command=lambda kind=kind: screen.onMetricTypeChange(kind))
    x, y = _xy(screen, 170, 324)
    menu.post(screen.winfo_rootx() + int(x), screen.winfo_rooty() + int(y))


def _draw_stats(screen):
    screen._targets = []
    regions = ((169, 167, 273, 220), (287, 167, 406, 220), (421, 167, 539, 220))
    for bounds, period in zip(regions, PERIODS):
        if screen.selectedPeriod != "День" and period in {"День", screen.selectedPeriod}:
            active = screen.selectedPeriod == period
            color = BLUE if active else "#dedede"
            x1, y1, x2, y2 = bounds
            radius = 8
            points = (x1, y1+radius, x1, y1, x1+radius, y1, x2-radius, y1,
                      x2, y1, x2, y1+radius, x2, y2-radius, x2, y2, x2-radius, y2,
                      x1+radius, y2, x1, y2, x1, y2-radius)
            scaled = [coordinate for x, y in zip(points[::2], points[1::2]) for coordinate in _xy(screen, x, y)]
            screen._canvas.create_polygon(*scaled, smooth=True, fill=color, outline="")
            _text(screen, (x1+x2)/2, 194, period, 18, active, "white" if active else INK)
        _button(screen, bounds, lambda period=period: screen.onPeriodChange(period))
    label, unit, color, _ = METRICS[screen._metricType]
    _rectangle(screen, (143, 435, 166, 637), BG)
    _rectangle(screen, (170, 362, 654, 648), "#ffffff")
    _rectangle(screen, (176, 659, 648, 706), BG)
    _plot(screen, screen._series, (184, 385, 637, 635), color,
          (unit, "%H:%M" if screen.selectedPeriod == "День" else "%d.%m"))
    _text(screen, 213, 291, f"{label} ▼", 21, color="#080808", anchor="w")
    _button(screen, (169, 255, 666, 324), lambda: _select_metric(screen))
    for y, label, key in ((744, "Среднее", "average"), (789, "Максимум", "max"), (833, "Минимум", "min")):
        value = screen._summary.get(key)
        measure = f"{value:g} {unit}" if value is not None else "—"
        _text(screen, 171, y, f"{label}: {measure}", 18, anchor="w")
    _button(screen, (169, 892, 665, 960), screen.exportReport)
    _tabs(screen, screen._navigation, (182, 1115, 648, 1195))
