"""A different short tone for different buttons."""
import math, struct, tempfile, wave
from pathlib import Path
from PySide6.QtCore import QObject, QEvent
from PySide6.QtWidgets import QPushButton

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


class ClickSounds(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonRelease and isinstance(obj, QPushButton):
            text = obj.text().lower()
            for words, name in ((("approve",), "approve"), (("receipt", "payment", "invoice"), "receipt"),
                                (("ok", "save", "place"), "ok"),
                                (("delete", "reject", "cancel", "remove", "logout"), "warn")):
                if any(w in text for w in words):
                    break
            else:
                name = "click"
            play(name)
        return False
