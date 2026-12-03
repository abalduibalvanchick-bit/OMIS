from psycopg import Error as DatabaseError

from ui_feedback import confirm_action, interface_icon

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QGridLayout,
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QTextEdit, QVBoxLayout,
)


from training import BY_ID


class ManualControlDialog(QDialog):
    commandQueued = Signal()

    def __init__(self, incident, dispatcher, parent):
        super().__init__(parent)
        self.incident = incident
        self.dispatcher = dispatcher
        self.progress = {}
        self.setWindowTitle("Ручное управление")
        self.setMinimumWidth(780 if incident.gatewayManaged else 610)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)
        title = QLabel("Ручное управление")
        title.setObjectName("title")
        layout.addWidget(title)
        context = QLabel(f"{incident.locationZone}   ·   датчик {incident.sensorId}")
        context.setObjectName("hint")
        layout.addWidget(context)
        card = QFrame()
        card.setObjectName("card")
        grid = QGridLayout(card)
        grid.setContentsMargins(16, 12, 16, 14)
        grid.setSpacing(12)
        grid.setColumnStretch(0, 1)
        headers = ["Устройство", "Состояние", "Команда"]
        if incident.gatewayManaged:
            headers.append("Доставка команды")
        for col, name in enumerate(headers):
            caption = QLabel(name)
            caption.setObjectName("hint")
            grid.addWidget(caption, 0, col)
        self.rows = {}
        self.delivery_labels = {}
        for i, device in enumerate(BY_ID[incident.drillId].devices, 1):
            name = device.name
            line = QFrame()
            line.setObjectName("line")
            grid.addWidget(line, 2*i-1, 0, 1, len(headers))
            identity = QHBoxLayout()
            icon = QLabel()
            icon.setPixmap(interface_icon(device.icon).pixmap(20, 20))
            identity.addWidget(icon)
            device_title = QLabel(name)
            device_title.setWordWrap(True)
            identity.addWidget(device_title, 1)
            grid.addLayout(identity, 2*i, 0)
            status = QLabel()
            status.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(status, 2*i, 1)
            button = QPushButton()
            button.setMinimumWidth(117 if incident.gatewayManaged else 95)
            button.clicked.connect(lambda checked=False, device=device: self.apply(device))
            grid.addWidget(button, 2*i, 2)
            if incident.gatewayManaged:
                delivery = QLabel()
                delivery.setWordWrap(True)
                delivery.setObjectName("hint")
                delivery.setMinimumWidth(140)
                self.delivery_labels[name] = delivery
                grid.addWidget(delivery, 2*i, 3)
            self.rows[name] = (status, button)
            self.refresh(device)
        layout.addWidget(card)
        footer = QHBoxLayout()
        self.hint = QLabel("После квитанции шлюза состояние обновится." if incident.gatewayManaged
                           else "Учебные команды записываются в журнал.")
        self.hint.setWordWrap(True)
        self.hint.setObjectName("hint")
        footer.addWidget(self.hint, 1)
        close = QPushButton("Закрыть панель")
        close.setAutoDefault(False)
        close.clicked.connect(self.accept)
        footer.addWidget(close)
        layout.addLayout(footer)

    def set_progress(self, progress):
        self.progress = progress
        for device in BY_ID[self.incident.drillId].devices:
            self.refresh(device)

    def refresh(self, device):
        name, initial, target = device.name, device.initial, device.target
        forward, backward = device.command, device.reverse
        state = self.incident.deviceStates.get(name, target if name in self.incident.commands else initial)
        status, button = self.rows[name]
        progress = self.progress.get(name) if self.incident.gatewayManaged else None
        pending = progress is not None and not progress.received
        if self.incident.gatewayManaged:
            delivery = self.delivery_labels[name]
            state = (progress.confirmed or initial) if progress else initial
            if progress is None:
                delivery.setText("—")
            elif pending:
                stage = "Ожидает шлюз" if progress.sent else "Ожидает отправки"
                delivery.setText(f"{stage} · {progress.target}")
            elif progress.applied:
                delivery.setText("Выполнена шлюзом")
            else:
                delivery.setText("Заменена более новой командой")
        status.setText(state)
        if state == "Нет ответа":
            bg, fg = "#fff1c8", "#795000"
        elif state in ("Открыта", "Включена", "Включено", "Запущена"):
            bg, fg = "#def4eb", "#12634a"
        else:
            bg, fg = "#eaf0f6", "#465970"
        status.setStyleSheet(f"background: {bg}; color: {fg}; padding: 5px 8px; border-radius: 9px; font-weight: bold;")
        command = backward if state == target and backward else forward
        button.setText(command)
        button.setObjectName("manualBlue" if command in ("Включить", "Открыть") else "manualOutline")
        button.setEnabled(not pending and (state != target or bool(backward)))
        button.setAutoDefault(False)
        button.style().unpolish(button)
        button.style().polish(button)
        button.setAccessibleName(f"{command} · {name}")

    def apply(self, device):
        name, backward = device.name, device.reverse
        button = self.rows[name][1]
        try:
            accepted = self.dispatcher.manualOverride(self.incident, name, reverse=button.text() == backward)
        except DatabaseError:
            self.hint.setText("Команда не сохранена. Проверьте подключение к базе.")
            return
        if self.incident.gatewayManaged:
            self.commandQueued.emit()
        elif accepted:
            self.refresh(device)


class BrigadeDialog(QDialog):
    def __init__(self, incident, parent):
        super().__init__(parent)
        self.setWindowTitle("Вызов аварийной службы")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        title = QLabel("Учебный вызов бригады")
        title.setObjectName("heading")
        layout.addWidget(title)
        self.service = QComboBox()
        drill = BY_ID[incident.drillId]
        self.service.addItems(drill.services)
        self.place = QLineEdit("Северный завод, " + incident.locationZone)
        self.description = QTextEdit(f"{drill.title}. Датчик {incident.sensorId}: {incident.value:g} {incident.unit}, предел {incident.threshold:g} {incident.unit}.")
        form.addRow("Служба", self.service)
        form.addRow("Объект", self.place)
        form.addRow("Описание ситуации", self.description)
        layout.addLayout(form)
        self.sms = QCheckBox("Отправить SMS ответственным за цех")
        self.sms.setChecked(True)
        layout.addWidget(self.sms)
        layout.addWidget(QLabel("Учебная заявка · связь со службами имитируется"))
        buttons = QHBoxLayout()
        send = QPushButton("Отправить вызов")
        send.setObjectName("danger")
        cancel = QPushButton("Закрыть")
        buttons.addWidget(send)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        def update():
            send.setEnabled(bool(self.place.text().strip() and self.description.toPlainText().strip()))
        self.place.textChanged.connect(update)
        self.description.textChanged.connect(update)
        send.clicked.connect(self.confirm_send)
        cancel.clicked.connect(self.reject)

    def confirm_send(self):
        if confirm_action(self, "Подтверждение вызова",
                          f"Зарегистрировать учебный вызов службы «{self.service.currentText()}»?",
                          "Зарегистрировать"):
            self.accept()

    def record(self):
        sms = "да" if self.sms.isChecked() else "нет"
        return f"{self.service.currentText()} · {self.place.text()} · {self.description.toPlainText()} · SMS: {sms}"
