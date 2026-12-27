from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QVariantAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect

def animate(owner, end, update, ms=900):
    a = QVariantAnimation(owner, startValue=0.0, endValue=float(end), duration=ms)
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.valueChanged.connect(update)
    a.finished.connect(lambda: update(float(end)))
    update(0.0)
    a.start(QVariantAnimation.DeleteWhenStopped)

def fade_in(w):
    previous = getattr(w, "_fade_in_animation", None)
    if previous is not None:
        previous.stop()
    effect = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(effect)
    a = QPropertyAnimation(effect, b"opacity", w, duration=180)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.OutCubic)
    w._fade_in_animation = a

    def finish():
        if w.graphicsEffect() is effect:
            w.setGraphicsEffect(None)
        if getattr(w, "_fade_in_animation", None) is a:
            del w._fade_in_animation

    a.finished.connect(finish)
    w.destroyed.connect(a.stop)
    a.start(QPropertyAnimation.DeleteWhenStopped)


def run_busy_action(button, action, busy_text="Working..."):
    if button.property("actionRunning"):
        return None

    original_text = button.text()
    was_enabled = button.isEnabled()
    original_cursor = button.cursor()
    button.setProperty("actionRunning", True)
    button.setProperty("actionEnabledOverride", None)
    button.setEnabled(False)
    button.setText(busy_text)
    button.setCursor(Qt.WaitCursor)
    button.repaint()
    try:
        return action()
    finally:
        button.setText(original_text)
        button.setCursor(original_cursor)
        enabled_override = button.property("actionEnabledOverride")
        button.setProperty("actionRunning", False)
        button.setProperty("actionEnabledOverride", None)
        button.setEnabled(
            bool(enabled_override) if enabled_override is not None else was_enabled
        )


def set_action_enabled(button, enabled):
    if button.property("actionRunning"):
        button.setProperty("actionEnabledOverride", bool(enabled))
    button.setEnabled(enabled)


def connect_busy(button, action, busy_text="Working..."):
    def invoke(_checked=False):
        return run_busy_action(button, action, busy_text)

    button.clicked.connect(invoke)
    return invoke
