from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from html import escape
from statistics import mean, correlation, StatisticsError

from PySide6.QtCore import QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QPageSize, QPdfWriter, QTextDocument

from incident import User

KINDS = ("Аварии", "Предупреждения", "Действия операторов", "Вызовы аварийных служб")
ZONES = ("Все цеха", "Цех №1", "Цех №2", "Котельная", "Склад")


@dataclass(frozen=True)
class Event:
    time: datetime
    zone: str
    kind: str
    detail: str
    reaction: int | None = None


def training_archive():
    """Воспроизводимый набор учебных измерений для октябрьского макета."""
    result = []
    for day, count, accidents, calls in [(1,24,1,1), (6,31,2,1), (13,28,0,0), (20,45,3,1)]:
        start = datetime(2026, 10, day, 8)
        for i in range(count):
            when = start + timedelta(minutes=45*i)
            zone = ZONES[1+i%4]
            if i < accidents:
                result.append(Event(when, zone, KINDS[0], "Превышен аварийный порог", 160))
            elif i < accidents + calls:
                result.append(Event(when, zone, KINDS[3], "Зарегистрирован вызов аварийной службы"))
            else:
                result.append(Event(when, zone, KINDS[1], "Показание выше порога предупреждения"))
        if accidents:
            result.append(Event(start + timedelta(seconds=160), ZONES[1], KINDS[2], "Диспетчер подтвердил тревогу"))
    return result


@dataclass(frozen=True)
class Report:
    start: date
    end: date
    zone: str
    kinds: tuple
    events: tuple

    def to_record(self):
        return {
            "start": self.start.isoformat(), "end": self.end.isoformat(),
            "zone": self.zone, "kinds": self.kinds,
            "events": [asdict(event) | {"time": event.time.isoformat()} for event in self.events],
        }

    @classmethod
    def from_record(cls, data):
        events = tuple(Event(**(entry | {"time": datetime.fromisoformat(entry["time"])}))
                       for entry in data["events"])
        return cls(date.fromisoformat(data["start"]), date.fromisoformat(data["end"]),
                   data["zone"], tuple(data["kinds"]), events)

    @property
    def title(self):
        return f"{self.start:%d.%m.%Y} — {self.end:%d.%m.%Y} · {self.zone}"

    def metrics(self):
        counts = Counter(e.kind for e in self.events)
        times = [e.reaction for e in self.events if e.reaction is not None]
        seconds = round(mean(times)) if times else None
        reaction = "—" if seconds is None else f"{seconds//60} мин {seconds%60} с"
        return (("Всего событий", len(self.events)), ("Аварий", counts[KINDS[0]]),
                ("Среднее время реакции", reaction), ("Вызовов бригад", counts[KINDS[3]]))

    def weeks(self):
        counts = {}
        for e in reversed(self.events):
            year, week, _ = e.time.isocalendar()
            values = counts.setdefault((year, week), [0, 0])
            values[0] += 1
            values[1] += int(e.kind == KINDS[0])
        return sorted(counts.items())


class Analyst(User):
    def __init__(self, archive):
        super().__init__("a.belova", "Анна Белова", "Аналитик")
        self.incidents = archive.incidents
        self.storage = archive
        self.generator = ReportGenerator(archive)
        self.department = "Аналитика"
        self.preferredExportFormat = "PDF"
        self.archive = training_archive()

    def analyzeSensorCorrelation(self, sensorId1, sensorId2):
        pairs = {}
        for reading in self.storage.metrics:
            if reading.sensorId in (sensorId1, sensorId2) and reading.validate():
                pairs.setdefault(reading.timestamp, {})[reading.sensorId] = reading.value
        both = [pair for pair in pairs.values() if sensorId1 in pair and sensorId2 in pair]
        if len(both) < 2:
            raise ValueError("Недостаточно пар одновременных измерений.")
        try:
            r = correlation([p[sensorId1] for p in both], [p[sensorId2] for p in both])
        except StatisticsError as exc:
            raise ValueError("Корреляция не определена для постоянного ряда.") from exc
        return ((1.0, r), (r, 1.0))

    def requestTimelineReport(self, incidentId):
        return self.generator.buildTimelineReport(incidentId)

    def load_reports(self):
        return [Report.from_record(record) for record in self.storage.store.get("reports", self.userId, [])]

    def save_report(self, report):
        history = [report, *self.load_reports()][:10]
        self.storage.store.put("reports", self.userId, [item.to_record() for item in history])
        return history

    def queryIncidentStats(self, dateFrom, dateTo, zone=ZONES[0], kinds=KINDS):
        if dateFrom > dateTo:
            raise ValueError("Начало периода должно быть раньше окончания или совпадать с ним.")
        if not kinds:
            raise ValueError("Отметьте хотя бы один тип событий.")
        events = list(self.archive)
        for inc in self.incidents.values():
            location = inc.locationZone.split(",")[0]
            elapsed = None
            if inc.confirmedAt:
                elapsed = max(0, round((inc.confirmedAt-inc.timestamp).total_seconds()))
            events.append(Event(inc.timestamp, location, KINDS[0], f"{inc.sensorId}: {inc.value:g} {inc.unit} · порог {inc.threshold:g} {inc.unit}", elapsed))
            for stamp, kind, message in inc.events:
                events.append(Event(stamp, location, kind, message))
        selected = [e for e in events if dateFrom <= e.time.date() <= dateTo
                    and e.kind in kinds and (zone == ZONES[0] or e.zone == zone)]
        return Report(dateFrom, dateTo, zone, tuple(kinds),
                      tuple(sorted(selected, key=lambda e: e.time, reverse=True)))


class ReportGenerator:
    def __init__(self, archive):
        self.archive = archive

    def buildTimelineReport(self, id):
        inc = self.archive.incidents[id]
        zone = inc.locationZone.split(",")[0]
        events = [Event(inc.timestamp, zone, KINDS[0], f"Авария {id}",
                        round((inc.confirmedAt-inc.timestamp).total_seconds()) if inc.confirmedAt else None)]
        events.extend(Event(stamp, zone, kind, message) for stamp, kind, message in inc.events)
        events.sort(key=lambda e: e.time, reverse=True)
        return self.exportToPDF(Report(events[-1].time.date(), events[0].time.date(), zone, KINDS, tuple(events)))

    def exportToPDF(self, data: Report):
        metrics = "".join(f"<p>{name}: <b>{value}</b></p>" for name, value in data.metrics())
        rows = "".join(f"<tr><td>{e.time:%d.%m.%Y %H:%M:%S}</td><td>{escape(e.zone)}</td>"
                       f"<td>{escape(e.kind)}</td><td>{escape(e.detail)}</td></tr>" for e in data.events)
        if not rows:
            rows = '<tr><td colspan="4">За выбранный период событий нет.</td></tr>'
        weeks = "; ".join(f"{year}, нед. {week}: {total} (аварий {alarms})"
                          for (year, week), (total, alarms) in data.weeks())
        doc = QTextDocument()
        doc.setHtml(f"<h1>Отчёт по событиям</h1><p>{escape(data.title)}</p>"
                    f"<p>{escape(', '.join(data.kinds))}</p>{metrics}<p>{weeks}</p>"
                    "<h2>Хронология событий</h2><table border='1' cellspacing='0' cellpadding='3'>"
                    "<thead><tr><th>Время</th><th>Объект</th><th>Тип</th><th>Событие</th></tr></thead>"
                    f"{rows}</table>")
        array = QByteArray()
        buffer = QBuffer(array)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        writer = QPdfWriter(buffer)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        writer.setTitle("Отчёт по событиям")
        doc.print_(writer)
        del writer
        buffer.close()
        return bytes(array)
