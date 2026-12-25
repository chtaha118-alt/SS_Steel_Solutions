
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QColor, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

BACKGROUND = Path(__file__).resolve().parent.parent / "assets" / "welcome_bg.jpg"


class WelcomeScreen(QWidget):
    accepted = Signal()

    def __init__(self, role):
        super().__init__(None, Qt.Window)

        self.setWindowTitle("STEEL SOLUTIONS")
        self.background = QPixmap(str(BACKGROUND))

        screen = QApplication.primaryScreen().availableGeometry()
        width = min(1120, int(screen.width() * .9), int(screen.height() * .9 * 16 / 9))
        height = width * 9 // 16

        self.resize(width, height)
        self.setMinimumSize(min(720, width), min(500, height))
        self.move(screen.center() - self.rect().center())

        def label(text, style):
            item = QLabel(text, alignment=Qt.AlignCenter)
            item.setTextFormat(Qt.PlainText)
            item.setStyleSheet("background:transparent;" + style)
            return item

        lay = QVBoxLayout(self)
        lay.addStretch()

        brand = label(
            "STEEL",
            "color:#e8edf2;font-size:58px;font-weight:900;font-style:italic"
        )
        lay.addWidget(brand)

        lay.addWidget(label(
            "SOLUTIONS",
            "color:#ff7a1a;font-size:58px;font-weight:900;font-style:italic"
        ))

        lay.addWidget(label(
            "—  Build Stronger. Trade Smarter.  —",
            "color:#8ec9ee;font-size:18px"
        ))

        lay.addSpacing(18)

        lay.addWidget(label(
            "Welcome to Steel Solutions!",
            "color:white;font-size:34px;font-family:'Segoe Script';font-weight:700"
        ))

        lay.addWidget(label(
            role or "",
            "color:#c9d1da;font-size:16px;font-weight:600"
        ))

        lay.addSpacing(16)

        ok = QPushButton("OK  —  Get Started", cursor=Qt.PointingHandCursor)

        ok.setStyleSheet(
            "QPushButton{background:#ff7a1a;color:#0b0d0f;border:0;"
            "border-radius:22px;padding:12px 44px;font-size:16px;font-weight:bold}"
            "QPushButton:hover{background:#ff9a4d}"
        )

        ok.setDefault(True)
        ok.setAutoDefault(True)
        ok.clicked.connect(self.accepted.emit)

        lay.addWidget(ok, 0, Qt.AlignCenter)
        lay.addStretch()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        pix = self.background.scaled(
            self.size(),
            Qt.KeepAspectRatioByExpanding,
            Qt.SmoothTransformation
        )

        p.drawPixmap(
            (self.width() - pix.width()) // 2,
            (self.height() - pix.height()) // 2,
            pix
        )

        p.fillRect(self.rect(), QColor(8, 12, 18, 150))
