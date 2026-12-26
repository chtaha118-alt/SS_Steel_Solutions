import os
import sys
import types
from unittest.mock import MagicMock

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
sys.modules.setdefault("core.supabase_client", fake)

from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from ui.animations import run_busy_action, set_action_enabled  # noqa: E402

_APP = QApplication.instance() or QApplication([])


@pytest.fixture(scope="session")
def app():
    return _APP


def dispose(widget, app):
    widget.close()
    widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def test_busy_action_disables_repeated_calls_and_restores_button(app):
    button = QPushButton("Save")
    calls = []

    def action():
        assert not button.isEnabled()
        assert button.text() == "Saving..."
        calls.append("saved")
        assert run_busy_action(button, lambda: calls.append("duplicate")) is None

    run_busy_action(button, action, "Saving...")

    assert calls == ["saved"]
    assert button.isEnabled()
    assert button.text() == "Save"
    assert not button.property("actionRunning")
    run_busy_action(
        button, lambda: set_action_enabled(button, False), "Submitting..."
    )

    assert not button.isEnabled()
    assert button.text() == "Save"
    set_action_enabled(button, True)
    dispose(button, app)


def test_busy_action_restores_control_after_action_failure(app):
    button = QPushButton("Save")

    def fail():
        raise RuntimeError("save failed")

    with pytest.raises(RuntimeError, match="save failed"):
        run_busy_action(button, fail, "Saving...")

    assert button.isEnabled()
    assert button.text() == "Save"
    dispose(button, app)


