from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from training import DEVICES
from incident import Incident
from telemetry import SeverityLevel


class IActuator(ABC):
    @abstractmethod
    def triggerLock(self): ...

    @abstractmethod
    def activateFireSuppression(self): ...

    @abstractmethod
    def soundSiren(self): ...


class Actuator(IActuator):
    """Имитатор: изменения состояния существуют только в памяти."""
    def __init__(self, actuatorId):
        self.actuatorId = actuatorId
        self.hardwareAddress = f"demo/{actuatorId}"
        self.state = "ожидание"

    def triggerLock(self):
        self.state = "закрыта"
        return True

    def activateFireSuppression(self):
        self.state = "запущена"
        return True

    def soundSiren(self):
        self.state = "включена"
        return True

    def openValve(self):
        self.state = "открыта"
        return True

    def startFan(self):
        self.state = "включена"
        return True

    def stopFan(self):
        self.state = "выключена"
        return True

    def cutPower(self):
        self.state = "отключено"
        return True


@dataclass(frozen=True)
class ResponseAction:
    actionId: str
    commandCode: str
    actuator: IActuator
    delayMs: int = 0
    targetState: str = ""

    def run(self):
        return getattr(self.actuator, self.commandCode)()


@dataclass(frozen=True)
class ResponseScenario:
    scenarioId: str
    name: str
    targetSeverity: SeverityLevel
    actions: tuple

    def getActionSequence(self):
        return self.actions


class AutoResponseEngine:
    def __init__(self, store):
        self.store = store
        self.isAutonomousMode = True
        self.actions = {}
        self.reverse_actions = {}
        for device in DEVICES:
            actuator = Actuator(device.name)
            self.actions[device.name] = ResponseAction(device.name, device.method, actuator, targetState=device.target.lower())
            if device.reverse_method:
                self.reverse_actions[device.name] = ResponseAction(device.name, device.reverse_method, actuator, targetState=device.initial.lower())
        self.actions["Оповещение"] = ResponseAction(
            "Оповещение", "soundSiren", Actuator("Оповещение"), targetState="включена")

    def sendDirectives(self, act, incident=None):
        if incident is not None and incident.gatewayManaged:
            self.store.enqueue("command", {"incident": incident.incidentId,
                "device": act.actionId, "state": act.targetState}, 7)
            return True
        return act.run()

    def executeScenario(self, scen, incident=None):
        self.isAutonomousMode = True
        return {action.actionId for action in scen.getActionSequence()
                if self.sendDirectives(action, incident)}

    def overrideManual(self, actionId, reverse=False, incident=None):
        self.isAutonomousMode = False
        return self.sendDirectives((self.reverse_actions if reverse else self.actions)[actionId], incident)


class NotificationService:
    def __init__(self):
        self.smsGatewayUrl = "demo:SMS"
        self.smtpHost = "demo:mail"
        self.outbox = []

    def sendPushToPersonnel(self, inc):
        self.outbox.append(("push", inc.incidentId, inc.locationZone))

    def broadcastSMS(self, text):
        self.outbox.append(("sms", text))


class DetectionEngine:
    def __init__(self, engineer, archive, response, notifications):
        self.engineer = engineer
        self.archive = archive
        self.response = response
        self.notifications = notifications
        self.gateway_enabled = archive.store.gateway_enabled()

    def classifyEmergency(self, t):
        rule = self.engineer.rules.get(t.sensorId)
        if not t.validate() or not rule or not rule.isViolated(t.value):
            return None
        sensor = self.engineer.sensors[t.sensorId]
        return Incident(", ".join(sensor.location), severity=rule.severity, timestamp=t.timestamp,
                        sensorId=t.sensorId, value=t.value, threshold=rule.maxThreshold, unit=t.unit,
                        gatewayManaged=self.gateway_enabled)

    def evaluateStream(self, t, drill=None):
        inc = self.classifyEmergency(t)
        if inc is None:
            return None
        rule = self.engineer.rules[t.sensorId]
        scenario = self.engineer.scenarios[rule.scenario]
        if drill is not None:
            inc.drillId = drill.key
            inc.record("Действия операторов", f"Начато упражнение «{drill.title}»")
            allowed = {device.name for device in drill.devices} | {"Оповещение"}
            scenario = replace(scenario, actions=tuple(a for a in scenario.actions if a.actionId in allowed))
        if not inc.gatewayManaged:
            inc.commands.update(self.response.executeScenario(scenario))
        with self.archive.store.transaction():
            if inc.gatewayManaged:
                self.archive.store.enqueue("alarm", {"incident": inc.incidentId, "sensor": t.sensorId}, 9)
                self.response.executeScenario(scenario, inc)
            self.archive.logIncidentRecord(inc)
            self.archive.logOperatorAction("Автореагирование", scenario.name)
        self.notifications.sendPushToPersonnel(inc)
        return inc
