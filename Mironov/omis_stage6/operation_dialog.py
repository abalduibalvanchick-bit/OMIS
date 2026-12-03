"""Последовательность проверяемых этапов с доступным текстовым статусом."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout


@dataclass(frozen=True)
class Step:
    name: str
    run: Callable
    background: bool = False


class OperationDialog(QDialog):
    def __init__(self, parent, title, steps, result_text):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(475)
        self.steps = steps
        self.result_text = result_text
        self.index = 0
        self.finished_ok = False
        self.running = False
        self.future = None
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.run_step)
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 18)
        box.setSpacing(12)
        top = QHBoxLayout()
        heading = QLabel(title)
        heading.setObjectName("heading")
        top.addWidget(heading, 1)
        self.percent = QLabel("0 %")
        self.percent.setObjectName("percentage")
        top.addWidget(self.percent)
        box.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(title)
        box.addWidget(self.bar)
        card = QFrame()
        card.setObjectName("card")
        rows = QVBoxLayout(card)
        rows.setContentsMargins(14, 12, 14, 12)
        rows.setSpacing(9)
        self.badges = []
        for step in steps:
            row = QHBoxLayout()
            row.addWidget(QLabel(step.name), 1)
            badge = QLabel()
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setMinimumWidth(115)
            row.addWidget(badge)
            self.badges.append(badge)
            self.mark(len(self.badges)-1, "Ожидает", "#64748b", "#eff3f8")
            rows.addLayout(row)
        box.addWidget(card)
        self.status = QLabel("Процент показывает долю завершённых этапов.")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setMaximumWidth(550)
        box.addWidget(self.status)
        self.close_button = QPushButton("Закрыть")
        self.close_button.setEnabled(False)
        self.close_button.clicked.connect(self.accept)
        box.addWidget(self.close_button, alignment=Qt.AlignmentFlag.AlignRight)

    def mark(self, index, text, ink, fill):
        label = self.badges[index]
        label.setText(text)
        label.setStyleSheet(f"background:{fill}; color:{ink}; border-radius:8px; padding:4px 8px;")

    def start(self):
        self.running = True
        self.begin_stage()
        self.exec()
        return self.finished_ok

    def begin_stage(self):
        self.mark(self.index, "В процессе", "#205da4", "#e7f1ff")
        # Дать прочитать название даже для небольшого учебного файла.
        self.timer.start(550)

    def run_step(self):
        step = self.steps[self.index]
        try:
            if step.background:
                if self.future is None:
                    self.future = self.pool.submit(step.run)
                if not self.future.done():
                    self.timer.start(45)
                    return
                self.future.result()
                self.future = None
            else:
                step.run()
        except Exception as exc:
            self.mark(self.index, "Ошибка", "#a52b40", "#ffe4e8")
            for idx in range(self.index+1, len(self.steps)):
                self.mark(idx, "Пропущен", "#64748b", "#eff3f8")
            self.status.setText(str(exc) or type(exc).__name__)
            self.finish(False)
            return
        self.mark(self.index, "✓ Готово", "#146346", "#e0f4eb")
        self.index += 1
        percent = self.index*100//len(self.steps)
        self.bar.setValue(percent)
        self.percent.setText(f"{percent} %")
        if self.index == len(self.steps):
            self.status.setText(self.result_text())
            self.finish(True)
        else:
            self.begin_stage()

    def finish(self, success):
        self.finished_ok = success
        self.running = False
        self.pool.shutdown(wait=False)
        self.close_button.setEnabled(True)
        self.close_button.setFocus()

    def reject(self):
        if not self.running:
            super().reject()

    def closeEvent(self, event):
        if self.running:
            event.ignore()
        else:
            super().closeEvent(event)
