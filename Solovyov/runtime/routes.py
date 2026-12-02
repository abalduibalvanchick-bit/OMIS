from .tasks import _run_scheduled_tasks


def _show_screen(app, page):
    if page == "dashboard":
        try:
            _run_scheduled_tasks(app)
        except OSError:
            pass
    if app._screen is not None:
        app._screen.destroy()
    injector = app.injector
    factories = {
        "login": injector.createLoginScreen,
        "recovery": injector.createLoginScreen,
        "register": injector.createLoginScreen,
        "error": injector.createLoginScreen,
        "dashboard": injector.createDashboardScreen,
        "stats": injector.createStatsScreen,
        "profile": injector.createProfileScreen,
        "devices": injector.createProfileScreen,
        "notifications": injector.createNotificationsScreen,
        "medication": injector.createMedicationScreen,
        "training": injector.createTrainingScreen,
        "social": injector.createSocialScreen,
    }
    app._screen = factories[page]()
    app._screen.pack(fill="both", expand=True)


def _logout(injector):
    injector.authManager.logout()
    injector.navigationManager.screenHistory.clear()
    injector.navigationManager.navigateTo("login")
