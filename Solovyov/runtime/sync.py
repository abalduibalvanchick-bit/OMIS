from datetime import datetime

from services.notifications import emit_scheduled_notification


def _sync_metrics(injector):
    user = injector.authManager.getCurrentUser()
    metrics = [metric for device in injector.deviceManager.getConnectedDevices()
               for metric in injector.deviceManager.readData(device)]
    if metrics:
        injector.dataManager.saveMetrics(metrics)
        now = datetime.now()
        for metric in injector.analyticsService.checkAnomalies(metrics):
            emit_scheduled_notification(injector.notificationManager, user.id,
                                        f"measurement:{metric.deviceId}:{metric.metricType}:{metric.timestamp}",
                                        "Некорректное значение измерения. Проверьте источник данных.",
                                        "measurement", now)
        injector.createAchievementSystem().checkAchievements(user.id, metrics)
    return bool(metrics)
