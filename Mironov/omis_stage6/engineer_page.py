from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QFrame, QLabel, QTreeWidget,
    QTreeWidgetItem, QPushButton, QStackedWidget, QComboBox, QCheckBox,
    QDoubleSpinBox, QSpinBox, QDialog, QLineEdit,
)
from ui_feedback import interface_icon
from training import PROFILES
from engineer import SafetyRule, Sensor, UNITS, SCENARIOS, PROCEDURES


def choices(values):
    field = QComboBox()
    field.addItems(list(values))
    return field


class EquipmentDialog(QDialog):
    def __init__(self, engineer, parent):
        super().__init__(parent)
        self.engineer = engineer
        self.setWindowTitle("Подключение оборудования")
        self.setMinimumWidth(440)
        form = QFormLayout(self)
        self.kind = choices(["Датчик", "Линия"])
        self.measure = choices(UNITS)
        self.name = QLineEdit()
        self.place = QComboBox()
        self.gateway = QLineEdit()
        self.gateway.setPlaceholderText("GW-02 / адрес 0x1F")
        for label, field in [
            ("Что подключаем", self.kind), ("Тип измерения", self.measure),
            ("Название", self.name), ("Расположение", self.place),
            ("Идентификатор на IoT-шлюзе", self.gateway),
        ]:
            form.addRow(label, field)
        self.message = QLabel()
        self.message.setWordWrap(True)
        form.addRow(self.message)
        save, cancel = QPushButton("Сохранить"), QPushButton("Отмена")
        save.setObjectName("primary")
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        form.addRow(buttons)
        self.kind.currentIndexChanged.connect(self.locations)
        self.locations()
        save.clicked.connect(self.save)
        cancel.clicked.connect(self.reject)

    def locations(self):
        sensor = self.kind.currentIndex() == 0
        self.measure.setEnabled(sensor)
        self.gateway.setEnabled(sensor)
        self.place.clear()
        for zone, lines in self.engineer.lines.items():
            if sensor:
                for line in lines:
                    self.place.addItem(f"{zone} / {line}", [zone, line])
            else:
                self.place.addItem(zone, zone)
        self.name.setPlaceholderText("Т-16" if sensor else "Линия 3")

    def save(self):
        name = self.name.text().strip()
        if not name:
            self.message.setText("Введите название.")
            return
        place = self.place.currentData()
        try:
            if self.kind.currentIndex() == 0:
                gateway = self.gateway.text().strip()
                if not gateway:
                    raise ValueError("Укажите идентификатор на шлюзе.")
                self.engineer.add_sensor(Sensor(name, self.measure.currentText(), tuple(place), gateway))
            else:
                self.engineer.add_line(place, name)
        except ValueError as error:
            self.message.setText(str(error))
            return
        self.accept()


class EngineerPage(QWidget):
    notice = Signal(str)

    def __init__(self, engineer):
        super().__init__()
        self.engineer = engineer
        outer = QVBoxLayout(self)
        header = QHBoxLayout()
        title = QLabel("Панель инженера по безопасности")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch()
        self.identity = QLabel()
        self.identity.setObjectName("identity")
        self.identity.setAlignment(Qt.AlignmentFlag.AlignRight)
        header.addWidget(self.identity)
        self.logout_button = QPushButton("Выход")
        header.addWidget(self.logout_button)
        outer.addLayout(header)
        body = QHBoxLayout()
        outer.addLayout(body, 1)
        tree_card = QFrame()
        tree_card.setObjectName("card")
        left = QVBoxLayout(tree_card)
        equipment = QLabel("Оборудование")
        equipment.setObjectName("heading")
        left.addWidget(equipment)
        add = QPushButton("+ Подключить новую линию / датчик")
        add.setObjectName("primary")
        add.clicked.connect(self.connect_equipment)
        left.addWidget(add)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(16)
        self.tree.setAlternatingRowColors(True)
        left.addWidget(self.tree)
        body.addWidget(tree_card, 2)
        self.pages = QStackedWidget()
        body.addWidget(self.pages, 3)
        hint = QLabel("Выберите датчик в дереве,\nчтобы настроить правила реагирования")
        hint.setObjectName("emptyState")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty = QFrame()
        empty.setObjectName("card")
        empty_box = QVBoxLayout(empty)
        empty_box.addStretch()
        heading = QLabel("Настройка правила")
        heading.setObjectName("heading")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_box.addWidget(heading)
        empty_box.addWidget(hint)
        empty_box.addStretch()
        self.pages.addWidget(empty)
        card = QFrame()
        card.setObjectName("card")
        self.pages.addWidget(card)
        panel = QVBoxLayout(card)
        self.title = QLabel()
        self.title.setObjectName("heading")
        panel.addWidget(self.title)
        self.guide = QLabel()
        self.guide.setWordWrap(True)
        self.guide.setObjectName("profileGuide")
        panel.addWidget(self.guide)
        form = QFormLayout()
        panel.addLayout(form)
        self.warning, self.alarm = QDoubleSpinBox(), QDoubleSpinBox()
        for field in (self.warning, self.alarm):
            field.setRange(-10000, 10000)
        self.delay = QSpinBox()
        self.delay.setRange(0, 3600)
        self.delay.setSuffix(" с")
        self.delay.setToolTip("Сколько секунд показание должно оставаться выше аварийного порога. 0 — мгновенное срабатывание.")
        self.warning.setToolTip("Порог предупреждения должен быть ниже аварийного.")
        self.alarm.setToolTip("Показание должно превышать этот порог, чтобы началась проверка.")
        self.scenario, self.procedure = choices(SCENARIOS), choices(PROCEDURES)
        for label, field in [
            ("Порог предупреждения", self.warning), ("Порог аварии", self.alarm),
            ("Задержка срабатывания", self.delay), ("Сценарий реагирования", self.scenario),
            ("Регламент действий", self.procedure),
        ]:
            form.addRow(label, field)
        self.confirmation = QCheckBox("Требовать подтверждения аварии диспетчером")
        self.journal = QCheckBox("Записывать срабатывания в журнал событий")
        panel.addWidget(self.confirmation)
        panel.addWidget(self.journal)
        panel.addStretch()
        self.message = QLabel()
        self.message.setWordWrap(True)
        panel.addWidget(self.message)
        row = QHBoxLayout()
        save, cancel = QPushButton("Сохранить правило"), QPushButton("Отмена")
        save.setObjectName("primary")
        self.defaults = QPushButton("По умолчанию")
        self.defaults.setToolTip("Подставить учебный профиль этого датчика. Для применения нажмите «Сохранить правило».")
        self.defaults.clicked.connect(self.restore_defaults)
        row.addWidget(self.defaults)
        row.addWidget(save)
        row.addWidget(cancel)
        panel.addLayout(row)
        save.clicked.connect(self.save)
        cancel.clicked.connect(self.reset_selection)
        self.tree.currentItemChanged.connect(self.select_sensor)
        self.fill_tree()

    def reset_selection(self):
        self.tree.setCurrentItem(None)
        self.pages.setCurrentIndex(0)

    def fill_tree(self):
        self.tree.clear()
        root = QTreeWidgetItem(self.tree, ["Предприятие «Северный завод»"])
        for zone, lines in self.engineer.lines.items():
            branch = QTreeWidgetItem(root, [zone])
            branch.setIcon(0, interface_icon("folder"))
            for line in lines:
                group = QTreeWidgetItem(branch, [line])
                for sensor in self.engineer.sensors.values():
                    if sensor.location == (zone, line):
                        item = QTreeWidgetItem(group, [f"Датчик {sensor.sensorId} · {sensor.sensorType.lower()}"])
                        item.setIcon(0, interface_icon("sensor"))
                        item.setData(0, Qt.ItemDataRole.UserRole, sensor.sensorId)
        self.tree.expandAll()
        self.reset_selection()

    def select_sensor(self, item, previous):
        name = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        if name is None:
            self.pages.setCurrentIndex(0)
            return
        sensor = self.engineer.sensors[name]
        rule = self.engineer.rules.get(name)
        self.title.setText(f"Правило для датчика {name} ({sensor.sensorType.lower()})")
        for field in (self.warning, self.alarm):
            field.setSuffix(" " + UNITS[sensor.sensorType])
        _, warn, alarm, delay = PROFILES[sensor.sensorType]
        unit = UNITS[sensor.sensorType]
        self.guide.setText(f"Учебные ориентиры · {sensor.sensorType.lower()}\n"
                           f"Предупреждение выше {warn:g} {unit}   ·   Авария выше {alarm:g} {unit}   ·   Выдержка {delay} с")
        self.warning.setToolTip(f"Выше этого значения появляется предупреждение. Типовой порог стенда: {warn:g} {unit}.")
        self.alarm.setToolTip(f"При непрерывном превышении в течение выдержки регистрируется авария. "
                              f"Типовой предел стенда: {alarm:g} {unit}. Равенство превышением не считается.")
        self.scenario.clear()
        if name in ("Т-14", "Г-15") or (rule and rule.scenario == SCENARIOS[0]):
            self.scenario.addItem(SCENARIOS[0])
        self.scenario.addItem(SCENARIOS[1])
        self.put_rule(rule or self.engineer.default_rule(name))
        self.message.clear()
        self.pages.setCurrentIndex(1)

    def put_rule(self, rule):
        self.warning.setValue(rule.minThreshold)
        self.alarm.setValue(rule.maxThreshold)
        self.delay.setValue(rule.delay)
        self.scenario.setCurrentText(rule.scenario)
        self.procedure.setCurrentText(rule.procedure)
        self.confirmation.setChecked(rule.confirmation)
        self.journal.setChecked(rule.journal)

    def restore_defaults(self):
        item = self.tree.currentItem()
        name = item.data(0, Qt.ItemDataRole.UserRole)
        self.put_rule(self.engineer.default_rule(name))
        self.message.setText("Подставлены значения по умолчанию. Сохраните правило, чтобы применить.")

    def save(self):
        name = self.tree.currentItem().data(0, Qt.ItemDataRole.UserRole)
        rule = SafetyRule(name, self.warning.value(), self.alarm.value(), self.delay.value(),
                          self.scenario.currentText(), self.procedure.currentText(),
                          self.confirmation.isChecked(), self.journal.isChecked())
        try:
            self.engineer.setThresholds(rule)
        except ValueError as error:
            self.message.setText(str(error))
            return
        self.reset_selection()
        self.notice.emit("Правило датчика сохранено.")

    def connect_equipment(self):
        dialog = EquipmentDialog(self.engineer, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.fill_tree()
            self.notice.emit("Дерево оборудования обновлено.")
