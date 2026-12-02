from datetime import datetime

from models import HealthMetric, Notification, User
from settings import DEMO_EMAIL, DEMO_PASSWORD


def _demo_data(injector):
    demo = User(name="Александр Иванов", age=25, weight=70, height=175,
                gender="Мужской", goal="Похудение", email=DEMO_EMAIL)
    if not injector.authManager.register(demo, DEMO_PASSWORD):
        return
    injector.authManager.login(DEMO_EMAIL, DEMO_PASSWORD)
    user = injector.authManager.getCurrentUser()
    injector.deviceManager.connectDevice("watch-demo")
    device = injector.deviceManager.getConnectedDevices()[0]
    metrics = injector.deviceManager.readData(device)
    now = datetime.now().replace(microsecond=0)
    # The sample dashboard in the mockup starts with these four values.
    metrics.extend(HealthMetric(0, kind, value, now, device.id, user.id) for kind, value in
                   (("steps", 7500.0), ("pulse", 72.0), ("calories", 450.0), ("sleep", 7.5)))
    injector.dataManager.saveMetrics(metrics)
    injector.notificationManager.sendNotification(Notification(
        0, "Демонстрационный набор измерений готов к просмотру.", "demo", now, False, user.id
    ))
    injector.authManager.logout()
