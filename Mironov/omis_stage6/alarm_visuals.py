"""Индикаторы учебного пульта. Фаза задаётся только видимым аварийным экраном."""
from math import cos, tau

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget


COLORS = {"норма": "#158164", "предупреждение": "#ab6c11", "авария": "#ca3548"}


class SensorMarker(QWidget):
    def __init__(self, sensor, zone):
        super().__init__()
        self.sensor = sensor
        self.zone = zone
        self.phase = 0.0
        self.caption = QLabel(sensor)
        row = QHBoxLayout(self)
        row.setContentsMargins(35, 0, 3, 0)
        row.addWidget(self.caption)
        self.setMinimumHeight(34)
        self.set_state("норма")

    def set_state(self, state):
        self.state = state
        self.caption.setStyleSheet(f"font-weight: bold; color: {COLORS[state]}")
        description = f"{self.zone} · {self.sensor} · {state}"
        self.setAccessibleName(description)
        self.setToolTip(description)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(17, self.height() / 2)
        ink = QColor(COLORS[self.state])
        if self.state == "авария":
            for offset in (0, 0.5):
                t = (self.phase + offset) % 1
                radius = 5 + 11*t
                ring = QColor(ink)
                ring.setAlpha(int(160*(1-t)**1.4))
                p.setPen(QPen(ring, 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(center, radius, radius)
        p.setPen(QPen(QColor("white"), 1.5))
        p.setBrush(ink)
        p.drawEllipse(center, 5, 5)


class AlarmBanner(QLabel):
    def __init__(self):
        super().__init__()
        self.alarm = False
        self.phase = 0.0
        self.setWordWrap(True)
        self.setContentsMargins(48, 8, 12, 8)
        self.setMinimumHeight(42)
        self.set_mode(False)

    def set_mode(self, alarm):
        self.alarm = alarm
        self.setStyleSheet("background:transparent; font-weight:bold; color:" +
                           ("white" if alarm else "#704300"))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        grad = QLinearGradient(area.topLeft(), area.topRight())
        light = (1 - cos(tau*self.phase))/2
        grad.setColorAt(0, QColor(153+round(22*light), 39, 58) if self.alarm else QColor("#ffe5a7"))
        grad.setColorAt(1, QColor("#862334") if self.alarm else QColor("#fff3d4"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(area, 9, 9)
        x, y = 24, area.center().y()
        if self.alarm:
            halo = QColor(255, 215, 217, int(62*(1-self.phase)))
            p.setBrush(halo)
            p.drawEllipse(QPointF(x,y), 11+7*self.phase, 11+7*self.phase)
        p.setPen(QPen(QColor("#ffffff" if self.alarm else "#875100"), 1.7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolygon(QPolygonF([QPointF(x,y-9), QPointF(x-10,y+8), QPointF(x+10,y+8)]))
        p.drawLine(QPointF(x,y-3), QPointF(x,y+2))
        p.drawPoint(QPointF(x,y+5))
        p.end()
        super().paintEvent(event)
