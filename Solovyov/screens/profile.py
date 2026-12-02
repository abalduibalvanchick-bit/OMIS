from dataclasses import replace
from math import isfinite
import tkinter as tk
from tkinter import messagebox, ttk

from models import User
from services.auth import issue_recovery_code
from settings import GOALS

from .canvas import BG, _button, _mockup, _render, _tabs, _text, _xy
from .forms import _field, _plain


class ProfileScreen(tk.Frame):
    def __init__(self, parent, dataManager, deviceManager, navigationManager, user: User, logout, recoveryCode):
        super().__init__(parent, bg=BG)
        self.dataManager = dataManager
        self.deviceManager = deviceManager
        self.currentUser = user
        self._navigation = navigationManager
        self._logout = logout
        self._recoveryCode = recoveryCode
        if navigationManager.getCurrentScreen() == "devices":
            _device_form(self)
        else:
            _mockup(self, "profile", _draw_profile)
            self.loadUserData(user.id)

    def displayProfile(self, user: User) -> None:
        self.currentUser = user
        _render(self)

    def onUpdateProfileClick(self, userData: object) -> None:
        name = userData["name"].strip()
        try:
            age = int(userData["age"])
            weight = float(userData["weight"].replace(",", "."))
            height = float(userData["height"].replace(",", "."))
        except ValueError:
            raise ValueError("Проверьте возраст, вес и рост.") from None
        if not name or age < 0 or not all(isfinite(number) and number >= 0 for number in (weight, height)):
            raise ValueError("Проверьте имя, возраст, вес и рост.")
        updated = replace(self.currentUser, name=name, age=age, weight=weight,
                          height=height, gender=userData["gender"].strip())
        if self.dataManager.updateProfile(updated):
            self.displayProfile(updated)

    def onDeviceSettingsClick(self) -> None:
        self._navigation.navigateTo("devices")

    def onGoalChange(self, goal: str) -> None:
        updated = replace(self.currentUser, goal=goal)
        if self.dataManager.updateProfile(updated):
            self.displayProfile(updated)

    def loadUserData(self, userId: int) -> None:
        user = self.dataManager.getUserProfile(userId)
        if user is not None:
            self.displayProfile(user)


def _draw_profile(screen):
    screen._targets = []
    user = screen.currentUser
    _text(screen, 427, 362, user.name, 26, True)
    _text(screen, 427, 403, user.email, 17, color="#5b5b5b")
    entries = (
        (550, f"Возраст: {user.age} лет"),
        (625, f"Вес: {user.weight:g} кг"),
        (700, f"Рост: {user.height:g} см"),
        (774, f"Пол: {user.gender or '—'}"),
        (846, f"Цель: {user.goal or '—'} ▼"),
    )
    for y, caption in entries:
        _text(screen, 197, y, caption, 21, color="#080808", anchor="w")
    devices = screen.deviceManager.getConnectedDevices()
    name = devices[0].deviceType + " ✓" if devices else "Подключить устройство"
    _text(screen, 198, 1072, name, 17, color="#080808", anchor="w")
    _button(screen, (181, 830, 677, 877), lambda: _goal_menu(screen))
    _button(screen, (181, 905, 677, 965), lambda: _edit_profile(screen))
    _button(screen, (181, 1045, 552, 1098), screen.onDeviceSettingsClick)
    for x, title, action in (
        (345, "Лекарства", lambda: screen._navigation.navigateTo("medication")),
        (447, "Друзья", lambda: screen._navigation.navigateTo("social")),
        (545, "Код входа", screen._recoveryCode),
        (630, "Выйти", screen._logout),
    ):
        _text(screen, x, 1009, title, 16, color="#245bc6")
        _button(screen, (x-43, 985, x+43, 1034), action)
    _tabs(screen, screen._navigation, (193, 1112, 664, 1197))


def _goal_menu(screen):
    menu = tk.Menu(screen, tearoff=False)
    for goal in GOALS:
        menu.add_command(label=goal, command=lambda goal=goal: screen.onGoalChange(goal))
    x, y = _xy(screen, 183, 879)
    menu.post(screen.winfo_rootx() + int(x), screen.winfo_rooty() + int(y))


def _edit_profile(screen):
    editor = tk.Toplevel(screen)
    editor.title("Редактировать профиль")
    editor.transient(screen.winfo_toplevel())
    panel = ttk.Frame(editor, padding=16)
    panel.pack(fill="both", expand=True)
    user = screen.currentUser
    fields = {
        "name": _field(panel, "Имя", user.name),
        "age": _field(panel, "Возраст", str(user.age)),
        "weight": _field(panel, "Вес, кг", f"{user.weight:g}"),
        "height": _field(panel, "Рост, см", f"{user.height:g}"),
        "gender": _field(panel, "Пол", user.gender),
    }

    def save():
        try:
            screen.onUpdateProfileClick({key: entry.get() for key, entry in fields.items()})
        except ValueError as error:
            messagebox.showerror("Профиль", str(error), parent=editor)
        else:
            editor.destroy()

    ttk.Button(panel, text="Сохранить", command=save).pack(fill="x", pady=(12, 0))
    editor.grab_set()


def _device_form(screen):
    panel = _plain(screen, "Подключение")
    selection = tk.Listbox(panel, height=6, exportselection=False)
    selection.pack(fill="x")
    devices = []

    def refresh():
        devices[:] = screen.deviceManager.findDevices()
        selection.delete(0, "end")
        for device in devices:
            suffix = " ✓" if device.isConnected else ""
            selection.insert("end", device.deviceType + suffix)

    def connect():
        if selection.curselection():
            screen.deviceManager.connectDevice(devices[selection.curselection()[0]].id)
            refresh()

    def disconnect():
        if selection.curselection():
            screen.deviceManager.disconnectDevice(devices[selection.curselection()[0]].id)
            refresh()

    ttk.Button(panel, text="Подключить", command=connect).pack(fill="x", pady=10)
    ttk.Button(panel, text="Отключить", command=disconnect).pack(fill="x")
    ttk.Button(panel, text="Главная", command=lambda: screen._navigation.navigateTo("dashboard")).pack(fill="x")
    refresh()


def _show_recovery_code(injector):
    parent = injector._app._root
    if not messagebox.askyesno("Код входа", "Создать новый одноразовый код? Предыдущий код перестанет действовать.", parent=parent):
        return
    code = issue_recovery_code(injector.authManager)
    parent.clipboard_clear()
    parent.clipboard_append(code)
    messagebox.showinfo("Код входа", f"Сохраните этот одноразовый код. Он скопирован.\n\n{code}", parent=parent)
