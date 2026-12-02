from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

from extension_models import MedicationIntake, MedicationReminder
from services.medication import medication_history

from .canvas import BG
from .forms import _buttons, _fill, _form, _header, _list, _select


class MedicationScreen(tk.Frame):
    def __init__(self, parent, medicationManager, notificationManager, navigation, userId):
        super().__init__(parent, bg=BG)
        self.medicationManager = medicationManager
        self.notificationManager = notificationManager
        self._userId = userId
        self._items = []
        panel = _header(self, "Лекарства", navigation)
        self._reminders = _list(panel, "Моё расписание", 6)
        _buttons(panel, ("Добавить", lambda: _reminder_form(self)),
                 ("Изменить", lambda: _select(self._reminders, self._items,
                                              lambda r: self.onEditReminderClick(r.id))),
                 ("Архивировать", lambda: _select(self._reminders, self._items,
                                                 lambda r: _archive_reminder(self, r.id))))
        _buttons(panel, ("Отметить приём", lambda: _select(self._reminders, self._items,
                                                        lambda r: self.onRecordIntakeClick(r.id))),
                 ("История", lambda: _select(self._reminders, self._items,
                                             lambda r: _show_intake(self, r.id))))
        self._history = _list(panel, "История выбранного напоминания", 7)
        _buttons(panel, ("Экспорт истории", lambda: _export_intake(self)),
                 ("Взаимодействия", lambda: _interaction_status(self)))
        self.loadReminders(userId)

    def displayReminders(self, reminders: list) -> None:
        self._items = reminders
        _fill(self._reminders, reminders,
              lambda r: f"{r.scheduledTime:%H:%M}  {r.medicationName}  {r.dosage}  ·  {r.frequency}")

    def onCreateReminderClick(self, reminderData: object) -> None:
        self.medicationManager.createReminder(_reminder_data(reminderData, self._userId))
        self.loadReminders(self._userId)

    def onRecordIntakeClick(self, reminderId: int) -> None:
        def save(values):
            self.medicationManager.recordIntake(MedicationIntake(
                0, reminderId, datetime.now(), values["Отметка"] == "Принято", values["Комментарий"],
            ))
            _show_intake(self, reminderId)

        _form(self, "Отметить приём", (("Отметка", ("Принято", "Пропущено")), ("Комментарий", "")), save)

    def onEditReminderClick(self, reminderId: int) -> None:
        reminder = next((item for item in self._items if item.id == reminderId), None)
        if reminder is not None:
            _reminder_form(self, reminder)

    def loadReminders(self, userId: int) -> None:
        self.displayReminders(self.medicationManager.getActiveReminders(userId))


def _reminder_data(values, userId):
    try:
        scheduled = datetime.strptime(values["Время (ЧЧ:ММ)"], "%H:%M").time()
    except ValueError:
        raise ValueError("Введите время в формате ЧЧ:ММ.") from None
    return MedicationReminder(0, values["Название"], values["Дозировка (как указано в назначении)"],
                              scheduled, values["Повтор"], True, userId)


def _reminder_form(screen, reminder=None):
    frequencies = ("Каждый день", "По будням")
    if reminder is not None and reminder.frequency == "По будням":
        frequencies = frequencies[::-1]

    def submit(values):
        if reminder is None:
            screen.onCreateReminderClick(values)
        else:
            screen.medicationManager.updateReminder(reminder.id, _reminder_data(values, screen._userId))
            screen.loadReminders(screen._userId)

    _form(screen, "Напоминание",
          (("Название", reminder.medicationName if reminder else ""),
           ("Дозировка (как указано в назначении)", reminder.dosage if reminder else ""),
           ("Время (ЧЧ:ММ)", reminder.scheduledTime.strftime("%H:%M") if reminder else "08:00"),
           ("Повтор", frequencies)), submit)


def _archive_reminder(screen, reminderId):
    screen.medicationManager.deleteReminder(reminderId)
    screen.loadReminders(screen._userId)
    _show_intake(screen, reminderId)


def _show_intake(screen, reminderId):
    _fill(screen._history, screen.medicationManager.getIntakeHistory(reminderId),
          lambda row: f"{row.intakeTime:%d.%m %H:%M} · "
                      f"{'Принято' if row.isTaken else 'Пропущено'} {row.comment}")


def _export_intake(screen):
    path = filedialog.asksaveasfilename(parent=screen, defaultextension=".txt",
                                       filetypes=[("Текстовый файл", "*.txt")])
    if not path:
        return
    lines = ["Журнал приёма по отметкам пользователя"]
    for name, intake in medication_history(screen.medicationManager):
        status = "Принято" if intake.isTaken else "Пропущено"
        lines.append(f"{intake.intakeTime:%d.%m.%Y %H:%M} · {name} · {status} · {intake.comment}")
    try:
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        messagebox.showerror("Экспорт истории", "Не удалось сохранить файл.", parent=screen)


def _interaction_status(screen):
    medications = [r.medicationName for r in screen._items]
    lines = screen.medicationManager.checkInteractions(medications)
    messagebox.showinfo("Взаимодействия", "\n".join(lines) or "Добавьте запись в расписание.", parent=screen)
