"""Каталог упражнений и оборудования учебного стенда."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Device:
    name: str
    icon: str
    initial: str
    target: str
    command: str
    method: str
    reverse: str = ""
    reverse_method: str = ""


GAS = Device("Задвижка подачи газа З-21", "valve", "Открыта", "Закрыта", "Закрыть", "triggerLock", "Открыть", "openValve")
FAN = Device("Вытяжная вентиляция В-22", "fan", "Выключена", "Включена", "Включить", "startFan", "Выключить", "stopFan")
FIRE = Device("Система пожаротушения СП-2", "suppression", "Ожидание", "Запущена", "Запустить", "activateFireSuppression")
POWER = Device("Электропитание линии 1", "power", "Включено", "Отключено", "Отключить", "cutPower")
COOL = Device("Резервная вентиляция В-11", "fan", "Выключена", "Включена", "Включить", "startFan", "Выключить", "stopFan")
LINE = Device("Питание стенда Э-11", "power", "Включено", "Отключено", "Отключить", "cutPower")
PUMP = Device("Насос стенда Н-32", "power", "Включено", "Отключено", "Отключить", "cutPower")
VALVE = Device("Входная задвижка З-32", "valve", "Открыта", "Закрыта", "Закрыть", "triggerLock", "Открыть", "openValve")
STORE = Device("Сирена склада СО-41", "sensor", "Выключена", "Включена", "Включить", "soundSiren")
SECTION = Device("Питание секции Э-41", "power", "Включено", "Отключено", "Отключить", "cutPower")
BOILER = Device("Сирена котельной СО-31", "sensor", "Выключена", "Включена", "Включить", "soundSiren")
DEVICES = (GAS, FAN, FIRE, POWER, COOL, LINE, PUMP, VALVE, STORE, SECTION, BOILER)

TECH = "Техническая бригада"
DUTY = "Дежурная смена"
ELECTRIC = "Электротехническая бригада"
FIREFIGHTERS = "Пожарная охрана (101)"
GAS_TEAM = "Газовая служба предприятия"
MECHANIC = "Механическая служба"
FACILITY = "Аварийная бригада предприятия"


@dataclass(frozen=True)
class Drill:
    key: str
    level: str
    title: str
    sensor: str
    reading: float
    brief: str
    devices: tuple
    services: tuple
    goals: tuple = ()  # Имена целевых устройств и служб, в порядке показа задания.


DRILLS = (
    Drill("warm", "Базовый", "Предупреждение о нагреве", "Т-11", 76,
          "Отличите предупреждение от аварии по показанию Т-11.", (COOL,), (TECH,), (TECH,)),
    Drill("spike", "Базовый", "Краткий скачок давления", "Р-32", 10,
          "Пока идёт выдержка, верните показание в норму. Если пропустить этот шаг, возникнет авария.",
          (PUMP,), (MECHANIC,), (MECHANIC,)),
    Drill("workshop", "Базовый", "Нагрев испытательного стенда", "Т-11", 98,
          "Проверьте резервную вентиляцию и зарегистрируйте заявку техникам.",
          (COOL,), (TECH,), (COOL.name, TECH)),
    Drill("pressure", "Средний", "Рост давления в котельной", "Р-32", 11.4,
          "Остановите учебный насос и зарегистрируйте вызов механической службы.",
          (PUMP, VALVE), (MECHANIC, DUTY), (PUMP.name, MECHANIC)),
    Drill("heat", "Средний", "Перегрев в цехе №2", "Т-14", 96,
          "Сверьте состояние задвижки и вентиляции с автоматическим сценарием. Вызовите бригаду предприятия.",
          (GAS, FAN, FIRE, POWER), (FACILITY, FIREFIGHTERS), (GAS.name, FAN.name, FACILITY)),
    Drill("smoke", "Средний", "Дым в котельной", "Д-31", 28,
          "Включите местное оповещение и зарегистрируйте заявку пожарной охране.",
          (BOILER,), (FIREFIGHTERS, DUTY), (BOILER.name, FIREFIGHTERS)),
    Drill("warehouse", "Сложный", "Задымление складской секции", "Д-41", 34,
          "Отработайте оповещение склада, отключение питания секции и вызов двух служб.",
          (STORE, SECTION), (FIREFIGHTERS, ELECTRIC), (STORE.name, SECTION.name, FIREFIGHTERS, ELECTRIC)),
    Drill("gas", "Сложный", "Сигнал газа в цехе №2", "Г-15", 32,
          "Сверьте состояние подачи газа и вентиляции. Зарегистрируйте отдельные заявки двум службам.",
          (GAS, FAN), (GAS_TEAM, FACILITY), (GAS.name, FAN.name, GAS_TEAM, FACILITY)),
    Drill("cabinet", "Сложный", "Дым у электрощита цеха №1", "Д-12", 39,
          "Отработайте отключение учебного стенда и координацию пожарной и электротехнической бригад.",
          (LINE,), (FIREFIGHTERS, ELECTRIC), (LINE.name, FIREFIGHTERS, ELECTRIC)),
)
BY_ID = {d.key: d for d in DRILLS}
DEFAULT_DRILL = BY_ID["heat"]

# Базовые показания и ориентиры только для упражнений стенда.
# Норма, предупреждение, авария, выдержка в секундах.
PROFILES = {
    "Температура": (47, 70, 90, 5),
    "Дым": (1, 8, 20, 3),
    "Газ": (4, 10, 25, 4),
    "Давление": (5.3, 7, 9, 6),
}


def completed_goals(incident, confirmed_states=None):
    drill = BY_ID[incident.drillId]
    if confirmed_states is None:
        confirmed_states = {d.name: incident.deviceStates.get(
            d.name, d.target if d.name in incident.commands else d.initial) for d in drill.devices}
    completed = {d.name for d in drill.devices if confirmed_states.get(d.name, d.initial) == d.target}
    for _, kind, message in incident.events:
        if kind == "Вызовы аварийных служб":
            completed.add(message.split(" · ", 1)[0])
    return completed
