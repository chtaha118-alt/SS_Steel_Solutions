from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget, QProgressBar
from ui.animations import animate, fade_in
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
                background-color: #14171b;
                border: 1px solid #ff7a1a;
                border-radius: 12px;
            }
            QLabel#brand {
                background: transparent;
                color: #f3f8ff;
                font-size: 28px;
                font-weight: 700;
            }
            QLabel#message {
                background: transparent;
                color: #91a7be;
                font-size: 15px;
            }
            QLabel#status {
                background: transparent;
                color: #ff7a1a;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 2px;
            }
        """)

        brand = QLabel("SS_STEEL_SOLUTIONS")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignCenter)
        message = QLabel(f"Welcome, {full_name or 'there'}")
        message.setObjectName("message")
        message.setTextFormat(Qt.PlainText)
        message.setAlignment(Qt.AlignCenter)
        status = QLabel("SECURE SESSION  /  READY")
        status.setObjectName("status")
        status.setAlignment(Qt.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(12)
        layout.addStretch()
        layout.addWidget(brand)
        layout.addWidget(message)
        layout.addSpacing(8)
        layout.addWidget(status)
        bar = QProgressBar(maximum=100, textVisible=False, fixedHeight=6)
        bar.setStyleSheet("QProgressBar{background:#2c323a;border:0}QProgressBar::chunk{background:#ff7a1a}")
        layout.addWidget(bar)
        layout.addStretch()
        animate(self, 100, lambda v: bar.setValue(int(v)), 2300)
        fade_in(brand)

        screen = QApplication.primaryScreen()
        if screen:
            self.move(screen.availableGeometry().center() - self.rect().center())
