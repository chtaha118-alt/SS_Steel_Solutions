import sys
from PySide6.QtWidgets import QApplication
from core import auth
from ui.login import LoginWindow
from ui.admin_window import AdminWindow
from ui.welcome import WelcomeScreen
from ui.customer_window import CustomerWindow
from ui.sounds import ClickSounds
class AppController:
    def __init__(self):
        self.main = None
        self.welcome = None
        self.login = LoginWindow()
        self.login.logged_in.connect(self.open_main)

    @staticmethod
    def show_like(window, maximized):
        """Open the next window in the same maximized state as the previous one."""
        if maximized:
            window.showMaximized()
        else:
            window.showNormal()

    def start(self):
        self.login.show()

    def open_main(self, user):
        if user["role"] not in ("admin", "customer"):
            auth.logout()
            self.login.error.setText(
                "This account has an unsupported role."
            )
            self.login.show()
            return

        maximized = self.login.isMaximized()
        self.login.hide()

        role = user["role"].lower()

        if role == "admin":
            display_role = "Admin"
        else:
            display_role = "Customer"

        self.welcome = WelcomeScreen(display_role)
        self.show_like(self.welcome, maximized)

        self.welcome.accepted.connect(
            lambda: self.open_portal(user)
        )

    def open_portal(self, user):
        if user["role"] == "admin":
            self.main = AdminWindow(user)
        else:
            self.main = CustomerWindow(user)

        self.main.logout_requested.connect(self.on_logout)
        self.show_like(
            self.main,
            bool(self.welcome and self.welcome.isMaximized()),
        )

        if self.welcome:
            self.welcome.close()
            self.welcome = None

    def on_logout(self):
        auth.logout()

        self.show_like(
            self.login,
            bool(self.main and self.main.isMaximized()),
        )

        if self.main:
            self.main.close()
            self.main = None


if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Enable button click sounds throughout the application
    click_sounds = ClickSounds(app)
    app.installEventFilter(click_sounds)

    controller = AppController()
    controller.start()
    sys.exit(app.exec())
