from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QColor, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ui.theme import COLORS, PORTAL_STYLESHEET, SPACING, set_button_variant

BACKGROUND = Path(__file__).resolve().parent.parent / "assets" / "welcome_bg.jpg"


class WelcomeScreen(QWidget):
    accepted = Signal()

    def __init__(self, role):
        super().__init__(None, Qt.Window)
        self.setObjectName("welcomeScreen")
        self.setWindowTitle("SS Steel Solutions")
        self.setStyleSheet(PORTAL_STYLESHEET)
        self.background = QPixmap(str(BACKGROUND))

        screen = QApplication.primaryScreen().availableGeometry()
        width = min(1120, int(screen.width() * 0.9), int(screen.height() * 0.9 * 16 / 9))
        height = width * 9 // 16
        self.resize(width, height)
        self.setMinimumSize(min(720, width), min(500, height))
        self.move(screen.center() - self.rect().center())

        panel = QFrame()
        panel.setObjectName("welcomePanel")
        panel.setMaximumWidth(680)
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(
            SPACING["xl"], SPACING["xl"], SPACING["xl"], SPACING["xl"]
        )
        panel_layout.setSpacing(SPACING["md"])

        brand = QLabel("SS STEEL SOLUTIONS")
        brand.setObjectName("welcomeBrand")
        brand.setAlignment(Qt.AlignCenter)
        tagline = QLabel("Build Stronger. Trade Smarter.")
        tagline.setObjectName("welcomeTagline")
        tagline.setAlignment(Qt.AlignCenter)

        divider = QFrame()
        divider.setObjectName("welcomeDivider")
        divider.setFrameShape(QFrame.HLine)

        heading = QLabel("Welcome to your workspace")
        heading.setObjectName("welcomeHeading")
        heading.setAlignment(Qt.AlignCenter)
        description = QLabel(
            "Your SS Steel Solutions portal is ready."
        )
        description.setObjectName("welcomeDescription")
        description.setAlignment(Qt.AlignCenter)
        description.setWordWrap(True)
        role_label = QLabel(f"{role or 'User'} portal")
        role_label.setObjectName("welcomeRole")
        role_label.setAlignment(Qt.AlignCenter)

        self.continue_button = QPushButton("Continue")
        self.continue_button.setObjectName("welcomeContinueButton")
        set_button_variant(self.continue_button, "primary")
        self.continue_button.setMinimumWidth(210)
        self.continue_button.setMinimumHeight(44)
        self.continue_button.setDefault(True)
        self.continue_button.setAutoDefault(True)
        self.continue_button.clicked.connect(self.accepted.emit)

        panel_layout.addWidget(brand)
        panel_layout.addWidget(tagline)
        panel_layout.addSpacing(SPACING["sm"])
        panel_layout.addWidget(divider)
        panel_layout.addSpacing(SPACING["sm"])
        panel_layout.addWidget(heading)
        panel_layout.addWidget(description)
        panel_layout.addWidget(role_label)
        panel_layout.addSpacing(SPACING["sm"])
        panel_layout.addWidget(self.continue_button, 0, Qt.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["xl"], SPACING["xl"], SPACING["xl"], SPACING["xl"])
        layout.addStretch(1)
        layout.addWidget(panel, 0, Qt.AlignCenter)
        layout.addStretch(1)
        self.panel = panel

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        if not self.background.isNull():
            image = self.background.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            painter.drawPixmap(
                (self.width() - image.width()) // 2,
                (self.height() - image.height()) // 2,
                image,
            )
        else:
            painter.fillRect(self.rect(), QColor(COLORS["background"]))
        overlay = QColor(COLORS["background"])
        overlay.setAlpha(174)
        painter.fillRect(self.rect(), overlay)
