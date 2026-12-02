import tkinter as tk
from tkinter import messagebox, ttk

from services.notifications import remove_notification

from .canvas import BG
from .forms import _plain


class NotificationsScreen(tk.Frame):
    def __init__(self, parent, notificationManager, navigationManager, userId: int):
        super().__init__(parent, bg=BG)
        self.notificationManager = notificationManager
        self.notifications: list = []
        self._userId = userId
        panel = _plain(self, "Уведомления")
        self._list = tk.Listbox(panel, height=10, exportselection=False)
        self._list.pack(fill="both", expand=True)
        self._list.bind("<Double-Button-1>", lambda _event: _selected_notification(self, self.onNotificationClick))
        ttk.Button(panel, text="Прочитать все", command=self.onMarkAllReadClick).pack(fill="x", pady=(12, 4))
        ttk.Button(panel, text="Удалить", command=lambda: _selected_notification(self, self.onDeleteNotificationClick)).pack(fill="x")
        ttk.Button(panel, text="Главная", command=lambda: navigationManager.navigateTo("dashboard")).pack(fill="x", pady=8)
        self.loadNotifications(userId)

    def displayNotifications(self, notifications: list) -> None:
        self.notifications = notifications
        self._list.delete(0, "end")
        for item in notifications:
            self._list.insert("end", item.text if item.isRead else "● " + item.text)

    def onNotificationClick(self, notificationId: int) -> None:
        item = next((item for item in self.notifications if item.id == notificationId), None)
        if item is not None:
            self.notificationManager.markAsRead(notificationId)
            self.loadNotifications(self._userId)
            messagebox.showinfo("Уведомления", item.text, parent=self)

    def onMarkAllReadClick(self) -> None:
        for item in self.notificationManager.getUnread(self._userId):
            self.notificationManager.markAsRead(item.id)
        self.loadNotifications(self._userId)

    def onDeleteNotificationClick(self, notificationId: int) -> None:
        remove_notification(self.notificationManager, self._userId, notificationId)
        self.loadNotifications(self._userId)

    def loadNotifications(self, userId: int) -> None:
        self.displayNotifications(self.notificationManager.getAllNotifications(userId))


def _selected_notification(screen, action):
    selected = screen._list.curselection()
    if selected:
        action(screen.notifications[selected[0]].id)
