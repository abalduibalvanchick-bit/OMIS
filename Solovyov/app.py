import os
from pathlib import Path
import tkinter as tk

from app_injector import AppInjector
from runtime.demo_data import _demo_data
from runtime.tasks import _run_scheduled_tasks as _run_scheduled_tasks
from runtime.tasks import _tick
from screens.canvas import BG


class App:
    def __init__(self, root, database_path: Path):
        self.injector = AppInjector(self, database_path)
        self.isRunning: bool = False
        self._root = root
        self._screen = None
        self._timer = None

    @staticmethod
    def main() -> None:
        data_dir = Path(os.environ.get("HEALTHMONITOR_DATA_DIR", Path.home() / ".healthmonitor"))
        app = App(tk.Tk(), data_dir / "healthmonitor.sqlite3")
        app.initialize()
        app.run()

    def initialize(self) -> None:
        self._root.title("HealthMonitor")
        self._root.geometry("400x790")
        self._root.minsize(315, 580)
        self._root.configure(bg=BG)
        self._root.protocol("WM_DELETE_WINDOW", self.shutdown)
        self.injector.initializeDependencies()
        _demo_data(self.injector)
        self.injector.navigationManager.navigateTo("login")
        self._timer = self._root.after(30_000, lambda: _tick(self))

    def run(self) -> None:
        self.isRunning = True
        try:
            self._root.mainloop()
        finally:
            self.isRunning = False

    def shutdown(self) -> None:
        if self._timer is not None:
            self._root.after_cancel(self._timer)
        self.injector.dataManager._db.close()
        self._root.destroy()
        self.isRunning = False


if __name__ == "__main__":
    App.main()
