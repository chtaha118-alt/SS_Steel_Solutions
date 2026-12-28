from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout,
)

STYLE = """
QFrame#card { background: #151d27; border: 1px solid #2c3a49;
              border-top: 4px solid #f28c28; border-radius: 12px; }
QLabel { background: transparent; border: none; color: #9fb0c0; font-size: 14px; }
QLabel#icon { border-radius: 28px; font-size: 28px; font-weight: bold; }
QLabel#title { color: #ffffff; font-size: 20px; font-weight: bold; }
QPushButton { background: #f28c28; color: #10151c; border: none;
              border-radius: 6px; padding: 10px; font-weight: bold; }
QPushButton:hover { background: #ffa347; }
QPushButton#secondary { background: #243140; color: #ffffff; }
QPushButton#secondary:hover { background: #2f4052; }
"""

# kind: (symbol, symbol colour, circle colour)
KINDS = {
    "success": ("\u2713", "#3ddc97", "#173a2e"),
    "info": ("i", "#6fb6e8", "#17324a"),
    "warning": ("!", "#f7b955", "#43331a"),
    "error": ("\u2715", "#ff7b7b", "#452226"),
    "question": ("?", "#f28c28", "#43301c"),
}


def _popup(parent, title, message, kind, ask=False, default_yes=False):
    """Show the popup. Returns True if OK / Yes was clicked."""
    dialog = QDialog(parent)
    dialog.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
    dialog.setAttribute(Qt.WA_TranslucentBackground)
    dialog.setWindowTitle(title)
    dialog.setStyleSheet(STYLE)

    card = QFrame()
    card.setObjectName("card")
    card.setFixedWidth(380)

    symbol, colour, circle = KINDS[kind]
    icon = QLabel(symbol)
    icon.setObjectName("icon")
    icon.setStyleSheet(f"color: {colour}; background: {circle};")
    icon.setFixedSize(56, 56)
    icon.setAlignment(Qt.AlignCenter)

    heading = QLabel(title)
    heading.setObjectName("title")
    heading.setWordWrap(True)
    heading.setAlignment(Qt.AlignCenter)

    text = QLabel(str(message))
    text.setTextFormat(Qt.PlainText)
    text.setWordWrap(True)
    text.setAlignment(Qt.AlignCenter)

    buttons = QHBoxLayout()
    buttons.setSpacing(10)
    yes = QPushButton("Yes" if ask else "OK")
    yes.clicked.connect(dialog.accept)
    chosen = yes
    if ask:
        no = QPushButton("No")
        no.setObjectName("secondary")
        no.clicked.connect(dialog.reject)
        buttons.addWidget(no)
        if not default_yes:
            chosen = no
    buttons.addWidget(yes)

    layout = QVBoxLayout(card)
    layout.setContentsMargins(28, 28, 28, 24)
    layout.setSpacing(14)
    layout.addWidget(icon, 0, Qt.AlignHCenter)
    layout.addWidget(heading)
    layout.addWidget(text)
    layout.addSpacing(6)
    layout.addLayout(buttons)

    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.addWidget(card)
    chosen.setDefault(True)
    chosen.setFocus()
    return dialog.exec() == QDialog.Accepted


def show_success(parent, title, message):
    _popup(parent, title, message, "success")


def _information(parent, title, text, *args, **kwargs):
    _popup(parent, title, text, "info")
    return QMessageBox.Ok


def _warning(parent, title, text, *args, **kwargs):
    _popup(parent, title, text, "warning")
    return QMessageBox.Ok


def _critical(parent, title, text, *args, **kwargs):
    _popup(parent, title, text, "error")
    return QMessageBox.Ok


def _question(parent, title, text,
              buttons=QMessageBox.Yes | QMessageBox.No,
              defaultButton=QMessageBox.NoButton):
    yes = _popup(parent, title, text, "question", ask=True,
                 default_yes=defaultButton == QMessageBox.Yes)
    return QMessageBox.Yes if yes else QMessageBox.No


# Importing this file once restyles every QMessageBox popup in the app.
QMessageBox.information = staticmethod(_information)
QMessageBox.warning = staticmethod(_warning)
QMessageBox.critical = staticmethod(_critical)
QMessageBox.question = staticmethod(_question)