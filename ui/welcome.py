from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
from ui.theme import PORTAL_STYLESHEET


class WelcomeScreen(QWidget):
    def __init__(self, full_name):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint)
        self.setWindowTitle("SS STEEL SOLUTIONS")
        self.setObjectName("WelcomeScreen")
        self.setFixedSize(500, 220)
        self.setWindowModality(Qt.ApplicationModal)
        self.setStyleSheet(PORTAL_STYLESHEET + """
            QWidget#WelcomeScreen {
                background-color: #f4f7fb;
                border: 1px solid #dbe3eb;
                border-radius: 12px;
            }
            QLabel#brand {
                background: transparent;
                color: #17324d;
                font-size: 28px;
                font-weight: 700;
            }
            QLabel#message {
                background: transparent;
                color: #526579;
                font-size: 15px;
            }
        """)

        brand = QLabel("SS_STEEL_SOLUTIONS")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignCenter)
        message = QLabel(f"Welcome, {full_name or 'there'}")
        message.setObjectName("message")
        message.setTextFormat(Qt.PlainText)
        message.setAlignment(Qt.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(12)
        layout.addStretch()
        layout.addWidget(brand)
        layout.addWidget(message)
        layout.addStretch()

        screen = QApplication.primaryScreen()
        if screen:
            self.move(screen.availableGeometry().center() - self.rect().center())
