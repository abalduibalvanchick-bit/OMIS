from .auth import AuthManager


class NavigationManager:
    _public = {"login", "register", "error", "recovery"}
    _authorized = {"dashboard", "stats", "profile", "notifications", "devices", "training", "medication", "social"}

    def __init__(self, authManager: AuthManager, showScreen):
        self._authManager = authManager
        self._showScreen = showScreen
        self.currentScreen = ""
        self.screenHistory = []

    def canNavigateTo(self, screenName: str) -> bool:
        if self._authManager.getCurrentUser():
            return screenName in self._authorized
        return screenName in self._public

    def navigateTo(self, screenName: str) -> None:
        if not self.canNavigateTo(screenName):
            raise ValueError("Экран недоступен в текущем сеансе.")
        if self.currentScreen and self.currentScreen != screenName:
            self.screenHistory.append(self.currentScreen)
        self.currentScreen = screenName
        self._showScreen(screenName)

    def goBack(self) -> None:
        while self.screenHistory:
            screen = self.screenHistory.pop()
            if self.canNavigateTo(screen):
                self.currentScreen = screen
                self._showScreen(screen)
                return
        target = "dashboard" if self._authManager.getCurrentUser() else "login"
        self.currentScreen = target
        self._showScreen(target)

    def getCurrentScreen(self) -> str:
        return self.currentScreen
