from collections import deque
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget


ASSETS = Path(__file__).with_name("assets")


def interface_icon(name):
    return QIcon(str(ASSETS / f"{name}.svg"))


def confirm_action(parent, title, description, action):
    box = QMessageBox(QMessageBox.Icon.Question, title, description, parent=parent)
    accept = box.addButton(action, QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel)
    box.setEscapeButton(cancel)
    box.exec()
    return box.clickedButton() is accept


class Toasts(QWidget):
    """Три видимых сообщения и ограниченная очередь следующих сообщений."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedWidth(318)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(8)
        self.pending = deque()
        self.visible = []
        self.overflow = 0
        self.hide()
        parent.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.place()
        return False

    def place(self):
        self.adjustSize()
        area = self.parentWidget()
        self.move(max(0, area.width() - self.width() - 18),
                  max(0, area.height() - self.height() - 14))

    def show_notice(self, text):
        if len(self.visible) < 3:
            self.add_notice(text)
        elif len(self.pending) < 12:
            if self.pending and self.pending[-1][0] == text:
                message, count = self.pending.pop()
                self.pending.append((message, count + 1))
            else:
                self.pending.append((text, 1))
        else:
            self.overflow += 1

    def add_notice(self, text):
        card = QFrame(self)
        card.setObjectName("toast")
        row = QHBoxLayout(card)
        row.setContentsMargins(13, 10, 13, 10)
        dot = QLabel("●")
        dot.setObjectName("toastDot")
        row.addWidget(dot, alignment=Qt.AlignmentFlag.AlignTop)
        label = QLabel(text)
        label.setObjectName("toastText")
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        row.addWidget(label, 1)
        self.box.addWidget(card)
        self.visible.append(card)
        effect = QGraphicsOpacityEffect(card)
        effect.setOpacity(1)
        card.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity", card)
        fade.setDuration(760)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.Type.InOutCubic)
        fade.finished.connect(lambda: self.dismiss(card))
        delay = QTimer(card)
        delay.setSingleShot(True)
        delay.timeout.connect(fade.start)
        delay.start(2240)
        card.show()
        self.show()
        self.raise_()
        self.place()

    def dismiss(self, card):
        self.visible.remove(card)
        self.box.removeWidget(card)
        card.hide()
        card.deleteLater()
        if self.pending:
            text, count = self.pending.popleft()
            if count > 1:
                text = f"{text} (×{count})"
            self.add_notice(text)
        elif self.overflow:
            count, self.overflow = self.overflow, 0
            self.add_notice(f"Дополнительных уведомлений: {count}")
        if self.visible:
            self.place()
        else:
            self.hide()

    def clear(self):
        self.pending.clear()
        self.overflow = 0
        while self.visible:
            card = self.visible.pop()
            for timer in card.findChildren(QTimer):
                timer.stop()
            for animation in card.findChildren(QPropertyAnimation):
                animation.stop()
            self.box.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.hide()
