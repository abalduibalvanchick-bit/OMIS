import tkinter as tk
from tkinter import messagebox, ttk

from models import User
from services.auth import reset_password

from .canvas import BG, INK, _button, _font, _mockup, _xy
from .forms import _field, _plain


class LoginScreen(tk.Frame):
    def __init__(self, parent, authManager, navigationManager, errors):
        super().__init__(parent, bg=BG)
        self.authManager = authManager
        self.navigationManager = navigationManager
        self.emailField: str = ""
        self.passwordField: str = ""
        self._errors = errors
        page = navigationManager.getCurrentScreen()
        if page == "register":
            _register_form(self)
        elif page == "recovery":
            _recovery_form(self)
        elif page == "error":
            panel = _plain(self, "Экран ошибки")
            message, target = errors["last"]
            ttk.Label(panel, text=message, wraplength=270).pack(fill="x")
            ttk.Button(panel, text="Повторить", command=lambda: navigationManager.navigateTo(target)).pack(pady=18)
        else:
            _mockup(self, "login", _draw_login)
            self._entries = []
            self._values = [tk.StringVar(self), tk.StringVar(self)]
            _login_entries(self)

    def onLoginClick(self, email: str, password: str) -> None:
        self.emailField, self.passwordField = email, password
        if self.validateInput() and self.authManager.login(email, password):
            self.navigationManager.navigateTo("dashboard")
        else:
            self.showError("Неверный логин или пароль.")

    def onRegisterClick(self) -> None:
        self.navigationManager.navigateTo("register")

    def validateInput(self) -> bool:
        return bool(self.emailField.strip() and self.passwordField)

    def showError(self, message: str) -> None:
        self._errors["last"] = (message, self.navigationManager.getCurrentScreen())
        self.navigationManager.navigateTo("error")


def _login_entries(screen):
    def sync(*_args):
        screen.emailField, screen.passwordField = (value.get() for value in screen._values)

    for index, value in enumerate(screen._values):
        widget = tk.Entry(screen._canvas, textvariable=value, show="*" if index else "",
                          bg="#fcfcfc", fg=INK, relief="flat", borderwidth=0, highlightthickness=0)
        value.trace_add("write", sync)
        widget.bind("<Return>", lambda _event: screen.onLoginClick(screen.emailField, screen.passwordField))
        screen._entries.append(widget)


def _draw_login(screen):
    screen._targets = []
    for widget, y in zip(screen._entries, (440, 529)):
        x1, y1 = _xy(screen, 190, y)
        x2, y2 = _xy(screen, 660, y + 47)
        widget.configure(font=_font(screen, 22))
        # Preserve the placeholder from the draft until the field receives focus.
        if widget.get() or widget == screen._canvas.focus_get():
            widget.place(x=x1, y=y1, width=x2-x1, height=y2-y1)
        else:
            widget.place_forget()
        if not widget.winfo_manager():
            _button(screen, (175, y-8, 671, y+57),
                    lambda widget=widget, x1=x1, y1=y1, x2=x2, y2=y2: _focus_field(widget, x1, y1, x2, y2))
    _button(screen, (175, 623, 672, 699), lambda: screen.onLoginClick(screen.emailField, screen.passwordField))
    _button(screen, (310, 710, 535, 767), lambda: screen.navigationManager.navigateTo("recovery"))
    _button(screen, (175, 844, 672, 916), screen.onRegisterClick)


def _focus_field(widget, x1, y1, x2, y2):
    widget.place(x=x1, y=y1, width=x2-x1, height=y2-y1)
    widget.focus_set()


def _register_form(screen):
    panel = _plain(screen, "Экран регистрации")
    name, email, password = (_field(panel, "Имя"), _field(panel, "Email"), _field(panel, "Пароль", secret=True))

    def register():
        user = User(name=name.get(), email=email.get())
        if screen.authManager.register(user, password.get()):
            screen.onLoginClick(email.get(), password.get())
        else:
            screen.showError("Проверьте имя, адрес и пароль. Пароль должен содержать хотя бы 8 символов.")

    ttk.Button(panel, text="Зарегистрироваться", command=register).pack(fill="x", pady=9)
    ttk.Button(panel, text="Назад", command=screen.navigationManager.goBack).pack(fill="x")


def _recovery_form(screen):
    panel = _plain(screen, "Восстановление пароля")
    email = _field(panel, "Email")
    code = _field(panel, "Одноразовый код из профиля")
    password = _field(panel, "Новый пароль", secret=True)

    def submit():
        try:
            reset_password(screen.authManager, email.get(), code.get(), password.get())
        except ValueError as error:
            messagebox.showerror("Восстановление пароля", str(error), parent=screen)
        else:
            messagebox.showinfo("Восстановление пароля", "Пароль изменён. Войдите с новым паролем.", parent=screen)
            screen.navigationManager.navigateTo("login")

    ttk.Button(panel, text="Изменить пароль", command=submit).pack(fill="x", pady=9)
    ttk.Button(panel, text="Назад", command=screen.navigationManager.goBack).pack(fill="x")
