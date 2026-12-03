from datetime import datetime
from operation_dialog import OperationDialog, Step
from storage import BackupJob
from ui_feedback import confirm_action, interface_icon
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout,
    QFrame, QHeaderView, QLabel, QLineEdit, QStyledItemDelegate, QStyle, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)
from administration import PROTOCOLS, ROLES


class StatusBadge(QStyledItemDelegate):
    def paint(self, painter, option, index):
        text = str(index.data() or "")
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())
        good = text in ("активна", "доступен", "в сети")
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = option.rect.adjusted(8, 0, -4, 0)
        width = min(area.width(), option.fontMetrics.horizontalAdvance(text) + 22)
        pill = area.adjusted(0, 0, 0, 0)
        pill.setWidth(width)
        pill.setHeight(min(25, area.height()))
        pill.moveCenter(area.center())
        pill.moveLeft(area.left())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ddf2e9" if good else "#fbe4e9"))
        painter.drawRoundedRect(pill, 10, 10)
        painter.setPen(QPen(QColor("#135b43" if good else "#9a2940")))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, option.fontMetrics.elidedText(text, Qt.TextElideMode.ElideRight, width-6))
        painter.restore()


def table(headers):
    view = QTableWidget(0, len(headers))
    view.setHorizontalHeaderLabels(headers)
    view.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    for col, header in enumerate(headers):
        if header == "Статус":
            view.setItemDelegateForColumn(col, StatusBadge(view))
        elif header in ("Задержка", "Проверено", "Действия"):
            view.horizontalHeaderItem(col).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(42)
    view.setAlternatingRowColors(True)
    view.setShowGrid(False)
    view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    return view


def fill_row(view, row, values):
    for col, value in enumerate(values):
        item = QTableWidgetItem(str(value))
        if view.horizontalHeaderItem(col).text() in ("Задержка", "Проверено"):
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setToolTip(str(value))
        view.setItem(row, col, item)


class AccountDialog(QDialog):
    def __init__(self, admin, login, parent):
        super().__init__(parent)
        self.admin, self.previous = admin, login
        self.setWindowTitle("Учётная запись пользователя")
        self.setMinimumWidth(440)
        layout = QFormLayout(self)
        self.name, self.login, self.password = QLineEdit(), QLineEdit(), QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.role = QComboBox()
        self.role.addItems(ROLES)
        self.active = QCheckBox("Учётная запись активна")
        self.active.setChecked(True)
        if login:
            acc = admin.accounts[login]
            self.name.setText(acc.name)
            self.login.setText(acc.login)
            self.role.setCurrentText(acc.role)
            self.active.setChecked(acc.active)
            self.password.setPlaceholderText("Оставьте пустым, чтобы сохранить пароль")
        for label, field in [("ФИО", self.name), ("Логин", self.login), ("Роль", self.role), ("Новый пароль", self.password)]:
            layout.addRow(label, field)
        layout.addRow(self.active)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addRow(self.message)
        save, close = QPushButton("Сохранить"), QPushButton("Закрыть")
        save.setObjectName("primary")
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(close)
        buttons.addWidget(save)
        layout.addRow(buttons)
        save.clicked.connect(self.save)
        close.clicked.connect(self.reject)

    def save(self):
        if (self.previous and self.previous != self.admin.userId
                and self.admin.accounts[self.previous].active and not self.active.isChecked()):
            login = self.admin.accounts[self.previous].login
            if not confirm_action(self, "Блокировка учётной записи",
                                  f"Запретить вход пользователю «{login}»?", "Заблокировать"):
                return
        try:
            self.admin.manageUserAccount(self.previous, self.name.text(), self.login.text(),
                                         self.role.currentText(), self.active.isChecked(), self.password.text())
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        self.accept()


class AdminPage(QWidget):
    notice = Signal(str)

    def __init__(self, admin):
        super().__init__()
        self.admin = admin
        root = QVBoxLayout(self)
        head = QHBoxLayout()
        title = QLabel("Админ-панель")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch()
        backup = QPushButton("Создать бэкап")
        backup.setIcon(interface_icon("backup"))
        backup.setToolTip("Сохранить резервную копию базы PostgreSQL")
        backup.clicked.connect(self.backup)
        head.addWidget(backup)
        head.addSpacing(10)
        self.identity = QLabel()
        self.identity.setObjectName("identity")
        self.identity.setAlignment(Qt.AlignmentFlag.AlignRight)
        head.addWidget(self.identity)
        self.logout_button = QPushButton("Выход")
        head.addWidget(self.logout_button)
        root.addLayout(head)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        self.users = table(["ФИО", "Логин", "Роль", "Статус", "Действия"])
        users = QWidget()
        layout = QVBoxLayout(users)
        add = QPushButton("+ Добавить пользователя")
        add.setObjectName("primary")
        add.clicked.connect(lambda: self.edit(None))
        layout.addWidget(add, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.users)
        self.total = QLabel()
        self.total.setObjectName("hint")
        layout.addWidget(self.total)
        self.tabs.addTab(users, "Учётные записи")
        network = QWidget()
        layout = QVBoxLayout(network)
        self.summary = QLabel()
        summary_row = QHBoxLayout()
        self.summary.setObjectName("networkSummary")
        summary_row.addWidget(self.summary)
        summary_row.addStretch()
        check = QPushButton("Проверить снова")
        check.setToolTip("Пересчитать учебную диагностику · F5")
        check.clicked.connect(self.check_network)
        summary_row.addWidget(check)
        layout.addLayout(summary_row)
        self.nodes = table(["Узел", "IP-адрес", "Статус", "Задержка", "Проверено"])
        layout.addWidget(self.nodes)
        self.tabs.addTab(network, "Сеть и серверы")
        gateways = QWidget()
        body = QHBoxLayout(gateways)
        self.devices = table(["Шлюз", "Протокол", "Адрес", "Статус"])
        body.addWidget(self.devices, 3)
        settings = QFrame()
        settings.setObjectName("card")
        form = QFormLayout(settings)
        body.addWidget(settings, 2)
        self.selected = QLabel()
        self.selected.setObjectName("heading")
        form.addRow(self.selected)
        self.protocol = QComboBox()
        self.protocol.addItems(PROTOCOLS)
        self.address = QLineEdit()
        self.address.setPlaceholderText("Например, 10.0.1.22")
        self.address.setToolTip("Четыре числа от 0 до 255 через точку. Адрес должен быть уникальным среди шлюзов.")
        self.port, self.interval = QSpinBox(), QSpinBox()
        self.port.setRange(1, 65535)
        self.interval.setRange(1, 3600)
        self.interval.setSuffix(" с")
        for label, field in [("Протокол", self.protocol), ("Адрес", self.address), ("Порт", self.port), ("Интервал опроса", self.interval)]:
            form.addRow(label, field)
        save, ping = QPushButton("Сохранить настройки"), QPushButton("Проверить связь")
        save.setObjectName("primary")
        form.addRow(save)
        form.addRow(ping)
        self.message = QLabel()
        self.message.setWordWrap(True)
        form.addRow(self.message)
        save.clicked.connect(self.save_gateway)
        ping.clicked.connect(self.check_gateway)
        self.tabs.addTab(gateways, "IoT-шлюзы")
        self.devices.setRowCount(len(admin.gateways))
        for index in range(len(admin.gateways)):
            self.refresh_gateway(index)
        self.devices.currentCellChanged.connect(self.load_gateway)
        self.devices.selectRow(1)
        self.refresh_accounts()
        self.check_network()

    def refresh_accounts(self):
        self.users.setRowCount(len(self.admin.accounts))
        for row, acc in enumerate(self.admin.accounts.values()):
            fill_row(self.users, row, [acc.name, acc.login, acc.role, "активна" if acc.active else "заблокирована"])
            self.users.item(row, 3).setForeground(QColor("#17643b" if acc.active else "#a32828"))
            edit = QPushButton("Редактировать")
            edit.clicked.connect(lambda checked=False, login=acc.login: self.edit(login))
            self.users.setCellWidget(row, 4, edit)
        self.total.setText(f"Всего учётных записей: {self.users.rowCount()}")

    def edit(self, login):
        if AccountDialog(self.admin, login, self).exec() == QDialog.DialogCode.Accepted:
            self.refresh_accounts()
            self.admin.fullName = self.admin.accounts[self.admin.userId].name
            self.identity.setText(self.admin.fullName + "\nсистемный администратор")
            self.notice.emit("Учётная запись сохранена.")

    def check_network(self):
        rows = self.admin.runNetworkDiagnostics()
        stamp = datetime.now().strftime("%H:%M:%S")
        self.nodes.setRowCount(len(rows))
        for idx, (name, addr, latency) in enumerate(rows):
            fill_row(self.nodes, idx, [name, addr, "доступен" if latency else "недоступен", f"{latency} мс" if latency else "—", stamp])
            self.nodes.item(idx, 2).setForeground(QColor("#14654c" if latency else "#ac3042"))
        self.summary.setText(f"Узлы на связи: {sum(bool(r[2]) for r in rows)} из {len(rows)} · {stamp}")

    def refresh_gateway(self, row):
        g = self.admin.gateways[row]
        fill_row(self.devices, row, [g.name, g.protocol, g.address, "в сети" if g.online else "нет связи"])

        self.devices.item(row, 3).setForeground(QColor("#14654c" if g.online else "#ac3042"))

    def load_gateway(self, row, *_):
        if row < 0:
            return
        g = self.admin.gateways[row]
        self.selected.setText("Настройки шлюза " + g.name)
        self.protocol.setCurrentText(g.protocol)
        self.address.setText(g.address)
        self.port.setValue(g.port)
        self.interval.setValue(g.interval)
        self.message.clear()

    def save_gateway(self):
        row = self.devices.currentRow()
        try:
            self.admin.configureSensorConnection(self.admin.gateways[row], self.address.text(), self.protocol.currentText(), self.port.value(), self.interval.value())
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        self.refresh_gateway(row)
        self.message.clear()
        self.notice.emit("Настройки шлюза сохранены.")

    def check_gateway(self):
        g = self.admin.gateways[self.devices.currentRow()]
        self.message.setText(f"Учебная проверка {g.name}: " + ("на связи" if g.online else "нет связи"))

    def backup(self):
        job = BackupJob(self.admin.store)
        def publish():
            job.publish()
            self.admin.record_backup()
        steps = (
            Step("Подготовить временный файл", job.prepare),
            Step("Скопировать базу PostgreSQL", job.copy, background=job.target is not None),
            Step("Проверить структуру и целостность", job.verify, background=True),
            Step("Завершить резервное копирование", publish),
        )
        result = lambda: f"Копия сохранена · {job.target}" if job.target else "Тестовая копия прошла проверку."
        try:
            if OperationDialog(self, "Резервная копия", steps, result).start():
                self.notice.emit("Резервная копия готова.")
        finally:
            job.cleanup()
