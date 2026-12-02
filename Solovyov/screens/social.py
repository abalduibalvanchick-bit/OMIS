from datetime import datetime, timedelta
import tkinter as tk
from tkinter import messagebox, ttk

from extension_models import Challenge
from services.challenges import sync_challenge_progress
from services.friends import find_user_by_email
from settings import METRICS

from .canvas import BG
from .forms import _buttons, _fill, _form, _header, _list, _select


class SocialScreen(tk.Frame):
    def __init__(self, parent, socialService, challengeManager, achievementSystem, navigation, dataManager, userId):
        super().__init__(parent, bg=BG)
        self.socialService = socialService
        self.challengeManager = challengeManager
        self.achievementSystem = achievementSystem
        self._dataManager = dataManager
        self._userId = userId
        self._friendsData = []
        self._challengesData = []
        self._achievementsData = []
        panel = _header(self, "Друзья и челленджи", navigation)
        self._friendsList = _list(panel, "Друзья и заявки", 4)
        _buttons(panel, ("Добавить", lambda: _friend_form(self)), ("Принять", lambda: _friend_action(self, "accept")),
                 ("Отклонить", lambda: _friend_action(self, "reject")), ("Удалить", lambda: _friend_action(self, "remove")))
        self._challengeList = _list(panel, "Челленджи", 5)
        _buttons(panel, ("Создать", lambda: _challenge_form(self)),
                 ("Участвовать", lambda: _select(self._challengeList, self._challengesData,
                                                  lambda c: self.onJoinChallengeClick(c.id))),
                 ("Рейтинг", lambda: _select(self._challengeList, self._challengesData,
                                             lambda c: _leaderboard(self, c))))
        self._achievementsList = _list(panel, "Полученные достижения", 4)
        _buttons(panel, ("Доступные достижения", lambda: _available(self)), ("Скопировать", lambda: _share(self)))
        self.loadSocialData(userId)

    def displayFriends(self, friends: list) -> None:
        self._friendsData = friends
        _fill(self._friendsList, friends, lambda row: _friend_caption(self, row))

    def onAddFriendClick(self, friendId: int) -> None:
        if self.socialService.addFriend(self._userId, friendId):
            self.displayFriends(self.socialService.getFriends(self._userId))
        else:
            raise ValueError("Пользователь недоступен или заявка уже существует.")

    def displayChallenges(self, challenges: list) -> None:
        self._challengesData = challenges
        _fill(self._challengeList, challenges, lambda c: f"{c.name} · {METRICS[c.targetMetric][0]} {c.targetValue:g}")

    def onJoinChallengeClick(self, challengeId: int) -> None:
        participation = self.challengeManager.joinChallenge(self._userId, challengeId)
        if participation is not None:
            _sync_challenges(self)
            challenge = next(c for c in self._challengesData if c.id == challengeId)
            _leaderboard(self, challenge)

    def displayAchievements(self, achievements: list) -> None:
        self._achievementsData = achievements
        _fill(self._achievementsList, achievements, lambda item: f"{item.icon}  {item.name}")

    def loadSocialData(self, userId: int) -> None:
        self.displayFriends(self.socialService.getFriends(userId))
        self.displayChallenges(self.challengeManager.getActiveChallenges(userId))
        self.achievementSystem.checkAchievements(userId, self._dataManager.getLatestMetrics(userId, 1000))
        self.displayAchievements(self.achievementSystem.getUserAchievements(userId))
        _sync_challenges(self)


def _friend_caption(screen, row):
    peer = row.friendId if row.userId == screen._userId else row.userId
    user = screen._dataManager.getUserProfile(peer)
    label = "Друг" if row.friendshipStatus == "accepted" else ("Отправлена заявка" if row.userId == screen._userId else "Получена заявка")
    return f"{user.name} · {label}"


def _friend_form(screen):
    def submit(values):
        email = values["Почта пользователя"].strip()
        friendId = find_user_by_email(screen.socialService, email)
        if friendId is None:
            raise ValueError("Локальный пользователь с такой почтой не найден.")
        screen.onAddFriendClick(friendId)

    _form(screen, "Добавить друга", (("Почта пользователя", ""),), submit)


def _friend_action(screen, action):
    def apply(row):
        if action == "accept":
            screen.socialService.acceptFriendRequest(row.id)
        elif action == "reject":
            screen.socialService.rejectFriendRequest(row.id)
        else:
            peer = row.friendId if row.userId == screen._userId else row.userId
            screen.socialService.removeFriend(screen._userId, peer)
        screen.displayFriends(screen.socialService.getFriends(screen._userId))

    _select(screen._friendsList, screen._friendsData, apply)


def _challenge_form(screen):
    labels = {data[0]: key for key, data in METRICS.items() if key in ("steps", "calories")}

    def submit(values):
        now = datetime.now()
        days = int(values["Дней"])
        if not 1 <= days <= 365:
            raise ValueError("Укажите длительность от 1 до 365 дней.")
        screen.challengeManager.createChallenge(Challenge(
            0, values["Название"], values["Описание"], "individual",
            now, now + timedelta(days=days), labels[values["Показатель"]], float(values["Цель"]),
        ))
        screen.displayChallenges(screen.challengeManager.getActiveChallenges(screen._userId))

    _form(screen, "Новый челлендж", (("Название", ""), ("Описание", ""), ("Показатель", tuple(labels)),
                                   ("Цель", "10000"), ("Дней", "7")), submit)


def _leaderboard(screen, challenge):
    _sync_challenges(screen)
    rows = screen.challengeManager.getLeaderboard(challenge.id)
    text = "\n".join(f"{row.rank}. {screen._dataManager.getUserProfile(row.userId).name} — {row.currentProgress:g}"
                     for row in rows)
    messagebox.showinfo("Рейтинг", text or "Участников пока нет.", parent=screen)


def _available(screen):
    items = screen.achievementSystem.getAvailableAchievements(screen._userId)
    messagebox.showinfo("Доступные достижения", "\n".join(f"{a.name} · {a.description}" for a in items)
                        or "Все доступные достижения получены.", parent=screen)


def _share(screen):
    def copy(item):
        screen.clipboard_clear()
        screen.clipboard_append(f"Моё достижение в HealthMonitor — {item.name}")
        messagebox.showinfo("Достижения", "Текст достижения скопирован.", parent=screen)
    _select(screen._achievementsList, screen._achievementsData, copy)


def _sync_challenges(screen):
    sync_challenge_progress(
        screen._challengesData, screen._userId, screen._dataManager, screen.challengeManager,
    )
