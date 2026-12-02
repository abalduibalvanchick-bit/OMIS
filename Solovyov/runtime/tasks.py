from datetime import datetime, timedelta

from services.medication import medication_reminders
from services.notifications import emit_scheduled_notification


def _run_scheduled_tasks(app):
    injector = app.injector
    user = injector.authManager.getCurrentUser()
    if user is None:
        return
    now = datetime.now()
    if medication_reminders(injector.createMedicationManager(), now):
        app._root.bell()
    if injector.navigationManager.getCurrentScreen() == "notifications" and app._screen is not None:
        app._screen.loadNotifications(user.id)
    end = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=now.weekday())
    start = end - timedelta(days=7)
    key = f"weekly:{start.date()}"
    db = injector.dataManager._db
    if db.execute("SELECT 1 FROM scheduled_events WHERE userId=? AND eventKey=?", (user.id, key)).fetchone():
        return
    if not injector.dataManager.getMetrics(user.id, start, end - timedelta(microseconds=1)):
        return
    report = injector.analyticsService.generateReport(user.id, start, end - timedelta(microseconds=1))
    directory = injector._database_path.parent / "reports"
    directory.mkdir(exist_ok=True)
    filename = directory / f"weekly-{user.id}-{start.date()}.txt"
    filename.write_text(f"Неделя {start:%d.%m.%Y} – {(end-timedelta(days=1)):%d.%m.%Y}\n{report.summary}\n",
                        encoding="utf-8")
    emit_scheduled_notification(injector.notificationManager, user.id, key,
                                f"Сформирован недельный отчёт. Файл {filename.name}", "weekly", now)


def _tick(app):
    try:
        _run_scheduled_tasks(app)
    except OSError:
        # Локальное хранилище отчётов может быть временно недоступно.
        pass
    finally:
        app._timer = app._root.after(30_000, lambda: _tick(app))
