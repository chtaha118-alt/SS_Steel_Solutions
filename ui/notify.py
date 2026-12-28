from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFrame, QLabel, QPushButton, QVBoxLayout

STYLE = """
QFrame#card { background: #151d27; border: 1px solid #2c3a49;
              border-top: 4px solid #f28c28; border-radius: 12px; }
QLabel { background: transparent; border: none; color: #9fb0c0; font-size: 14px; }
QLabel#icon { background: #173a2e; color: #3ddc97; border-radius: 28px;
              font-size: 28px; font-weight: bold; }
QLabel#title { color: #ffffff; font-size: 20px; font-weight: bold; }
QPushButton { background: #f28c28; color: #10151c; border: none;
              border-radius: 6px; padding: 10px; font-weight: bold; }
QPushButton:hover { background: #ffa347; }
"""


def show_success(parent, title, message):
    dialog = QDialog(parent)
    dialog.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
    dialog.setAttribute(Qt.WA_TranslucentBackground)
    dialog.setStyleSheet(STYLE)

    card = QFrame()
    card.setObjectName("card")
    card.setFixedWidth(360)

    icon = QLabel("\u2713")
    icon.setObjectName("icon")
    icon.setFixedSize(56, 56)
    icon.setAlignment(Qt.AlignCenter)

    heading = QLabel(title)
    heading.setObjectName("title")
    heading.setAlignment(Qt.AlignCenter)

    text = QLabel(message)
    text.setWordWrap(True)
    text.setAlignment(Qt.AlignCenter)

    button = QPushButton("OK")
    button.setDefault(True)
    button.clicked.connect(dialog.accept)

    layout = QVBoxLayout(card)
    layout.setContentsMargins(28, 28, 28, 24)
    layout.setSpacing(14)
    layout.addWidget(icon, 0, Qt.AlignHCenter)
    layout.addWidget(heading)
    layout.addWidget(text)
    layout.addSpacing(6)
    layout.addWidget(button)

    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.addWidget(card)
    dialog.exec()