import sys
from psycopg import Error as DatabaseError
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QSettings, QStandardPaths, QTime, QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QMainWindow, QStackedWidget, QWidget, QVBoxLayout

from administration import SystemAdministrator
from admin_page import AdminPage
from reports import Analyst
from analyst_page import AnalystPage
from engineer import SafetyEngineer, SCENARIOS
from audit import AuditArchiveService
from telemetry import DataCollectionService, SeverityLevel
from response import AutoResponseEngine, DetectionEngine, NotificationService, ResponseScenario
from engineer_page import EngineerPage
from incident import Dispatcher
from login_page import LoginPage
from monitoring_dashboard import MonitoringDashboard
from storage import PostgresStore
from ui_feedback import ASSETS, Toasts, confirm_action


class ApplicationWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Система автоматического детектирования и реагирования на аварийные ситуации")
        self.resize(1100, 720)
        self.setMinimumSize(900, 600)
        content = QWidget()
        content.setObjectName("appContent")
        self.setCentralWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 8, 10, 5)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)
        self.toasts = Toasts(content)
        self.toasts.setObjectName("toastLayer")

        bar = self.statusBar()
        bar.setSizeGripEnabled(False)
        self.session = QLabel()
        self.gateway_status = QLabel()
        self.clock = QLabel()
        bar.addWidget(self.session, 1)
        bar.addPermanentWidget(self.gateway_status)
        bar.addPermanentWidget(self.clock)
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.update_status)
        self.session_started = None
        self.settings = QSettings("OMIS-Lab2", "Dispatcher")
        self.login_page = LoginPage()
        self.store = PostgresStore()
        self.archive = AuditArchiveService(self.store)
        response = AutoResponseEngine(self.store)
        self.notifications = NotificationService()
        actions = response.actions
        scenarios = {
            SCENARIOS[0]: ResponseScenario("standard", SCENARIOS[0], SeverityLevel.CRITICAL_EMERGENCY,
                (actions["Задвижка подачи газа З-21"], actions["Вытяжная вентиляция В-22"], actions["Оповещение"])),
            SCENARIOS[1]: ResponseScenario("notify", SCENARIOS[1], SeverityLevel.CRITICAL_EMERGENCY,
                (actions["Оповещение"],)),
        }
        self.dispatcher = Dispatcher(self.archive, response)
        self.engineer = SafetyEngineer(scenarios, self.store)
        detection = DetectionEngine(self.engineer, self.archive, response, self.notifications)
        demo_sensor = self.engineer.sensors["Т-14"]
        demo_sensor.lastValue = 47
        collection = DataCollectionService([demo_sensor], self.archive, detection)
        self.dashboard = MonitoringDashboard(self.dispatcher, self.engineer.rules, collection, self.notifications)
        self.engineer_page = EngineerPage(self.engineer)
        self.admin = SystemAdministrator(self.archive)
        self.admin_page = AdminPage(self.admin)
        self.analyst = Analyst(self.archive)
        self.analyst_page = AnalystPage(self.analyst)
        self.workspaces = {
            "Диспетчер": (self.dispatcher, self.dashboard),
            "Инженер ПБ": (self.engineer, self.engineer_page),
            "Аналитик": (self.analyst, self.analyst_page),
            "Сисадмин": (self.admin, self.admin_page),
        }
        self.active_user = None
        self.pages.addWidget(self.login_page)
        self.pages.addWidget(self.dashboard)
        self.pages.addWidget(self.engineer_page)
        self.pages.addWidget(self.admin_page)
        self.pages.addWidget(self.analyst_page)
        saved_login = self.settings.value("login", "", type=str)
        self.login_page.login.setText(saved_login)
        self.login_page.remember.setChecked(bool(saved_login))

        self.login_page.submitted.connect(self.open_dashboard)
        for _, workspace in self.workspaces.values():
            workspace.logout_button.setToolTip("Выход из учётной записи · Super+Q")
            workspace.logout_button.clicked.connect(self.request_logout)
            workspace.notice.connect(self.toasts.show_notice)
        self.logout_shortcut = QShortcut(QKeySequence(Qt.Modifier.META | Qt.Key.Key_Q), self)
        self.logout_shortcut.setEnabled(False)
        self.logout_shortcut.activated.connect(self.request_logout)
        self.refresh_shortcut = QShortcut(QKeySequence("F5"), self)
        self.refresh_shortcut.activated.connect(self.refresh_workspace)
        self.status_timer.start(1000)
        self.update_status()

    def currentWidget(self):
        return self.pages.currentWidget()

    def update_status(self):
        if self.active_user is None:
            self.session.setText("Сеанс не начат")
        else:
            elapsed = max(0, int(monotonic() - self.session_started))
            hours, remainder = divmod(elapsed, 3600)
            minutes, seconds = divmod(remainder, 60)
            self.session.setText(f"{self.active_user.fullName} · {self.active_user.role} · {hours:02}:{minutes:02}:{seconds:02}")
        gateways = self.admin.gateways
        self.gateway_status.setText(f"Шлюзы на связи: {sum(g.online for g in gateways)} из {len(gateways)}")
        self.clock.setText(QTime.currentTime().toString("HH:mm:ss"))

    def refresh_workspace(self):
        page = self.currentWidget()
        if page is self.admin_page and page.tabs.currentIndex() == 1:
            page.check_network()
            self.toasts.show_notice("Сетевая сводка обновлена.")
        elif page is self.analyst_page and page.pages.currentIndex() == 1:
            page.refresh_report()

    def request_logout(self):
        if self.active_user is not None and confirm_action(
            self, "Выход из системы", "Завершить текущий сеанс и вернуться к форме входа?", "Выйти"
        ):
            self.return_to_login()

    def open_dashboard(self):
        page = self.login_page
        username = page.login.text().strip()
        try:
            account = self.admin.authenticate(username, page.password.text())
        except ValueError as exc:
            page.error.setText(str(exc))
            page.error.show()
            return
        if page.remember.isChecked():
            self.settings.setValue("login", username)
        else:
            self.settings.remove("login")
        self.active_user, workspace = self.workspaces[account.role]
        self.active_user.userId = account.login
        self.active_user.fullName = account.name
        workspace.identity.setText(f"{account.name}\n{account.role}")
        self.active_user.role = account.role
        if workspace is self.admin_page:
            self.admin_page.tabs.setCurrentIndex(0)
        if workspace is self.analyst_page:
            self.analyst_page.start_session()
        self.active_user.login()
        page.error.hide()
        page.reset_password()
        self.toasts.clear()
        self.session_started = monotonic()
        self.logout_shortcut.setEnabled(True)
        self.pages.setCurrentWidget(workspace)
        self.update_status()

    def return_to_login(self):
        self.active_user.logout()
        self.active_user = None
        self.engineer_page.reset_selection()
        page = self.login_page
        if not page.remember.isChecked():
            page.login.clear()
        self.logout_shortcut.setEnabled(False)
        self.toasts.clear()
        self.pages.setCurrentWidget(page)
        self.update_status()
        field = page.password if page.login.text() else page.login
        field.setFocus()


STYLE = """
QWidget { color: #182336; font: 14px sans-serif; }
QWidget#appContent { background: #f3f6fb; }
QDialog, QMessageBox { background: #f8faff; }
QStatusBar { background: #e7eef9; border-top: 1px solid #d5deeb; padding: 3px 8px; }
QStatusBar QLabel { color: #314567; padding: 2px 6px; }
QStatusBar::item { border: none; }
QWidget#toastLayer { background: transparent; }
QFrame#toast { background: #1c3455; border: 1px solid #365681; border-radius: 9px; }
QLabel#toastText { color: #ffffff; }
QLabel#toastDot { color: #8edbcf; }
QLabel#emptyState { color: #536687; padding: 16px; }

QLabel, QCheckBox { background: transparent; }
QLabel#title { font-size: 23px; font-weight: bold; }
QLabel#profileGuide { background:#e9f2fa; color:#294e6e; padding:9px 11px; border-radius:7px; }
QLabel#incidentInfo { background:#fff0f1; color:#7e2936; padding:9px 11px; border-radius:7px; }
QLabel#percentage { font-size:22px; color:#235ba0; font-weight:bold; }
QTableWidget::item { padding-left:6px; padding-right:6px; }
QLabel#metric { font-size: 24px; font-weight: bold; color:#214264; }
QLabel#networkSummary { color:#284665; background:#e9f1fb; padding:9px 12px; border-radius:7px; }
QLabel#heading { font-size: 17px; font-weight: bold; }
QLabel#hint { color: #5d6b80; }
QLabel#identity { color: #3b4a60; }
QFrame#card, QFrame#map { background: white; border: 1px solid #d0daea; border-radius: 10px; }
QFrame#card QLabel, QFrame#map QLabel { border: none; }
QFrame#map { background: #ebf1fa; }
QFrame#line { background: #d8dfe7; border: none; max-height: 1px; min-height: 1px; }
QLineEdit, QTextEdit { background: white; border: 1px solid #9daabd; border-radius: 5px; padding: 6px 8px; min-height: 22px; }
QLineEdit:focus, QTextEdit:focus { border: 1px solid #265dde; }
QLineEdit:disabled { background: #eef1f5; color: #8793a5; }
QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox { min-height: 28px; }
QPushButton { background: white; border: 1px solid #9daabd; border-radius: 5px; padding: 8px 14px; min-height: 22px; }
QPushButton:focus { border: 1px solid #265dde; }
QPushButton:hover { background: #eef3ff; }
QPushButton:disabled { color: #98a3b3; background: #f2f4f7; border-color: #d3d9e2; }
QPushButton#primary { background: #2860df; color: white; font-weight: bold; border-color: #2860df; }
QPushButton#primary:hover { background: #1f52c6; }
QPushButton#primary:pressed { background: #1746b1; }
QPushButton#danger { background: #bd252a; color: white; font-weight: bold; border-color: #bd252a; }
QPushButton#danger:hover { background: #a21f23; }
QPushButton#danger:disabled { background: #e9c4c5; border-color: #e9c4c5; color: white; }
QTableWidget QPushButton { padding: 2px 10px; margin: 4px 6px; min-height: 0; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #7d8ba0; border-radius: 3px; background: white; }
QCheckBox::indicator:checked { image: url("__CHECK__"); background: #285bd5; border-color: #285bd5; }
QCheckBox::indicator:hover { border-color: #265dde; }
QTabBar::tab { padding: 9px 18px; border: 1px solid #c6ced9; border-bottom: none;
    border-top-left-radius: 6px; border-top-right-radius: 6px; background: #f2f4f7; margin-right: 2px; }
QTabBar::tab:selected { background: white; font-weight: bold; color: #1746b1; }
QTabWidget::pane { border: 1px solid #c6ced9; top: -1px; }
QTableWidget, QListWidget, QTreeWidget { background: #ffffff; border: 1px solid #c6ced9; border-radius: 5px;
    alternate-background-color: #f7f9fb; selection-background-color: #dbe7ff; selection-color: #182336; }
QListWidget::item { padding: 5px 6px; }
QHeaderView::section { background: #eef1f5; border: none; border-bottom: 1px solid #c6ced9;
    padding: 7px; font-weight: bold; }
QProgressBar { background:#e0e8f2; border:none; min-height:9px; max-height:9px; border-radius:4px; }
QProgressBar::chunk { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2364a5,stop:1 #348eaf); border-radius:4px; }
QProgressBar#complete::chunk { background:#208469; }
QProgressBar#delayProgress::chunk { background:#ae791d; }
QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox { background:#fff; border:1px solid #aebdd0; border-radius:5px; padding:2px 6px; }
QComboBox:focus, QDateEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus { border-color:#2860df; }
QPushButton#loginChoice { text-align:left; color:#245b96; border:1px solid transparent; background:#edf3fa; border-radius:4px; padding:1px 8px; min-height:17px; }
QPushButton#loginChoice:hover, QPushButton#loginChoice:focus { background:#dcebf9; border-color:#84a8cf; }
QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox { padding-right:22px; }
QComboBox::drop-down, QDateEdit::drop-down { subcontrol-origin:border; subcontrol-position:top right; width:20px; border:none; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin:border; subcontrol-position:top right; width:19px; height:15px; border:none; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin:border; subcontrol-position:bottom right; width:19px; height:15px; border:none; }
QComboBox::down-arrow, QDateEdit::down-arrow, QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image:url("__DOWN__"); width:12px; height:12px; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image:url("__UP__"); width:12px; height:12px; }
QTreeWidget::item { min-height:25px; }
QPushButton#manualOutline { background:#fffafb; color:#a83246; border:1px solid #c57180; font-weight:bold; }
QPushButton#manualOutline:hover { background:#fff; color:#b25a68; border-color:#d997a3; }
QPushButton#manualBlue { background:#275abb; border-color:#275abb; color:white; font-weight:bold; }
QPushButton#manualBlue:hover { background:#416ec3; border-color:#416ec3; }
QPushButton#manualOutline:pressed, QPushButton#manualBlue:pressed { background:#d6e3f5; color:#203e65; }
QPushButton#manualOutline:focus, QPushButton#manualBlue:focus { border:2px solid #294d7f; padding:7px 13px; }
QPushButton#manualOutline:disabled, QPushButton#manualBlue:disabled, QPushButton#primary:disabled { background:#e9eef4; color:#6b798a; border-color:#d4dde7; }
QToolTip { background: #182336; color: white; border: none; padding: 5px; }
QLabel#error { color: #a32828; }
QLabel#normal { background: #e0f7e8; color: #17643b; padding: 12px; border-radius: 6px; }
""".replace("__CHECK__", (ASSETS / "check.svg").as_posix())


STYLE = STYLE.replace("__DOWN__", (ASSETS / "chevron-down.svg").as_posix())
STYLE = STYLE.replace("__UP__", (ASSETS / "chevron-up.svg").as_posix())


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    try:
        window = ApplicationWindow()
    except (OSError, DatabaseError) as exc:
        QMessageBox.critical(None, "Ошибка запуска", f"Не удалось открыть хранилище PostgreSQL.\n{exc}")
        return 1
    app.aboutToQuit.connect(window.store.close)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
