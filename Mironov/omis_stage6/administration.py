from dataclasses import asdict, dataclass, replace
from datetime import datetime
from hashlib import scrypt
from hmac import compare_digest
from ipaddress import IPv4Address
from secrets import token_bytes

from incident import User


ROLES = ("Диспетчер", "Инженер ПБ", "Сисадмин", "Аналитик")
PROTOCOLS = ("MQTT", "Modbus TCP", "OPC UA")


@dataclass(frozen=True)
class Account:
    name: str
    login: str
    role: str
    active: bool
    salt: bytes
    digest: bytes


def password_hash(password, salt):
    return scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


@dataclass
class Gateway:
    name: str
    protocol: str
    address: str
    port: int
    interval: int
    online: bool


class SystemAdministrator(User):
    def __init__(self, archive):
        super().__init__("i.volkov", "Игорь Волков", "Сисадмин")
        self.archive = archive
        self.store = archive.store
        self.adminLevel = 1
        self.pkgKeyFingerprint = ""
        self.accounts = {
            key: Account(**(data | {"salt": bytes.fromhex(data["salt"]), "digest": bytes.fromhex(data["digest"])}))
            for key, data in self.store.items("accounts")
        }
        if not self.accounts:
            with self.store.transaction():
                for name, login, role, active in [
                    ("Олег Смирнов", "o.smirnov", "Диспетчер", True),
                    ("Елена Кузнецова", "e.kuznetsova", "Инженер ПБ", True),
                    ("Анна Белова", "a.belova", "Аналитик", True),
                    ("Игорь Волков", "i.volkov", "Сисадмин", True),
                    ("Пётр Орлов", "p.orlov", "Диспетчер", False),
                ]:
                    self.manageUserAccount(None, name, login, role, active, "demo")
        self.gateways = [
            Gateway("GW-01", "MQTT", "10.0.1.21", 1883, 2, True),
            Gateway("GW-02", "Modbus TCP", "10.0.1.22", 502, 2, False),
            Gateway("GW-03", "OPC UA", "10.0.1.23", 4840, 2, True),
        ]
        self.gateways = [Gateway(**self.store.get("gateways", gateway.name, asdict(gateway)))
                         for gateway in self.gateways]
        self.last_backup = self.store.get("settings", "last_backup")

    def authenticate(self, login, password):
        account = self.accounts.get(login.casefold())
        if account and compare_digest(account.digest, password_hash(password, account.salt)):
            if not account.active:
                raise ValueError("Учётная запись заблокирована.")
            return account
        raise ValueError("Проверьте логин и пароль.")

    def manageUserAccount(self, previous, name, login, role, active, password):
        name, login = name.strip(), login.strip().casefold()
        if not name or not login or any(c.isspace() for c in login):
            raise ValueError("Введите ФИО и логин без пробелов в логине.")
        if login != previous and login in self.accounts:
            raise ValueError("Такой логин уже занят.")
        if previous == self.userId and self.signed_in and (not active or role != "Сисадмин" or login != previous):
            raise ValueError("Сохраните логин, роль и активность текущего администратора.")
        if previous is None and not password:
            raise ValueError("Задайте пароль новой записи.")
        if password:
            salt = token_bytes(16)
            digest = password_hash(password, salt)
        else:
            old = self.accounts[previous]
            salt, digest = old.salt, old.digest
        account = Account(name, login, role, active, salt, digest)
        with self.store.transaction():
            if previous and previous != login:
                self.store.delete("accounts", previous)
                reports = self.store.get("reports", previous)
                if reports is not None:
                    self.store.put("reports", login, reports)
                    self.store.delete("reports", previous)
            self.store.put("accounts", login, asdict(account) | {"salt": salt.hex(), "digest": digest.hex()})
            self.archive.logOperatorAction(self.userId, f"Учётная запись: {login}")
        if previous and previous != login:
            del self.accounts[previous]
        self.accounts[login] = account
        return True

    def configureSensorConnection(self, gateway, address, protocol, port, interval):
        try:
            address = str(IPv4Address(address.strip()))
        except ValueError:
            raise ValueError("Введите корректный IPv4-адрес, например 10.0.1.22.") from None
        if any(g is not gateway and g.address == address for g in self.gateways):
            raise ValueError("Этот адрес уже назначен другому шлюзу.")
        updated = replace(gateway, address=address, protocol=protocol, port=port, interval=interval)
        with self.store.transaction():
            self.store.put("gateways", gateway.name, asdict(updated))
            self.archive.logOperatorAction(self.userId, f"Настройки {gateway.name}")
        gateway.address, gateway.protocol = address, protocol
        gateway.port, gateway.interval = port, interval
        return True

    def runNetworkDiagnostics(self):
        rows = [("Сервер приложений", "10.0.0.10", 3), ("Сервер базы данных", "10.0.0.11", 4)]
        for gateway in self.gateways[:2]:
            rows.append((gateway.name, gateway.address, 12 if gateway.online else None))
        rows.append(("Резервный сервер", "10.0.0.12", 5))
        return rows

    def initiateDataBackup(self):
        path = self.store.backup()
        self.record_backup()
        return path

    def record_backup(self):
        timestamp = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        with self.store.transaction():
            self.store.put("settings", "last_backup", timestamp)
            self.archive.logOperatorAction(self.userId, "Резервная копия PostgreSQL")
        self.last_backup = timestamp
