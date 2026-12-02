from datetime import datetime
from statistics import mean

from models import HealthReport
from settings import METRICS

from .data import DataManager


class AnalyticsService:
    def __init__(self, dataManager: DataManager):
        self._dataManager = dataManager
        self.normalRanges = {kind: (0, float("inf")) for kind in METRICS}

    def analyzeMetrics(self, metrics: list) -> object:
        return {"summary": self.calculateDailyStats(metrics), "flags": self.checkAnomalies(metrics)}

    def checkAnomalies(self, metrics: list) -> list:
        # Здесь проверяется целостность синтетических измерений.
        return [metric for metric in metrics
                if metric.metricType in self.normalRanges
                and not self.normalRanges[metric.metricType][0] <= metric.value <= self.normalRanges[metric.metricType][1]]

    def generateReport(self, userId: int, startDate: datetime, endDate: datetime) -> HealthReport:
        metrics = self._dataManager.getMetrics(userId, startDate, endDate)
        lines = []
        for kind, stats in self.calculateDailyStats(metrics).items():
            label, unit, *_ = METRICS[kind]
            lines.append(f"{label} · среднее {stats['average']:g}, минимум {stats['min']:g}, "
                         f"максимум {stats['max']:g} {unit} · {stats['count']} измерений")
        return HealthReport(0, startDate, endDate, "\n".join(lines) or "За период нет измерений.",
                            self.getRecommendations(metrics), userId)

    def getRecommendations(self, metrics: list) -> list[str]:
        if self.checkAnomalies(metrics):
            return ["Проверьте источник демонстрационных данных и повторите синхронизацию."]
        if not metrics:
            return ["Синхронизируйте демонстрационное устройство для построения статистики."]
        return []

    def calculateDailyStats(self, metrics: list) -> object:
        result = {}
        for kind in METRICS:
            values = [m.value for m in metrics if m.metricType == kind]
            if values:
                result[kind] = {"average": round(mean(values), 1), "min": min(values),
                                "max": max(values), "count": len(values)}
        return result

    def checkHealthTrends(self, metrics: list) -> object:
        return {kind: sorted((m for m in metrics if m.metricType == kind),
                             key=lambda m: m.timestamp) for kind in METRICS}
