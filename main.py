import sys
from PySide6.QtWidgets import QApplication
from core import auth
from ui.login import LoginWindow
from ui.sounds import ClickSounds
from ui.admin_window import AdminWindow

from ui.customer_window import CustomerWindow
from ui.welcome import WelcomeScreen


class AppController:
    def __init__(self):
        self.main = None
        self.welcome = None
        self.login = LoginWindow()
        self.login.logged_in.connect(self.open_main)

    def start(self):
        self.login.show()

    def open_main(self, user):
        if user["role"] not in ("admin", "staff", "customer"):
            auth.logout()
            self.login.error.setText("This account has an unsupported role.")
            self.login.show()
            return
        self.login.hide()
        self.welcome = WelcomeScreen(user.get("full_name"))
        self.welcome.show()
        self.welcome.accepted.connect(lambda: self.open_portal(user))

    def open_portal(self, user):
        if user["role"] in ("admin", "staff"):
            self.main = AdminWindow(user)
        else:
            self.main = CustomerWindow(user)
        self.main.logout_requested.connect(self.on_logout)
        self.main.showMaximized()
        if self.welcome:
            self.welcome.close()
            self.welcome = None

    def on_logout(self):
        auth.logout()
        self.login.show()          # show login first so the app never has zero windows
        self.main.close()
        self.main = None


if __name__ == "__main__":
    app = QApplication(sys.argv)
    sounds = ClickSounds()
    app.installEventFilter(sounds)
    controller = AppController()
    controller.start()
    sys.exit(app.exec())
