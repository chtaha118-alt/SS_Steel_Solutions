"""A short tone on every mouse click, with different tones for some buttons."""
import math, re, struct, tempfile, wave
from pathlib import Path
from PySide6.QtCore import QObject, QEvent, Qt
from PySide6.QtWidgets import QAbstractButton, QApplication

TONES = {"click": (500,), "ok": (523, 784), "approve": (523, 659, 784),
         "receipt": (880, 660), "warn": (300, 220), "notify": (784, 1047)}
try:
    import winsound
except ImportError:
    winsound = None


def play(name):
    if winsound is None:
        return
    path = Path(tempfile.gettempdir()) / f"steel_{name}.wav"
    if not path.exists():
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            for f in TONES[name]:
                w.writeframes(b"".join(struct.pack(
                    "<h", int(9000 * (1 - i / 2200) * math.sin(6.283 * f * i / 22050)))
                    for i in range(2200)))
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)


def tone_for(widget):
    """Tone name for a click on `widget` (None or a non-button gives "click")."""
    while widget is not None and not isinstance(widget, QAbstractButton):
        widget = widget.parentWidget()
    text = widget.text().lower().replace("&", "") if widget else ""
    for words, name in ((("approve",), "approve"), (("receipt", "payment", "invoice"), "receipt"),
                        (("ok", "save", "place"), "ok"),
                        (("delete", "reject", "cancel", "remove", "logout", "log out"), "warn")):
        if any(re.search(rf"\b{w}", text) for w in words):
            return name
    return "click"


class ClickSounds(QObject):
    def eventFilter(self, obj, event):
        # Each physical click reaches exactly one top-level window (including
        # dialogs, menus and drop-down lists), so it sounds once, anywhere.
        if (obj.isWindowType()
                and event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick)
                and event.button() in (Qt.LeftButton, Qt.RightButton)):
            play(tone_for(QApplication.widgetAt(event.globalPosition().toPoint())))
        return False
