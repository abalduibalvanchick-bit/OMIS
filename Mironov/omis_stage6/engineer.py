from dataclasses import dataclass, replace, field, asdict
from uuid import uuid4
from telemetry import Sensor, SeverityLevel
from training import PROFILES
from incident import User


UNITS = {"Температура": "°C", "Газ": "% НКПР", "Дым": "%", "Давление": "бар"}
SCENARIOS = ("Перекрыть газ, включить вентиляцию, оповестить диспетчера", "Оповестить диспетчера")
PROCEDURES = ("РА-02 «Возгорание в производственном цехе»", "Инструкция дежурного диспетчера")


@dataclass(frozen=True)
class SafetyRule:
    parameterName: str
    minThreshold: float
    maxThreshold: float
    delay: int
    scenario: str
    procedure: str
    confirmation: bool
    journal: bool

    ruleId: str = field(default_factory=lambda: uuid4().hex)
    severity: SeverityLevel = SeverityLevel.CRITICAL_EMERGENCY

    def isViolated(self, val):
        return val > self.maxThreshold


class SafetyEngineer(User):
    def __init__(self, scenarios, store):
        super().__init__("e.kuznetsova", "Елена Кузнецова", "инженер по ПБ")
        self.certificationId = "DEMO-ПБ-01"
        self.store = store
        self.scenarios = scenarios
        self.lines = {
            "Цех №1": ["Линия 1", "Линия 2"], "Цех №2": ["Линия 1"],
            "Котельная": ["Линия 1"], "Склад": ["Линия 1"],
        }
        self.sensors = {}
        for zone, name, kind in [
            ("Цех №1", "Т-11", "Температура"), ("Цех №1", "Д-12", "Дым"),
            ("Цех №2", "Т-14", "Температура"), ("Цех №2", "Г-15", "Газ"),
            ("Котельная", "Д-31", "Дым"), ("Котельная", "Р-32", "Давление"),
            ("Склад", "Д-41", "Дым"),
        ]:
            self.sensors[name] = Sensor(name, kind, (zone, "Линия 1"))
        self.rules = {key: self.default_rule(key) for key in self.sensors}

        saved_lines = store.get("equipment", "lines")
        if saved_lines is None:
            with store.transaction():
                store.put("equipment", "lines", self.lines)
                for key, sensor in self.sensors.items():
                    store.put("sensors", key, asdict(sensor))
                for key, rule in self.rules.items():
                    store.put("rules", key, asdict(rule))
        else:
            self.lines = saved_lines
            self.sensors = {key: Sensor(**(data | {"location": tuple(data["location"])}))
                            for key, data in store.items("sensors")}
            self.rules = {key: SafetyRule(**(data | {"severity": SeverityLevel(data["severity"])}))
                          for key, data in store.items("rules")}

            with store.transaction():
                for key in self.sensors.keys() - self.rules.keys():
                    self.setThresholds(self.default_rule(key))

    def default_rule(self, name):
        sensor = self.sensors[name]
        _, warning, alarm, delay = PROFILES[sensor.sensorType]
        local_gas = name in ("Т-14", "Г-15")
        return SafetyRule(name, warning, alarm, delay, SCENARIOS[0 if local_gas else 1],
                          PROCEDURES[0 if name == "Т-14" else 1], True, True)

    def setThresholds(self, rule):
        if rule.minThreshold >= rule.maxThreshold:
            raise ValueError("Порог аварии должен быть выше порога предупреждения.")
        old = self.rules.get(rule.parameterName)
        if old is not None:
            rule = replace(rule, ruleId=old.ruleId)
        self.store.put("rules", rule.parameterName, asdict(rule))
        self.rules[rule.parameterName] = rule

    def linkScenario(self, sensor_id, scenario):
        self.setThresholds(replace(self.rules[sensor_id], scenario=scenario))

    def add_line(self, zone, name):
        if name.casefold() in {item.casefold() for item in self.lines[zone]}:
            raise ValueError("Линия с таким именем уже есть в выбранной зоне.")
        lines = {**self.lines, zone: [*self.lines[zone], name]}
        self.store.put("equipment", "lines", lines)
        self.lines = lines

    def add_sensor(self, sensor):
        if sensor.sensorId.casefold() in {key.casefold() for key in self.sensors}:
            raise ValueError("Датчик с таким идентификатором уже есть.")
        self.sensors[sensor.sensorId] = sensor
        try:
            with self.store.transaction():
                self.store.put("sensors", sensor.sensorId, asdict(sensor))
                self.setThresholds(self.default_rule(sensor.sensorId))
        except Exception:
            self.sensors.pop(sensor.sensorId)
            self.rules.pop(sensor.sensorId, None)
            raise
