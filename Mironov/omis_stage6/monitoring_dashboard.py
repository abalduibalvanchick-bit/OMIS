from math import ceil
from time import monotonic
from training import DRILLS, BY_ID, DEFAULT_DRILL, PROFILES, completed_goals
from engineer import UNITS
from alarm_visuals import AlarmBanner, SensorMarker, COLORS
from ui_feedback import ASSETS
from psycopg import Error as DatabaseError

from PySide6.QtCore import QPointF, Qt, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox, QProgressBar, QListWidget, QDialog, QSplitter, QStackedWidget, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)


from incident import Incident
from emergency_dialogs import BrigadeDialog, ManualControlDialog


class Trend(QWidget):
    """Учебный ряд измерений из карточки показателя."""

    def __init__(self, values, color):
        super().__init__()
        self.values = values
        self.color = QColor(color)
        self.setMinimumHeight(44)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = self.rect().adjusted(3, 5, -3, -5)
        painter.setPen(QColor("#d8dfe7"))
        painter.drawLine(area.bottomLeft(), area.bottomRight())
        low, high = min(self.values), max(self.values)
        points = QPolygonF()
        for index, value in enumerate(self.values):
            x = area.left() + index * area.width() / (len(self.values) - 1)
            y = area.bottom() - (value - low) * area.height() / (high - low or 1)
            points.append(QPointF(x, y))
        area_points = QPolygonF(points)
        area_points.append(QPointF(points[-1].x(), area.bottom()))
        area_points.append(QPointF(points[0].x(), area.bottom()))
        fill = QLinearGradient(0, area.top(), 0, area.bottom())
        tint = QColor(self.color)
        tint.setAlpha(53)
        fill.setColorAt(0, tint)
        tint.setAlpha(3)
        fill.setColorAt(1, tint)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawPolygon(area_points)
        painter.setPen(QPen(self.color, 2))
        painter.drawPolyline(points)


class MonitoringDashboard(QWidget):
    notice = Signal(str)
    gatewayProgressChanged = Signal(dict)

    def __init__(self, dispatcher, rules, collection, notifications):
        super().__init__()
        self.collection = collection
        self.engineer = collection.detection.engineer
        self.drill = DEFAULT_DRILL
        self.notifications = notifications
        self.currentFloorMap = "Северный завод"
        self.isAudioAlarmActive = False
        self.alarm_muted = False
        self.alarm_sound = QSoundEffect(self)
        self.alarm_sound.setSource(QUrl.fromLocalFile(str(ASSETS / "alarm.wav")))
        self.alarm_sound.setLoopCount(QSoundEffect.Loop.Infinite.value)
        self.alarm_sound.setVolume(0.35)
        self.alarm_sound.playingChanged.connect(self.update_sound_flag)
        self.command_progress = {}
        self.gateway_timer = QTimer(self)
        self.gateway_timer.setInterval(500)
        self.gateway_timer.timeout.connect(self.refresh_gateway_progress)
        self.dispatcher = dispatcher
        self.rules = rules
        self.incident = None
        self.markers = {}
        self.zones = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 15, 20, 18)
        header = QHBoxLayout()
        heading = QLabel("Рабочее место диспетчера")
        heading.setObjectName("title")
        header.addWidget(heading)
        header.addStretch()
        self.identity = QLabel()
        self.identity.setObjectName("identity")
        self.identity.setAlignment(Qt.AlignmentFlag.AlignRight)
        header.addWidget(self.identity)
        self.logout_button = QPushButton("Выход")
        header.addWidget(self.logout_button)
        layout.addLayout(header)
        self.subtitle = QLabel("Экран общего мониторинга")
        layout.addWidget(self.subtitle)
        self.banner = AlarmBanner()
        self.banner.setWordWrap(True)
        self.sample_timer = QTimer(self)
        self.sample_timer.setInterval(min(collection.pollRateMs, 1000))
        self.sample_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.sample_timer.timeout.connect(self.check_demo)
        self.flash_timer = QTimer(self)
        self.flash_timer.setInterval(40)
        self.flash_timer.timeout.connect(self.flash_alarm)
        self.pulse_started = 0.0
        layout.addWidget(self.banner)
        self.banner.hide()
        self.delay_progress = QProgressBar()
        self.delay_progress.setObjectName("delayProgress")
        self.delay_progress.setAccessibleName("Выдержка аварийного порога")
        self.delay_progress.setTextVisible(False)
        layout.addWidget(self.delay_progress)
        self.delay_progress.hide()

        body = QSplitter(Qt.Orientation.Horizontal)
        body.setChildrenCollapsible(False)
        body.addWidget(self.renderFacilityMap())
        self.side = QStackedWidget()
        normal = QWidget()
        metrics = QVBoxLayout(normal)
        metrics.setContentsMargins(0, 0, 0, 0)
        self.state = QLabel("Состояние объекта: норма\nНа связи 48 из 48 датчиков")
        self.state.setObjectName("normal")
        metrics.addWidget(self.state)
        self.metric_widgets = []
        self.histories = {}
        for title, value, color, values in [
            ("Температура Т-14, °C", "47 °C", "#d26900", [41,43,42,44,46,45,47,46,48,47]),
            ("Давление в котельной, бар", "5,3 бар", "#3268e3", [5,4.9,5.1,5,5.2,5.1,5.1,5.4,5.3,5.3]),
            ("Концентрация газа, % НКПР", "4 %", "#14824a", [3,3,4,3,4,5,4,4,5,4]),
        ]:
            card = QFrame()
            card.setObjectName("card")
            box = QVBoxLayout(card)
            row = QHBoxLayout()
            caption = QLabel(title)
            row.addWidget(caption)
            row.addStretch()
            value_label = QLabel(value)
            value_label.setStyleSheet(f"font-weight: bold; color: {color}")
            row.addWidget(value_label)
            box.addLayout(row)
            trend = Trend(values, color)
            box.addWidget(trend, 1)
            self.metric_widgets.append((caption, value_label, trend))
            if title.startswith("Температура"):
                self.temperature = value_label
                self.temperature_trend = trend
            metrics.addWidget(card, 1)
        self.side.addWidget(normal)
        self.side.addWidget(self.alert_panel())
        self.side.setMinimumWidth(300)
        body.addWidget(self.side)
        body.setStretchFactor(0, 2)
        body.setStretchFactor(1, 1)
        layout.addWidget(body, 1)
        self.simulate = QPushButton("Учебная тревога")
        self.simulate.setObjectName("primary")
        self.simulate.clicked.connect(self.start_demo)
        self.simulate.setToolTip("Запустить выбранное упражнение с действующим правилом инженера.")
        self.normalize = QPushButton("Вернуть показание в норму")
        self.normalize.setToolTip("Вернуть учебное показание датчика к исходному значению.")
        self.normalize.clicked.connect(self.normalize_demo)
        self.normalize.hide()
        controls = QHBoxLayout()
        self.picker = QComboBox()
        self.picker.setAccessibleName("Учебные сценарии по сложности")
        self.picker.setMaxVisibleItems(len(DRILLS))
        for drill in DRILLS:
            self.picker.addItem(f"{drill.level}  ·  {drill.title}", drill.key)
            self.picker.setItemData(self.picker.count()-1, drill.brief, Qt.ItemDataRole.ToolTipRole)
        self.picker.setCurrentIndex(self.picker.findData(DEFAULT_DRILL.key))
        self.picker.currentIndexChanged.connect(self.select_drill)
        controls.addWidget(self.picker, 1)
        controls.addWidget(self.simulate)
        controls.addWidget(self.normalize)
        self.select_drill()
        layout.addLayout(controls)
        self.actions = QWidget()
        row = QHBoxLayout(self.actions)
        row.setContentsMargins(0, 0, 0, 0)
        for text, handler in [
            ("Подтвердить аварию", self.confirm),
            ("Ручной перехват", self.manual_control),
            ("Вызов бригады", self.call_brigade),
        ]:
            button = QPushButton(text)
            button.setObjectName({"Подтвердить аварию": "primary", "Вызов бригады": "danger"}.get(text, ""))
            button.clicked.connect(handler)
            row.addWidget(button)
        self.mute = QPushButton("Отключить звук")
        self.mute.clicked.connect(self.toggle_alarm_sound)
        row.addWidget(self.mute)
        row.addStretch()
        layout.addWidget(self.actions)
        self.actions.hide()
        active = [inc for inc in dispatcher.incidents.values() if inc.status == "Активна"]
        if active:
            self.showEmergencyModal(active[-1])


    def renderFacilityMap(self):
        panel = QFrame()
        panel.setObjectName("map")
        box = QVBoxLayout(panel)
        title = QLabel("Интерактивная карта объекта")
        title.setObjectName("heading")
        box.addWidget(title)
        grid = QGridLayout()
        areas = [
            ("Цех №1", ["Т-11", "Д-12"], 0, 0, 3),
            ("Цех №2", ["Т-14", "Г-15"], 0, 3, 3),
            ("Склад", ["Д-41"], 1, 0, 2),
            ("Котельная", ["Д-31", "Р-32"], 1, 2, 2),
            ("Адм. корпус", [], 1, 4, 2),
        ]
        for name, sensors, row, column, span in areas:
            zone = QFrame()
            self.zones[name] = zone
            zone.setObjectName("card")
            inner = QVBoxLayout(zone)
            caption = QLabel(name)
            caption.setStyleSheet("font-weight: bold")
            inner.addWidget(caption)
            inner.addStretch()
            if not sensors:
                none = QLabel("датчиков нет")
                none.setObjectName("hint")
                inner.addWidget(none, alignment=Qt.AlignmentFlag.AlignCenter)
            for sensor in sensors:
                marker = SensorMarker(sensor, name)
                self.markers[sensor] = marker
                inner.addWidget(marker, alignment=Qt.AlignmentFlag.AlignCenter)
            inner.addStretch()
            grid.addWidget(zone, row, column, 1, span)
        box.addLayout(grid, 1)
        legend = QHBoxLayout()
        legend.addStretch()
        for state, color in COLORS.items():
            label = QLabel(f'<span style="color:{color}">●</span> {state}')
            label.setObjectName("hint")
            legend.addWidget(label)
        box.addLayout(legend)
        return panel

    def alert_panel(self):
        panel = QFrame()
        panel.setObjectName("card")
        layout = QVBoxLayout(panel)
        heading = QLabel("Оповещения инцидента")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        self.incident_info = QLabel()
        self.incident_info.setObjectName("incidentInfo")
        self.incident_info.setWordWrap(True)
        layout.addWidget(self.incident_info)
        self.command_status = QLabel()
        self.command_status.setWordWrap(True)
        self.command_status.setObjectName("hint")
        self.command_status.hide()
        layout.addWidget(self.command_status)
        self.goals_title = QLabel()
        self.goals_title.setObjectName("heading")
        layout.addWidget(self.goals_title)
        self.goals = QListWidget()
        self.goals.setWordWrap(True)
        self.goals.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.goals.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.goals.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.goals, 1)
        self.call_title = QLabel("Зарегистрированные учебные вызовы")
        self.calls = QListWidget()
        self.calls.setMaximumHeight(100)
        layout.addWidget(self.call_title)
        layout.addWidget(self.calls)
        return panel

    def select_drill(self):
        self.drill = BY_ID[self.picker.currentData()]
        sensor = self.engineer.sensors[self.drill.sensor]
        self.subtitle.setText(self.drill.brief)
        self.subtitle.setWordWrap(True)
        self.banner.hide()
        self.configure_metrics(sensor)
        for marker in self.markers.values():
            marker.set_state("норма")
        self.state.setText(f"{sensor.location[0]} · {sensor.sensorId}\nГотов к учебному сценарию")
        self.state.setStyleSheet("")

    def configure_metrics(self, sensor):
        ids = [sensor.sensorId] + [sid for sid in ("Т-14", "Р-32", "Г-15") if sid != sensor.sensorId][:2]
        initial = {"Т-14": [41,43,42,44,46,45,47,46,48,47],
                   "Р-32": [5,4.9,5.1,5,5.2,5.1,5.1,5.4,5.3,5.3],
                   "Г-15": [3,3,4,3,4,5,4,4,5,4]}
        for sid, (label, value, trend) in zip(ids, self.metric_widgets):
            kind = self.engineer.sensors[sid].sensorType
            unit = UNITS[kind]
            samples = self.histories.setdefault(sid, initial.get(sid, [PROFILES[kind][0]]*10))
            label.setText(f"{kind} · {sid}")
            value.setText(f"{samples[-1]:g} {unit}")
            trend.values = samples
            trend.update()

    def start_demo(self):
        if self.incident is not None or self.sample_timer.isActive():
            return
        sensor = self.engineer.sensors[self.drill.sensor]
        self.collection.sources = [sensor]
        self.collection.reset(sensor.sensorId)
        sensor.lastValue = self.drill.reading
        self.check_demo()

    def normalize_demo(self):
        sensor = self.collection.sources[0]
        sensor.lastValue = PROFILES[sensor.sensorType][0]
        self.check_demo()

    def check_demo(self):
        sensor = self.collection.sources[0]
        sid = sensor.sensorId
        rule = self.rules[sid]
        unit = UNITS[sensor.sensorType]
        incidents = self.collection.broadcast(self.drill)
        reading = self.collection.latest.get(sid)
        if reading:
            self.histories[sid] = [*self.histories[sid][1:], reading.value]
            self.configure_metrics(sensor)
        else:
            self.temperature.setText("—")
        if sid in self.collection.pending:
            remaining = ceil(self.collection.remaining(sid))
            elapsed = rule.delay-remaining
            self.banner.setText(f"{sid} · {reading.value:g} {unit} при пределе {rule.maxThreshold:g} {unit}  ·  "
                                f"выдержка {100*elapsed//max(1,rule.delay)} %  ·  ещё {remaining} с")
            self.banner.set_mode(False)
            self.banner.show()
            self.delay_progress.setRange(0, rule.delay)
            self.delay_progress.setValue(elapsed)
            self.delay_progress.show()
            self.state.setText("✓ Измерение получено\n◷ Проверяется выдержка\n○ Регистрация инцидента")
            self.state.setStyleSheet("background: #fff1c8; color: #744700")
            self.markers[sid].set_state("предупреждение")
            self.simulate.setEnabled(False)
            self.picker.setEnabled(False)
            self.normalize.show()
            if not self.sample_timer.isActive():
                self.sample_timer.start()
            return
        was_pending = self.sample_timer.isActive()
        self.sample_timer.stop()
        self.delay_progress.hide()
        self.normalize.hide()
        self.simulate.setEnabled(True)
        self.picker.setEnabled(True)
        if incidents:
            self.showEmergencyModal(incidents[0])
            return
        self.banner.hide()
        warning = reading is not None and reading.value > rule.minThreshold
        self.markers[sid].set_state("предупреждение" if warning else "норма")
        if reading is None:
            text = f"{sid} · нет связи. Проверка прервана."
        elif warning:
            text = (f"Предупреждение · {sid}: {reading.value:g} {unit}\n"
                    f"Выше {rule.minThreshold:g} {unit}, аварийный предел {rule.maxThreshold:g} {unit} не превышен.")
        else:
            text = f"{sid} · {reading.value:g} {unit} в норме. Авария не зарегистрирована."
        self.state.setText(text)
        self.state.setWordWrap(True)
        self.state.setStyleSheet("background:#fff1c8; color:#744700" if warning or not reading else "")
        if was_pending:
            self.notice.emit(text)

    def showEmergencyModal(self, inc: Incident):
        self.incident = inc
        self.alarm_muted = False
        self.command_progress = {}
        self.command_status.setVisible(inc.gatewayManaged)
        self.picker.setCurrentIndex(self.picker.findData(inc.drillId))
        self.drill = BY_ID[inc.drillId]
        sensor = self.engineer.sensors[inc.sensorId]
        history = self.histories[inc.sensorId]
        if history[-1] != inc.value:
            self.histories[inc.sensorId] = [*history[1:], inc.value]
        self.configure_metrics(sensor)
        self.banner.setText(f"АВАРИЯ · {inc.locationZone} · {inc.sensorId}: {inc.value:g} {inc.unit} "
                            f"(порог {inc.threshold:g} {inc.unit}) · {inc.timestamp:%H:%M:%S}")
        self.incident_info.setText(f"{self.drill.title}\n{self.drill.brief}")
        self.calls.clear()
        self.call_title.hide()
        self.calls.hide()
        for _, kind, message in inc.events:
            if kind == "Вызовы аварийных служб":
                self.add_call(message)
        self.subtitle.setText(f"{self.drill.level} уровень · {self.drill.title}")
        self.refresh_gateway_progress()
        self.refresh_goals()
        self.set_alarm_view(True)

    def completed_goals(self):
        confirmed = None
        if self.incident.gatewayManaged:
            confirmed = {name: progress.confirmed for name, progress in self.command_progress.items()
                         if progress.confirmed is not None}
        return completed_goals(self.incident, confirmed)

    def refresh_goals(self):
        completed = self.completed_goals()
        self.goals.clear()
        targets = {d.name: d.target for d in self.drill.devices}
        for name in self.drill.goals:
            label = f"{name} · {targets[name]}" if name in targets else f"Вызов · {name}"
            self.goals.addItem(("✓  " if name in completed else "○  ") + label)
            self.goals.item(self.goals.count()-1).setToolTip(label)
            self.goals.item(self.goals.count()-1).setForeground(QColor("#147152" if name in completed else "#40536b"))
        self.goals_title.setText(f"Задания   {sum(g in completed for g in self.drill.goals)} / {len(self.drill.goals)}")

    def refresh_gateway_progress(self):
        if self.incident is None or not self.incident.gatewayManaged:
            return
        try:
            progress = self.dispatcher.archive.store.command_progress(self.incident.incidentId)
        except DatabaseError:
            self.command_status.setText("Шлюз · не удалось обновить статусы команд")
            return
        executed = sum(command.received and command.applied for command in progress.values())
        waiting = sum(not command.received for command in progress.values())
        replaced = len(progress) - executed - waiting
        summary = f"Шлюз · ожидают: {waiting} · выполнены: {executed}"
        if replaced:
            summary += f" · заменены: {replaced}"
        self.command_status.setText(summary)
        if progress != self.command_progress:
            self.command_progress = progress
            self.gatewayProgressChanged.emit(progress)
            self.refresh_goals()

    def update_sound_flag(self):
        self.isAudioAlarmActive = self.alarm_sound.isPlaying()

    def update_alarm_sound(self):
        self.mute.setText("Включить звук" if self.alarm_muted else "Отключить звук")
        if self.incident is not None and self.isVisible() and not self.alarm_muted:
            if not self.alarm_sound.isPlaying():
                self.alarm_sound.play()
        else:
            self.alarm_sound.stop()

    def toggle_alarm_sound(self):
        if self.incident is not None:
            self.alarm_muted = not self.alarm_muted
            self.update_alarm_sound()

    def flash_alarm(self):
        phase = ((monotonic() - self.pulse_started) / 2.8) % 1
        self.banner.phase = phase
        self.banner.update()
        for marker in self.markers.values():
            if marker.state == "авария":
                marker.phase = phase
                marker.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self.incident:
            self.flash_timer.start()
            if self.incident.gatewayManaged:
                self.refresh_gateway_progress()
                self.gateway_timer.start()
        self.update_alarm_sound()

    def hideEvent(self, event):
        self.flash_timer.stop()
        self.gateway_timer.stop()
        self.alarm_sound.stop()
        super().hideEvent(event)

    def set_alarm_view(self, active):
        if active and self.isVisible() and self.incident.gatewayManaged:
            self.gateway_timer.start()
        else:
            self.gateway_timer.stop()
        self.update_alarm_sound()
        self.banner.set_mode(active)
        self.pulse_started = monotonic()
        if active and self.isVisible():
            self.flash_timer.start()
        else:
            self.flash_timer.stop()
        self.banner.setVisible(active)
        self.actions.setVisible(active)
        self.simulate.setVisible(not active)
        self.side.setCurrentIndex(int(active))
        self.picker.setVisible(not active)
        zone = self.zones[self.engineer.sensors[self.drill.sensor].location[0]]
        zone.setStyleSheet("QFrame#card {background: #ffeded; border: 2px solid #ca3235}" if active else "")
        self.markers[self.drill.sensor].set_state("авария" if active else "норма")

    def manual_control(self):
        self.refresh_gateway_progress()
        dialog = ManualControlDialog(self.incident, self.dispatcher, self)
        dialog.set_progress(self.command_progress)
        dialog.commandQueued.connect(self.refresh_gateway_progress)
        self.gatewayProgressChanged.connect(dialog.set_progress)
        try:
            dialog.exec()
        finally:
            self.gatewayProgressChanged.disconnect(dialog.set_progress)
            dialog.deleteLater()
        self.refresh_goals()

    def call_brigade(self):
        dialog = BrigadeDialog(self.incident, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            details = dialog.record()
            archive = self.dispatcher.archive
            if dialog.sms.isChecked():
                self.notifications.broadcastSMS(details)
            self.incident.record("Вызовы аварийных служб", details)
            with archive.store.transaction():
                archive.save_incident(self.incident)
                archive.logOperatorAction(self.dispatcher.userId, details)
            self.add_call(details)
            self.refresh_goals()
            self.notice.emit("Учебный вызов зарегистрирован.")

    def add_call(self, details):
        service = details.split(" · ", 1)[0]
        self.calls.addItem(f"{self.calls.count() + 1}. {service}")
        self.calls.item(self.calls.count() - 1).setToolTip(details)
        self.call_title.show()
        self.calls.show()
        self.calls.scrollToBottom()

    def confirm(self):
        self.refresh_gateway_progress()
        completed = self.completed_goals()
        count = sum(g in completed for g in self.drill.goals)
        result = f"Выполнено заданий: {count} из {len(self.drill.goals)}"
        self.incident.record("Действия операторов", f"{self.drill.title} · {result}")
        self.dispatcher.confirmAlarm(self.incident.incidentId)
        self.incident = None
        self.set_alarm_view(False)
        self.state.setText(f"Учебная тревога подтверждена\n{result}")
        self.state.setStyleSheet("background: #e8f0fa; color: #284766")
        self.subtitle.setText("Экран общего мониторинга")
        self.notice.emit("Учебная тревога подтверждена.")
