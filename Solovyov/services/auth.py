from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest
import re
from secrets import token_hex, token_urlsafe
import sqlite3

from models import User

from .data import DataManager


class AuthManager:
    def __init__(self, dataManager: DataManager):
        self._dataManager = dataManager
        self.currentUser = None
        self.authToken = ""

    def register(self, user: User, password: str) -> bool:
        email = user.email.strip().lower()
        if not user.name.strip() or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(password) < 8:
            return False
        salt = token_hex(16)
        try:
            with self._dataManager._db:
                self._dataManager._db.execute(
                    "INSERT INTO users(name, age, weight, height, gender, goal, email, passwordHash) VALUES(?,?,?,?,?,?,?,?)",
                    (user.name.strip(), user.age, user.weight, user.height, user.gender, user.goal,
                     email, salt + "$" + _password_digest(password, salt))
                )
        except sqlite3.IntegrityError:
            return False
        return True

    def login(self, email: str, password: str) -> str:
        self.logout()
        row = self._dataManager._db.execute("SELECT * FROM users WHERE email=?", (email.strip(),)).fetchone()
        if row:
            user = User(**dict(row))
            salt, expected = user.passwordHash.split("$", 1)
            if compare_digest(_password_digest(password, salt), expected):
                self.currentUser = user
                self.authToken = token_urlsafe(24)
        return self.authToken

    def logout(self) -> None:
        self.currentUser = None
        self.authToken = ""

    def getCurrentUser(self) -> User | None:
        return self.currentUser

    def validateToken(self, token: str) -> bool:
        return bool(self.authToken) and compare_digest(self.authToken, token)

    def updateProfile(self, user: User) -> bool:
        if not self.currentUser or self.currentUser.id != user.id:
            return False
        if self._dataManager.updateProfile(user):
            self.currentUser = self._dataManager.getUserProfile(user.id)
            return True
        return False


def _password_digest(password: str, salt: str):
    return pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310_000).hex()


def issue_recovery_code(authManager):
    user = authManager.getCurrentUser()
    if user is None:
        raise ValueError("Войдите в аккаунт.")
    code = token_urlsafe(18)
    db = authManager._dataManager._db
    with db:
        db.execute("INSERT OR REPLACE INTO recovery_codes VALUES (?,?)",
                   (user.id, sha256(code.encode()).hexdigest()))
    return code


def reset_password(authManager, email, code, password):
    if len(password) < 8:
        raise ValueError("Используйте пароль длиной от 8 символов.")
    db = authManager._dataManager._db
    row = db.execute("""SELECT r.userId,r.digest FROM recovery_codes r JOIN users u ON u.id=r.userId
                        WHERE u.email=?""", (email.strip(),)).fetchone()
    digest = sha256(code.strip().encode()).hexdigest()
    if row is None or not compare_digest(row["digest"], digest):
        raise ValueError("Проверьте почту и код восстановления.")
    salt = token_hex(16)
    with db:
        used = db.execute("DELETE FROM recovery_codes WHERE userId=? AND digest=?", (row["userId"], digest))
        if not used.rowcount:
            raise ValueError("Код уже использован.")
        db.execute("UPDATE users SET passwordHash=? WHERE id=?",
                   (salt + "$" + _password_digest(password, salt), row["userId"]))
