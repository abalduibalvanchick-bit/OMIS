from pathlib import Path
from PySide6.QtCore import QDate, QRectF, QIODevice, QSaveFile, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QLinearGradient
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateEdit, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget,
)
from operation_dialog import OperationDialog, Step
from reports import KINDS, ZONES


TINTS = {KINDS[0]: "#fee2e2", KINDS[1]: "#fffaea", KINDS[2]: "#e8f0ff", KINDS[3]: "#e3f4e8"}


class WeeklyChart(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []

    def set_report(self, report):
        self.values = report.weeks()
        self.setMinimumSize(max(225, 42 + len(self.values)*56), 155)
        self.setAccessibleName("Недельная статистика")
        breakdown = [f"{year}, неделя {week}: {total} событий, аварий {alarms}"
                     for (year, week), (total, alarms) in self.values]
        self.setAccessibleDescription(". ".join(breakdown))
        self.setToolTip("\n".join(breakdown))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#ffffff"))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = Qt.AlignmentFlag.AlignCenter
        if not self.values:
            p.setPen(QColor("#5a6e85"))
            p.drawText(self.rect(), center, "В выбранном периоде нет событий")
            return
        high = max(total for _, (total, _) in self.values)
        # Целочисленные деления шкалы остаются различимы и для одиночного события.
        step = max(1, (high+3)//4)
        top = ((high+step-1)//step)*step
        left, right, base = 30, self.width()-9, self.height()-42
        unit = (base-24)/top
        font = p.font()
        font.setPixelSize(11)
        p.setFont(font)
        for value in range(0, top+1, step):
            y = round(base-value*unit)
            p.setPen(QColor("#dce5ef"))
            p.drawLine(left, y, right, y)
            p.setPen(QColor("#5e7086"))
            p.drawText(QRectF(0, y-9, left-6, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(value))
        slot = (right-left)/len(self.values)
        width = min(52, slot*.58)
        for i, ((year, week), (total, alarms)) in enumerate(self.values):
            x = left + slot*(i+.5)
            bar = QRectF(x-width/2, base-total*unit, width, total*unit)
            path = QPainterPath()
            path.addRoundedRect(bar, 3, 3)
            grad = QLinearGradient(0, bar.top(), 0, base)
            grad.setColorAt(0, QColor("#64a5ec"))
            grad.setColorAt(1, QColor("#4188db"))
            p.fillPath(path, grad)
            p.save()
            p.setClipPath(path)
            p.fillRect(QRectF(bar.left(), base-alarms*unit, width, alarms*unit), QColor("#c74255"))
            p.restore()
            p.setPen(QColor("#213b58"))
            p.drawText(QRectF(x-slot/2, bar.top()-20, slot, 19), center, str(total))
            p.drawText(QRectF(x-slot/2, base+3, slot, 18), center, f"Нед. {week}")
            p.setPen(QColor("#657589"))
            p.drawText(QRectF(x-slot/2, base+19, slot, 17), center, str(year))


def card(title):
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    label = QLabel(title)
    label.setObjectName("heading")
    box.addWidget(label)
    return frame, box


class AnalystPage(QWidget):
    notice = Signal(str)

    def __init__(self, analyst):
        super().__init__()
        self.analyst = analyst
        self.generator = analyst.generator
        self.history = []
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        heading = QLabel("Модуль аналитики и отчётов")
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
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)
        filters = QWidget()
        columns = QHBoxLayout(filters)
        frame, box = card("Параметры отчёта")
        columns.addWidget(frame, 3)
        form = QFormLayout()
        box.addLayout(form)
        self.start = QDateEdit(QDate(2026,10,1))
        self.end = QDateEdit(QDate(2026,10,31))
        for field in (self.start, self.end):
            field.setCalendarPopup(True)
            field.setDisplayFormat("dd.MM.yyyy")
            field.setToolTip("Выберите дату в календаре. Обе границы входят в период.")
        form.addRow("Период с", self.start)
        form.addRow("по", self.end)
        self.zone = QComboBox()
        self.zone.addItems(ZONES)
        form.addRow("Подконтрольный объект", self.zone)
        event_heading = QLabel("Типы событий")
        event_heading.setObjectName("heading")
        box.addWidget(event_heading)
        self.checks = {}
        for kind in KINDS:
            check = QCheckBox(kind)
            check.setChecked(kind != KINDS[2])
            self.checks[kind] = check
            box.addWidget(check)
        self.message = QLabel()
        self.message.setWordWrap(True)
        box.addWidget(self.message)
        make = QPushButton("Сформировать")
        make.setObjectName("primary")
        make.clicked.connect(self.generate)
        box.addWidget(make)
        box.addStretch()
        frame, box = card("Недавние отчёты")
        columns.addWidget(frame, 2)
        self.recent = QListWidget()
        self.recent.setToolTip("Двойной щелчок открывает отчёт")
        self.recent_hint = QLabel("Двойной щелчок по отчёту открывает его снимок")
        self.recent_hint.setObjectName("hint")
        box.addWidget(self.recent_hint)
        box.addWidget(self.recent)
        self.no_recent = QLabel("Пока нет отчётов. Задайте период и нажмите «Сформировать».")
        self.no_recent.setObjectName("emptyState")
        self.no_recent.setWordWrap(True)
        box.addWidget(self.no_recent)
        box.addStretch(1)
        self.recent.itemActivated.connect(self.open_recent)
        self.pages.addWidget(filters)

        summary = QWidget()
        content = QVBoxLayout(summary)
        row = QHBoxLayout()
        self.period = QLabel()
        self.period.setWordWrap(True)
        row.addWidget(self.period, 1)
        back = QPushButton("Изменить фильтр")
        back.clicked.connect(lambda: self.pages.setCurrentIndex(0))
        export = QPushButton("Экспортировать в PDF")
        export.setObjectName("primary")
        export.clicked.connect(self.export)
        row.addWidget(back)
        row.addWidget(export)
        content.addLayout(row)
        metrics = QHBoxLayout()
        self.metrics = []
        for name in ("Всего событий", "Аварий", "Среднее время реакции", "Вызовов бригад"):
            frame = QFrame()
            frame.setObjectName("card")
            b = QVBoxLayout(frame)
            b.addWidget(QLabel(name))
            number = QLabel()
            number.setObjectName("metric")
            if name in ("Аварий", "Вызовов бригад"):
                number.setStyleSheet("color: " + ("#b52f46" if name == "Аварий" else "#8d560b"))
            b.addWidget(number)
            self.metrics.append(number)
            metrics.addWidget(frame, 1)
        content.addLayout(metrics)
        body = QHBoxLayout()
        frame, box = card("События по неделям")
        legend = QLabel('<span style="color:#4188db">●</span> Остальные события　 <span style="color:#c74255">●</span> Аварии')
        legend.setObjectName("hint")
        box.addWidget(legend)
        self.chart = WeeklyChart()
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.chart)
        box.addWidget(scroll)
        body.addWidget(frame)
        frame, box = card("Хронология событий")
        self.timeline = QListWidget()
        self.timeline.setWordWrap(True)
        self.timeline.setSpacing(2)
        box.addWidget(self.timeline)
        body.addWidget(frame)
        content.addLayout(body, 1)
        self.pages.addWidget(summary)

    def start_session(self):
        self.pages.setCurrentIndex(0)
        self.message.clear()
        self.history = self.analyst.load_reports()
        self.refresh_recent()

    def refresh_recent(self):
        self.recent.clear()
        for report in self.history:
            self.recent.addItem(f"{report.title}\nСобытий: {len(report.events)}   ·   Аварий: {report.metrics()[1][1]}")
        self.recent.setVisible(bool(self.history))
        self.recent_hint.setVisible(bool(self.history))
        self.no_recent.setVisible(not self.history)

    def refresh_report(self):
        old = self.report
        self.report = self.analyst.queryIncidentStats(old.start, old.end, old.zone, old.kinds)
        self.display()
        self.notice.emit("Отчёт обновлён по текущим данным.")

    def generate(self):
        try:
            self.report = self.analyst.queryIncidentStats(
                self.start.date().toPython(), self.end.date().toPython(), self.zone.currentText(),
                tuple(kind for kind, field in self.checks.items() if field.isChecked()))
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        self.message.clear()
        self.history = self.analyst.save_report(self.report)
        self.refresh_recent()
        self.display()

    def open_recent(self, item):
        self.report = self.history[self.recent.row(item)]
        self.start.setDate(QDate(self.report.start))
        self.end.setDate(QDate(self.report.end))
        self.zone.setCurrentText(self.report.zone)
        for kind, check in self.checks.items():
            check.setChecked(kind in self.report.kinds)
        self.display()

    def display(self):
        self.period.setText(self.report.title)
        for field, (_, value) in zip(self.metrics,self.report.metrics()):
            field.setText(str(value))
        self.chart.set_report(self.report)
        self.timeline.clear()
        for e in self.report.events:
            item = QListWidgetItem(f"{e.time:%d.%m %H:%M} · {e.zone}\n{e.kind} · {e.detail}")
            item.setBackground(QColor(TINTS.get(e.kind, "#ffffff")))
            self.timeline.addItem(item)
        if not self.report.events:
            self.timeline.addItem("Событий по этому фильтру нет.")
        self.pages.setCurrentIndex(1)

    def export(self):
        report = self.report
        name = f"Отчёт_{report.start}_{report.end}.pdf"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить отчёт", name, "PDF (*.pdf)")
        if not path:
            return
        data = b""

        def validate_selection():
            if report.start > report.end or not report.kinds:
                raise ValueError("Проверьте даты и типы событий.")

        def render():
            nonlocal data
            data = self.generator.exportToPDF(report)

        def verify():
            if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
                raise ValueError("PDF содержит неполный заголовок или конец файла.")

        def save():
            file = QSaveFile(path)
            if not file.open(QIODevice.OpenModeFlag.WriteOnly):
                raise OSError(file.errorString())
            if file.write(data) != len(data):
                file.cancelWriting()
                raise OSError(file.errorString())
            if not file.commit():
                raise OSError(file.errorString())

        steps = (
            Step("Проверить параметры выборки", validate_selection),
            Step("Сверстать документ PDF", render),
            Step("Проверить формат документа", verify),
            Step("Сохранить готовый файл", save, background=True),
        )
        result = lambda: f"{Path(path).name} · {len(data)/1024:.1f} КБ"
        if OperationDialog(self, "Экспорт отчёта", steps, result).start():
            self.notice.emit("PDF сохранён.")
