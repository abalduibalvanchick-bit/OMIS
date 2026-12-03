from PySide6.QtGui import QIcon
from ui_feedback import ASSETS

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)


class LoginPage(QWidget):
    submitted = Signal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Система реагирования на аварийные ситуации")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        subtitle = QLabel("Вход для сотрудников предприятия")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        layout.addSpacing(18)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(420)
        form = QVBoxLayout(card)
        form.setContentsMargins(26, 24, 26, 24)
        form.setSpacing(9)
        heading = QLabel("Вход в систему")
        heading.setObjectName("heading")
        form.addWidget(heading)
        form.addWidget(QLabel("Логин"))
        self.login = QLineEdit()
        self.login.setPlaceholderText("Логин")
        self.login.setToolTip("Ниже можно нажать на логин нужной роли.")
        form.addWidget(self.login)
        form.addWidget(QLabel("Пароль"))
        self.password = QLineEdit()
        self.password.setPlaceholderText("Пароль")
        self.eye = self.password.addAction(QIcon(str(ASSETS / "eye-off.svg")), QLineEdit.ActionPosition.TrailingPosition)
        self.eye.setCheckable(True)
        self.eye.toggled.connect(self.toggle_password)
        self.toggle_password(False)
        form.addWidget(self.password)
        self.remember = QCheckBox("Запомнить логин")
        self.remember.setToolTip("Сохраняет логин на этом компьютере.")
        form.addWidget(self.remember)
        self.enter = QPushButton("Войти")
        self.enter.setObjectName("primary")
        form.addWidget(self.enter)
        self.error = QLabel()
        self.error.setObjectName("error")
        self.error.hide()
        form.addWidget(self.error)
        line = QFrame()
        line.setObjectName("line")
        form.addWidget(line)
        roles = QGridLayout()
        roles.setVerticalSpacing(2)
        for i, (role, login) in enumerate((
            ("Диспетчер", "o.smirnov"), ("Инженер", "e.kuznetsova"),
            ("Администратор", "i.volkov"), ("Аналитик", "a.belova"),
        )):
            label = QLabel(role)
            label.setObjectName("hint")
            roles.addWidget(label, i, 0)
            pick = QPushButton(login)
            pick.setObjectName("loginChoice")
            pick.setToolTip(f"Подставить логин для роли «{role}»")
            pick.clicked.connect(lambda checked=False, login=login: self.choose_login(login))
            roles.addWidget(pick, i, 1)
        form.addLayout(roles)
        form.addWidget(QLabel("Учебный пароль  ·  demo"))
        layout.addWidget(card, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.enter.clicked.connect(self.submitted.emit)
        self.password.returnPressed.connect(self.submitted.emit)
        self.login.returnPressed.connect(self.password.setFocus)

    def choose_login(self, login):
        self.login.setText(login)
        self.reset_password()
        self.error.hide()
        self.password.setFocus()

    def toggle_password(self, visible):
        self.password.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)
        self.eye.setIcon(QIcon(str(ASSETS / ("eye.svg" if visible else "eye-off.svg"))))
        title = "Скрыть пароль" if visible else "Показать пароль"
        self.eye.setText(title)
        self.eye.setToolTip(title)

    def reset_password(self):
        self.password.clear()
        self.eye.setChecked(False)
