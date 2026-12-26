import os
import sys
import types
from unittest.mock import MagicMock

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
fake.SUPABASE_KEY = ""
fake.SUPABASE_URL = ""
supabase_client = sys.modules.setdefault("core.supabase_client", fake)
if not hasattr(supabase_client, "SUPABASE_KEY"):
    supabase_client.SUPABASE_KEY = ""
if not hasattr(supabase_client, "SUPABASE_URL"):
    supabase_client.SUPABASE_URL = ""

from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402

from core import auth  # noqa: E402
from ui.login import LoginWindow, PasswordResetDialog, SignupDialog  # noqa: E402
from ui.welcome import WelcomeScreen  # noqa: E402

_APP = QApplication.instance() or QApplication([])


@pytest.fixture(scope="session")
def app():
    return _APP


def dispose(widget, app):
    widget.close()
    widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def test_login_success_and_inline_authentication_error(monkeypatch, app):
    login = LoginWindow()
    assert login.brand_panel.objectName() == "loginBrandPanel"
    assert login.form_panel.objectName() == "loginFormPanel"
    login.email.setText("buyer@example.com")
    login.password.setText("secret")
    users = []
    login.logged_in.connect(users.append)
    user = {"id": "customer-1", "role": "customer"}
    monkeypatch.setattr(auth, "login", lambda email, password: user)

    login.do_login()

    assert users == [user]
    assert login.password.text() == ""

    def fail_login(*_args):
        raise auth.AuthError("Wrong email or password.")

    monkeypatch.setattr(auth, "login", fail_login)
    login.password.setText("incorrect")
    login.do_login()
    assert login.error.text() == "Wrong email or password."
    dispose(login, app)
    assert app


def test_signup_verification_and_confirmation_steps(monkeypatch, app):
    dialog = SignupDialog()
    dialog.name.setText("Steel Buyer")
    dialog.phone.setText("555-0100")
    dialog.email.setText("buyer@example.com")
    dialog.password.setText("secret123")
    signup_calls = []
    monkeypatch.setattr(
        auth, "signup_customer",
        lambda *args: signup_calls.append(args) or False,
    )

    dialog.submit()

    assert signup_calls == [
        ("buyer@example.com", "secret123", "Steel Buyer", "555-0100")
    ]
    assert dialog.current_step == 3
    assert dialog.verification_group.isHidden() is False
    assert dialog.details_group.isEnabled() is False
    assert "buyer@example.com" in dialog.otp_status.text()

    resend_calls = []
    monkeypatch.setattr(
        auth, "resend_email_otp",
        lambda email, otp_type: resend_calls.append((email, otp_type)),
    )
    dialog.resend_code()
    assert resend_calls == [("buyer@example.com", "signup")]

    verify_calls = []
    monkeypatch.setattr(
        auth, "complete_customer_signup",
        lambda email, code: verify_calls.append((email, code)),
    )
    dialog.otp.setText("123456")
    accepted = []
    dialog.accepted.connect(lambda: accepted.append(True))
    dialog.verify_email()
    assert verify_calls == [("buyer@example.com", "123456")]
    assert dialog.current_step == 4
    assert dialog.confirmation.isHidden() is False
    dialog.finish_button.click()
    assert accepted == [True]
    dispose(dialog, app)
    assert app


def test_signup_without_otp_still_reaches_confirmation(monkeypatch, app):
    monkeypatch.setattr(auth, "signup_customer", lambda *_args: True)
    dialog = SignupDialog()

    dialog.submit()

    assert dialog.current_step == 4
    assert dialog.confirmation.isHidden() is False
    assert "ready" in dialog.confirmation.text().lower()
    dispose(dialog, app)
    assert app


def test_password_reset_keeps_request_resend_and_completion_actions(monkeypatch, app):
    requests = []
    completed = []
    monkeypatch.setattr(
        auth, "request_password_reset", lambda email: requests.append(email)
    )
    monkeypatch.setattr(
        auth, "complete_password_reset",
        lambda *args: completed.append(args),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    dialog = PasswordResetDialog("buyer@example.com")

    dialog.send_code()
    assert requests == ["buyer@example.com"]
    assert dialog.steps.labels[1].property("active") is True
    assert dialog.password_group.isHidden() is False

    dialog.resend_button.click()
    assert requests == ["buyer@example.com", "buyer@example.com"]
    dialog.code.setText("654321")
    dialog.new_password.setText("newsecret")
    dialog.confirm_password.setText("newsecret")
    dialog.reset_password()

    assert completed == [("buyer@example.com", "654321", "newsecret")]
    assert dialog.result() == QDialog.DialogCode.Accepted
    dispose(dialog, app)
    assert app


def test_welcome_continue_button_preserves_application_signal(app):
    welcome = WelcomeScreen("Admin")
    accepted = []
    welcome.accepted.connect(lambda: accepted.append(True))

    welcome.continue_button.click()

    assert accepted == [True]
    assert welcome.continue_button.isDefault()
    dispose(welcome, app)
    assert app
