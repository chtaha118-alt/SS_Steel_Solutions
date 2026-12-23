from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QVariantAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect

def animate(owner, end, update, ms=900):
    a = QVariantAnimation(owner, startValue=0.0, endValue=float(end), duration=ms)
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.valueChanged.connect(update)
    a.start(QVariantAnimation.DeleteWhenStopped)

def fade_in(w):
    effect = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(effect)
    a = QPropertyAnimation(effect, b"opacity", w, duration=350)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.finished.connect(lambda: w.setGraphicsEffect(None))
    a.start(QPropertyAnimation.DeleteWhenStopped)
