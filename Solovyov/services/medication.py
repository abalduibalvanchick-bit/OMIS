from dataclasses import replace
from datetime import datetime, time

from extension_models import MedicationIntake, MedicationReminder

from .data import _read_rows
from .notifications import emit_scheduled_notification


class MedicationManager:
    def __init__(self, dataManager, notificationManager, userId):
        self.reminders = []
        self._db = dataManager._db
        self._notification = notificationManager
        self._userId = userId

    def createReminder(self, reminder: MedicationReminder) -> MedicationReminder:
        name = reminder.medicationName.strip()
        if not name:
            raise ValueError("Укажите название.")
        with self._db:
            cursor = self._db.execute(
                """INSERT INTO medication_reminders
                   (medicationName,dosage,scheduledTime,frequency,isActive,userId) VALUES (?,?,?,?,?,?)""",
                (name, reminder.dosage, reminder.scheduledTime.isoformat(), reminder.frequency,
                 reminder.isActive, self._userId),
            )
        self.getActiveReminders(self._userId)
        return replace(reminder, id=cursor.lastrowid, medicationName=name, userId=self._userId)

    def updateReminder(self, reminderId: int, reminder: MedicationReminder) -> bool:
        name = reminder.medicationName.strip()
        if not name:
            raise ValueError("Укажите название.")
        with self._db:
            cursor = self._db.execute(
                """UPDATE medication_reminders SET medicationName=?,dosage=?,scheduledTime=?,frequency=?,isActive=?
                   WHERE id=? AND userId=?""",
                (name, reminder.dosage, reminder.scheduledTime.isoformat(), reminder.frequency,
                 reminder.isActive, reminderId, self._userId),
            )
        self.getActiveReminders(self._userId)
        return bool(cursor.rowcount)

    def deleteReminder(self, reminderId: int) -> None:
        # Архивируем, чтобы сохранить историю приёмов.
        with self._db:
            self._db.execute("UPDATE medication_reminders SET isActive=0 WHERE id=? AND userId=?",
                             (reminderId, self._userId))
        self.getActiveReminders(self._userId)

    def getActiveReminders(self, userId: int) -> list:
        self.reminders = _read_rows(
            self._db, """SELECT * FROM medication_reminders WHERE userId=? AND isActive=1
                         ORDER BY scheduledTime,id""", (userId,), MedicationReminder,
            scheduledTime=time.fromisoformat, isActive=bool,
        )
        return self.reminders.copy()

    def recordIntake(self, intake: MedicationIntake) -> None:
        with self._db:
            self._db.execute(
                """INSERT INTO medication_intake(reminderId,intakeTime,isTaken,comment)
                   SELECT id,?,?,? FROM medication_reminders WHERE id=? AND userId=?""",
                (intake.intakeTime.isoformat(), intake.isTaken, intake.comment, intake.reminderId, self._userId),
            )

    def getIntakeHistory(self, reminderId: int) -> list:
        return _read_rows(
            self._db, """SELECT i.* FROM medication_intake i JOIN medication_reminders r
                         ON i.reminderId=r.id WHERE r.id=? AND r.userId=? ORDER BY i.intakeTime DESC,i.id DESC""",
            (reminderId, self._userId), MedicationIntake, intakeTime=datetime.fromisoformat, isTaken=bool,
        )

    def checkInteractions(self, medications: list) -> list:
        if not medications:
            return []
        return ["Проверка лекарственных взаимодействий недоступна в локальной версии."]


def medication_history(manager):
    reminders = manager._db.execute("SELECT id,medicationName FROM medication_reminders WHERE userId=?",
                                    (manager._userId,))
    entries = [(row["medicationName"], entry) for row in reminders
               for entry in manager.getIntakeHistory(row["id"])]
    return sorted(entries, key=lambda item: item[1].intakeTime, reverse=True)


def medication_reminders(manager, now):
    emitted = False
    for reminder in manager.getActiveReminders(manager._userId):
        if reminder.frequency == "По будням" and now.weekday() >= 5:
            continue
        if now.time() >= reminder.scheduledTime:
            emitted |= emit_scheduled_notification(manager._notification, reminder.userId, f"reminder:{reminder.id}:{now.date()}",
                                        f"Напоминание по вашему расписанию. {reminder.medicationName}",
                                        "medication", now)
    return emitted
