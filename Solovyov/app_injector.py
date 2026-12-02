from pathlib import Path

from runtime.routes import _logout, _show_screen
from runtime.sync import _sync_metrics
from screens import (
    DashboardScreen, LoginScreen, MedicationScreen, NotificationsScreen,
    ProfileScreen, SocialScreen, StatsScreen, TrainingScreen,
)
from screens.profile import _show_recovery_code
from services import (
    AnalyticsService, AuthManager, DataManager, DeviceManager, NavigationManager, NotificationManager,
)
from services.achievements import AchievementSystem
from services.challenges import ChallengeManager
from services.friends import SocialService
from services.medication import MedicationManager
from services.nutrition import NutritionAdvisor
from services.training import TrainingPlanner


class AppInjector:
    def __init__(self, app, database_path: Path):
        self._app = app
        self._database_path = database_path
        self._errors = {}

    def createAuthManager(self) -> AuthManager:
        return AuthManager(self.dataManager)

    def createDeviceManager(self) -> DeviceManager:
        return DeviceManager(self.dataManager, self.authManager)

    def createDataManager(self) -> DataManager:
        return DataManager(self._database_path)

    def createAnalyticsService(self) -> AnalyticsService:
        return AnalyticsService(self.dataManager)

    def createNotificationManager(self) -> NotificationManager:
        return NotificationManager(self.dataManager)

    def createNavigationManager(self) -> NavigationManager:
        return NavigationManager(self.authManager, lambda page: _show_screen(self._app, page))

    def createLoginScreen(self) -> LoginScreen:
        return LoginScreen(self._app._root, self.authManager, self.navigationManager, self._errors)

    def createDashboardScreen(self) -> DashboardScreen:
        return DashboardScreen(self._app._root, self.dataManager, self.navigationManager,
                               self.authManager.getCurrentUser(),
                               lambda: _sync_metrics(self))

    def createStatsScreen(self) -> StatsScreen:
        return StatsScreen(self._app._root, self.dataManager, self.analyticsService,
                           self.navigationManager, self.authManager.getCurrentUser().id)

    def createProfileScreen(self) -> ProfileScreen:
        user = self.authManager.getCurrentUser()
        return ProfileScreen(self._app._root, self.dataManager, self.deviceManager,
                             self.navigationManager, user, lambda: _logout(self), lambda: _show_recovery_code(self))

    def createNotificationsScreen(self) -> NotificationsScreen:
        return NotificationsScreen(self._app._root, self.notificationManager,
                                   self.navigationManager, self.authManager.getCurrentUser().id)

    def createMedicationManager(self) -> MedicationManager:
        return MedicationManager(self.dataManager, self.notificationManager, self.authManager.getCurrentUser().id)

    def createMedicationScreen(self) -> MedicationScreen:
        return MedicationScreen(self._app._root, self.createMedicationManager(), self.notificationManager,
                                self.navigationManager, self.authManager.getCurrentUser().id)

    def createTrainingPlanner(self) -> TrainingPlanner:
        return TrainingPlanner(self.dataManager, self.analyticsService, self.authManager.getCurrentUser().id)

    def createNutritionAdvisor(self) -> NutritionAdvisor:
        return NutritionAdvisor(self.dataManager, self.authManager.getCurrentUser().id)

    def createTrainingScreen(self) -> TrainingScreen:
        return TrainingScreen(self._app._root, self.createTrainingPlanner(), self.createNutritionAdvisor(),
                              self.navigationManager, self.authManager.getCurrentUser())

    def createSocialService(self) -> SocialService:
        return SocialService(self.dataManager, self.authManager.getCurrentUser().id)

    def createChallengeManager(self) -> ChallengeManager:
        return ChallengeManager(self.dataManager, self.authManager.getCurrentUser().id)

    def createAchievementSystem(self) -> AchievementSystem:
        return AchievementSystem(self.dataManager, self.notificationManager)

    def createSocialScreen(self) -> SocialScreen:
        return SocialScreen(self._app._root, self.createSocialService(), self.createChallengeManager(),
                            self.createAchievementSystem(), self.navigationManager, self.dataManager,
                            self.authManager.getCurrentUser().id)

    def initializeDependencies(self) -> None:
        self.dataManager = self.createDataManager()
        self.authManager = self.createAuthManager()
        self.deviceManager = self.createDeviceManager()
        self.analyticsService = self.createAnalyticsService()
        self.notificationManager = self.createNotificationManager()
        self.navigationManager = self.createNavigationManager()
