import tkinter as tk
from tkinter import END, Listbox, Toplevel, messagebox, ttk

from .canvas import BG, INK


def _plain(screen, title):
    content = tk.Frame(screen, bg=BG, padx=22, pady=24)
    content.pack(fill="both", expand=True)
    heading = tk.Label(content, text=title, bg=BG, fg=INK, font=("Arial", 22, "bold"), justify="left")
    heading.pack(anchor="w", pady=(0, 22))
    content.bind("<Configure>", lambda event: heading.configure(wraplength=max(220, event.width-44)))
    return content


def _field(parent, title, value="", secret=False):
    ttk.Label(parent, text=title).pack(anchor="w", pady=(9, 2))
    entry = ttk.Entry(parent, show="*" if secret else "")
    entry.insert(0, value)
    entry.pack(fill="x")
    return entry


def _header(screen, title, navigation):
    panel = _plain(screen, title)
    bar = ttk.Frame(panel)
    bar.pack(fill="x", pady=(0, 12))
    for label, page in (("Главная", "dashboard"), ("Лекарства", "medication"),
                        ("Тренировки", "training"), ("Друзья", "social")):
        ttk.Button(bar, text=label, command=lambda p=page: navigation.navigateTo(p)).pack(side="left", expand=True, fill="x")
    return panel


def _form(parent, title, fields, submit):
    dialog = Toplevel(parent)
    dialog.title(title)
    dialog.transient(parent.winfo_toplevel())
    panel = ttk.Frame(dialog, padding=15)
    panel.pack(fill="both", expand=True)
    entries = {}
    for label, default in fields:
        ttk.Label(panel, text=label).pack(anchor="w", pady=(6, 2))
        if isinstance(default, tuple):
            entry = ttk.Combobox(panel, values=default, state="readonly", width=32)
            entry.current(0)
        else:
            entry = ttk.Entry(panel, width=34)
            entry.insert(0, default)
        entry.pack(fill="x")
        entries[label] = entry

    def save():
        try:
            submit({label: entry.get() for label, entry in entries.items()})
        except (ValueError, OverflowError) as error:
            messagebox.showerror(title, str(error), parent=dialog)
        else:
            dialog.destroy()

    ttk.Button(panel, text="Сохранить", command=save).pack(fill="x", pady=(12, 0))
    next(iter(entries.values())).focus_set()
    dialog.grab_set()
    return dialog


def _list(panel, title, height=5):
    ttk.Label(panel, text=title).pack(anchor="w", pady=(8, 3))
    area = ttk.Frame(panel)
    area.pack(fill="x")
    box = Listbox(area, height=height, exportselection=False)
    bar = ttk.Scrollbar(area, command=box.yview)
    box.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    box.pack(side="left", fill="x", expand=True)
    return box


def _select(box, rows, action):
    if box.curselection():
        action(rows[box.curselection()[0]])


def _fill(box, rows, label):
    box.delete(0, END)
    for item in rows:
        box.insert(END, label(item))


def _buttons(panel, *buttons):
    row = ttk.Frame(panel)
    row.pack(fill="x", pady=3)
    for title, action in buttons:
        ttk.Button(row, text=title, command=action).pack(side="left", expand=True, fill="x")
    return row
