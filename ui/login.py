from pathlib import Path

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QVBoxLayout,
    QWidget,
)

from core import auth
from ui.animations import connect_busy, run_busy_action
from ui.theme import COLORS, PORTAL_STYLESHEET, SPACING, set_button_variant

BACKGROUND = Path(__file__).resolve().parent.parent / "assets" / "welcome_bg.jpg"


class _LoginBrandPanel(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("loginBrandPanel")
        self.setMinimumWidth(300)
        self.photo = QPixmap(str(BACKGROUND))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        if not self.photo.isNull():
            image = self.photo.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            painter.drawPixmap(
                (self.width() - image.width()) // 2,
                (self.height() - image.height()) // 2,
                image,
            )
        else:
            painter.fillRect(self.rect(), QColor(COLORS["surface"]))

        overlay = QColor(COLORS["background"])
        overlay.setAlpha(208)
        painter.fillRect(self.rect(), overlay)

        grid = QColor(COLORS["steel_blue"])
        grid.setAlpha(24)
        painter.setPen(QPen(grid, 1))
        for x in range(24, self.width(), 44):
            painter.drawLine(x, 0, x, self.height())
        for y in range(24, self.height(), 44):
            painter.drawLine(0, y, self.width(), y)

        painter.setPen(QPen(QColor(COLORS["orange"]), 2))
        painter.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        painter.setPen(QPen(QColor(COLORS["border"]), 1))
        painter.drawLine(self.width() - 1, 0, self.width() - 1, self.height())


class _StepIndicator(QWidget):
    def __init__(self, labels):
        super().__init__()
        self.labels = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["xs"])
        for index, text in enumerate(labels, start=1):
            label = QLabel(f"{index:02d}  {text}")
            label.setObjectName("authStep")
            label.setAlignment(Qt.AlignCenter)
            layout.addWidget(label, 1)
            self.labels.append(label)
        self.set_current(1)

    def set_current(self, current):
        for index, label in enumerate(self.labels, start=1):
            label.setProperty("active", index == current)
            label.setProperty("complete", index < current)
            label.style().unpolish(label)
            label.style().polish(label)


class SignupDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("authDialog")
        self.setWindowTitle("Create customer account")
        self.setMinimumWidth(500)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(560, min(680, int(screen.height() * 0.9)))
        self.current_step = 1

        title = QLabel("Create your account")
        title.setObjectName("authDialogTitle")
        subtitle = QLabel(
            "Set up your customer profile, then verify the email address to finish."
        )
        subtitle.setObjectName("mutedText")
        subtitle.setWordWrap(True)
        self.steps = _StepIndicator(("Details", "Create", "Verify", "Ready"))

        self.name = QLineEdit()
        self.name.setPlaceholderText("Full name")
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("Phone number")
        details_group = QGroupBox("1  Customer details")
        details_form = QFormLayout(details_group)
        details_form.setHorizontalSpacing(SPACING["md"])
        details_form.setVerticalSpacing(SPACING["sm"])
        details_form.addRow("Full name *", self.name)
        details_form.addRow("Phone *", self.phone)

        self.email = QLineEdit()
        self.email.setPlaceholderText("name@company.com")
        self.password = QLineEdit()
        self.password.setPlaceholderText("At least 6 characters")
        self.password.setEchoMode(QLineEdit.Password)
        account_group = QGroupBox("2  Account access")
        account_form = QFormLayout(account_group)
        account_form.setHorizontalSpacing(SPACING["md"])
        account_form.setVerticalSpacing(SPACING["sm"])
        account_form.addRow("Email *", self.email)
        account_form.addRow("Password *", self.password)

        self.otp_status = QLabel("Your details are used to create a customer account.")
        self.otp_status.setObjectName("authStatus")
        self.otp_status.setWordWrap(True)
        self.otp = QLineEdit()
        self.otp.setPlaceholderText("Enter the 6-digit code")
        self.otp.setMaxLength(6)
        self.verify_button = QPushButton("Verify email code")
        set_button_variant(self.verify_button, "primary")
        connect_busy(self.verify_button, self.verify_email, "Verifying...")
        self.resend_button = QPushButton("Resend code")
        set_button_variant(self.resend_button, "tertiary")
        connect_busy(self.resend_button, self.resend_code, "Requesting...")
        verification_group = QGroupBox("3  Email verification")
        verification_form = QFormLayout(verification_group)
        verification_form.setHorizontalSpacing(SPACING["md"])
        verification_form.setVerticalSpacing(SPACING["sm"])
        verification_form.addRow("Verification code", self.otp)
        verification_actions = QHBoxLayout()
        verification_actions.addWidget(self.resend_button)
        verification_actions.addStretch()
        verification_actions.addWidget(self.verify_button)
        verification_form.addRow(verification_actions)
        self.verification_group = verification_group
        verification_group.hide()

        self.confirmation = QLabel()
        self.confirmation.setObjectName("authConfirmation")
        self.confirmation.setWordWrap(True)
        self.confirmation.hide()
        self.finish_button = QPushButton("Continue to sign in")
        set_button_variant(self.finish_button, "primary")
        self.finish_button.clicked.connect(self.accept)
        self.finish_button.hide()

        self.signup_button = QPushButton("Create account")
        self.signup_button.setObjectName("authPrimaryButton")
        set_button_variant(self.signup_button, "primary")
        self.signup_button.setDefault(True)
        connect_busy(self.signup_button, self.submit, "Creating account...")
        self.cancel_button = QPushButton("Cancel")
        set_button_variant(self.cancel_button, "tertiary")
        self.cancel_button.clicked.connect(self.reject)

        actions = QHBoxLayout()
        actions.addWidget(self.cancel_button)
        actions.addStretch()
        actions.addWidget(self.signup_button)

        content = QWidget()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["lg"])
        layout.setSpacing(SPACING["md"])
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.steps)
        layout.addWidget(details_group)
        layout.addWidget(account_group)
        layout.addWidget(self.otp_status)
        layout.addWidget(verification_group)
        layout.addWidget(self.confirmation)
        layout.addStretch()
        layout.addLayout(actions)
        layout.addWidget(self.finish_button)
        self.details_group = details_group
        self.account_group = account_group

        self.name.returnPressed.connect(self.phone.setFocus)
        self.phone.returnPressed.connect(self.email.setFocus)
        self.email.returnPressed.connect(self.password.setFocus)
        self.password.returnPressed.connect(
            lambda: run_busy_action(self.signup_button, self.submit, "Creating account...")
        )
        self.otp.returnPressed.connect(
            lambda: run_busy_action(self.verify_button, self.verify_email, "Verifying...")
        )

    def _set_step(self, step):
        self.current_step = step
        self.steps.set_current(step)

    def _set_status(self, message, error=False, success=False):
        self.otp_status.setText(message)
        self.otp_status.setProperty("errorState", error)
        self.otp_status.setProperty("successState", success)
        self.otp_status.style().unpolish(self.otp_status)
        self.otp_status.style().polish(self.otp_status)

    def _show_confirmation(self, message):
        self._set_step(4)
        self.details_group.hide()
        self.account_group.hide()
        self.verification_group.hide()
        self.otp_status.hide()
        self.signup_button.hide()
        self.confirmation.setText(message)
        self.confirmation.show()
        self.finish_button.show()
        self.finish_button.setDefault(True)

    def submit(self):
        self._set_step(2)
        self._set_status("Creating your customer account...")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            signed_up = auth.signup_customer(
                self.email.text(), self.password.text(),
                self.name.text(), self.phone.text(),
            )
        except auth.AuthError as error:
            QApplication.restoreOverrideCursor()
            self._set_step(1)
            self._set_status(str(error), error=True)
            QMessageBox.warning(self, "Signup", str(error))
            return
        QApplication.restoreOverrideCursor()
        if signed_up:
            self._show_confirmation(
                "Your customer account is ready. Continue to the sign-in screen."
            )
            return

        self.details_group.setEnabled(False)
        self.account_group.setEnabled(False)
        self.signup_button.hide()
        self._set_step(3)
        self._set_status(
            f"Enter the verification code sent to {self.email.text().strip()}."
        )
        self.verification_group.show()
        self.verify_button.setDefault(True)
        self.otp.setFocus()

    def resend_code(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.resend_email_otp(self.email.text(), "signup")
        except auth.AuthError as error:
            QApplication.restoreOverrideCursor()
            self._set_status(str(error), error=True)
            QMessageBox.warning(self, "Email verification", str(error))
            return
        QApplication.restoreOverrideCursor()
        self._set_status("A new verification code has been requested.")

    def verify_email(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.complete_customer_signup(self.email.text(), self.otp.text())
        except auth.AuthError as error:
            QApplication.restoreOverrideCursor()
            self._set_status(str(error), error=True)
            QMessageBox.warning(self, "Email verification", str(error))
            return
        QApplication.restoreOverrideCursor()
        self._show_confirmation(
            "Email verified. Your customer account is ready to use."
        )


class PasswordResetDialog(QDialog):
    def __init__(self, email="", parent=None):
        super().__init__(parent)
        self.setObjectName("authDialog")
        self.setWindowTitle("Reset password")
        self.setMinimumWidth(480)
        self.resize(520, 520)

        title = QLabel("Reset your password")
        title.setObjectName("authDialogTitle")
        subtitle = QLabel(
            "Request a recovery code, then use it to choose a new password."
        )
        subtitle.setObjectName("mutedText")
        subtitle.setWordWrap(True)
        self.steps = _StepIndicator(("Request code", "New password", "Complete"))

        self.email = QLineEdit(email)
        self.email.setPlaceholderText("name@company.com")
        email_group = QGroupBox("1  Recovery email")
        email_form = QFormLayout(email_group)
        email_form.setHorizontalSpacing(SPACING["md"])
        email_form.setVerticalSpacing(SPACING["sm"])
        email_form.addRow("Email address", self.email)

        self.code = QLineEdit()
        self.code.setPlaceholderText("Enter the 6-digit reset code")
        self.code.setMaxLength(6)
        self.new_password = QLineEdit()
        self.new_password.setPlaceholderText("At least 6 characters")
        self.new_password.setEchoMode(QLineEdit.Password)
        self.confirm_password = QLineEdit()
        self.confirm_password.setPlaceholderText("Enter the new password again")
        self.confirm_password.setEchoMode(QLineEdit.Password)
        password_group = QGroupBox("2  Choose a new password")
        password_form = QFormLayout(password_group)
        password_form.setHorizontalSpacing(SPACING["md"])
        password_form.setVerticalSpacing(SPACING["sm"])
        password_form.addRow("Reset code", self.code)
        password_form.addRow("New password", self.new_password)
        password_form.addRow("Confirm password", self.confirm_password)
        self.password_group = password_group
        password_group.hide()

        self.status = QLabel(
            "If the email is eligible, a recovery code will be sent."
        )
        self.status.setObjectName("authStatus")
        self.status.setWordWrap(True)
        self.send_button = QPushButton("Send reset code")
        set_button_variant(self.send_button, "secondary")
        connect_busy(self.send_button, self.send_code, "Requesting code...")
        self.reset_button = QPushButton("Reset password")
        set_button_variant(self.reset_button, "primary")
        connect_busy(self.reset_button, self.reset_password, "Updating password...")
        self.resend_button = QPushButton("Resend code")
        set_button_variant(self.resend_button, "tertiary")
        connect_busy(self.resend_button, self.send_code, "Requesting code...")
        self.reset_button.hide()
        self.resend_button.hide()
        actions = QHBoxLayout()
        actions.addWidget(self.resend_button)
        actions.addStretch()
        actions.addWidget(self.send_button)
        actions.addWidget(self.reset_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["lg"])
        layout.setSpacing(SPACING["md"])
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.steps)
        layout.addWidget(email_group)
        layout.addWidget(password_group)
        layout.addWidget(self.status)
        layout.addStretch()
        layout.addLayout(actions)

        self.email.returnPressed.connect(
            lambda: run_busy_action(self.send_button, self.send_code, "Requesting code...")
        )
        self.code.returnPressed.connect(self.new_password.setFocus)
        self.new_password.returnPressed.connect(self.confirm_password.setFocus)
        self.confirm_password.returnPressed.connect(
            lambda: run_busy_action(
                self.reset_button, self.reset_password, "Updating password..."
            )
        )
        self.send_button.setDefault(True)

    def _set_status(self, message, error=False, success=False):
        self.status.setText(message)
        self.status.setProperty("errorState", error)
        self.status.setProperty("successState", success)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def send_code(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.request_password_reset(self.email.text())
        except auth.AuthError as error:
            QApplication.restoreOverrideCursor()
            self._set_status(str(error), error=True)
            QMessageBox.warning(self, "Password reset", str(error))
            return
        QApplication.restoreOverrideCursor()
        self.email.setEnabled(False)
        self.password_group.show()
        self.send_button.hide()
        self.resend_button.show()
        self.reset_button.show()
        self.steps.set_current(2)
        self._set_status(
            "Check your email for the recovery code, then enter it with a new password."
        )
        self.code.setFocus()
        self.reset_button.setDefault(True)

    def reset_password(self):
        if self.new_password.text() != self.confirm_password.text():
            self._set_status("The passwords do not match.", error=True)
            QMessageBox.warning(self, "Password reset", "The passwords do not match.")
            self.confirm_password.setFocus()
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.complete_password_reset(
                self.email.text(), self.code.text(), self.new_password.text()
            )
        except auth.AuthError as error:
            QApplication.restoreOverrideCursor()
            self._set_status(str(error), error=True)
            QMessageBox.warning(self, "Password reset", str(error))
            return
        QApplication.restoreOverrideCursor()
        self.steps.set_current(3)
        self._set_status(
            "Your password has been changed. You can now sign in with the new password.",
            success=True,
        )
        QMessageBox.information(
            self, "Password reset", "Your password has been changed. You can now log in."
        )
        self.accept()


class LoginWindow(QWidget):
    logged_in = Signal(dict)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("STEEL SOLUTIONS - Sign in")
        self.setObjectName("LoginWindow")
        screen = QApplication.primaryScreen().availableGeometry()
        width = min(1180, int(screen.width() * 0.92))
        height = min(760, int(screen.height() * 0.9))
        self.setMinimumSize(min(900, width), min(560, height))
        self.resize(width, height)
        self.setStyleSheet(PORTAL_STYLESHEET)

        brand = _LoginBrandPanel()
        brand_layout = QVBoxLayout(brand)
        brand_layout.setContentsMargins(SPACING["xl"], SPACING["xl"], SPACING["xl"], SPACING["xl"])
        brand_layout.setSpacing(SPACING["md"])

        brand_heading = QLabel("STEEL\nSOLUTIONS")
        brand_heading.setObjectName("brandTitle")
        brand_heading.setWordWrap(True)
        brand_tagline = QLabel("Build Stronger.\nTrade Smarter.")
        brand_tagline.setObjectName("brandTagline")
        brand_description = QLabel(
            "A trusted workspace for steel inventory, orders and customer trade."
        )
        brand_description.setObjectName("brandDescription")
        brand_description.setWordWrap(True)
        brand_footer = QLabel("SECURE CUSTOMER & ADMIN PORTAL")
        brand_footer.setObjectName("brandEyebrow")
        brand_layout.addStretch(1)
        brand_layout.addWidget(brand_heading)
        brand_layout.addSpacing(SPACING["sm"])
        brand_layout.addWidget(brand_tagline)
        brand_layout.addWidget(brand_description)
        brand_layout.addStretch(2)
        brand_layout.addWidget(brand_footer)

        form_panel = QWidget()
        form_panel.setObjectName("loginFormPanel")
        form_layout = QVBoxLayout(form_panel)
        form_layout.setContentsMargins(SPACING["xl"], SPACING["xl"], SPACING["xl"], SPACING["xl"])
        form_layout.setSpacing(SPACING["md"])
        form_layout.addStretch(1)

        form_eyebrow = QLabel("SECURE PORTAL")
        form_eyebrow.setObjectName("brandEyebrow")
        heading = QLabel("Welcome back")
        heading.setObjectName("loginHeading")
        subtitle = QLabel("Sign in to continue to your workspace.")
        subtitle.setObjectName("mutedText")
        subtitle.setWordWrap(True)
        form_layout.addWidget(form_eyebrow)
        form_layout.addWidget(heading)
        form_layout.addWidget(subtitle)
        form_layout.addSpacing(SPACING["sm"])

        email_label = QLabel("Email address")
        email_label.setObjectName("fieldLabel")
        self.email = QLineEdit()
        self.email.setObjectName("loginEmailInput")
        self.email.setPlaceholderText("name@company.com")
        self.email.setMinimumHeight(44)
        email_label.setBuddy(self.email)

        password_label = QLabel("Password")
        password_label.setObjectName("fieldLabel")
        self.password = QLineEdit()
        self.password.setObjectName("loginPasswordInput")
        self.password.setPlaceholderText("Enter your password")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setMinimumHeight(44)
        password_label.setBuddy(self.password)
        self.password.returnPressed.connect(
            lambda: run_busy_action(self.login_btn, self.do_login, "Signing in...")
        )
        self.email.returnPressed.connect(self.password.setFocus)

        self.error = QLabel("")
        self.error.setObjectName("loginError")
        self.error.setWordWrap(True)
        self.error.setMinimumHeight(24)
        form_layout.addWidget(email_label)
        form_layout.addWidget(self.email)
        form_layout.addWidget(password_label)
        form_layout.addWidget(self.password)
        form_layout.addWidget(self.error)

        self.login_btn = QPushButton("Sign in")
        self.login_btn.setObjectName("loginSubmitButton")
        set_button_variant(self.login_btn, "primary")
        self.login_btn.setMinimumHeight(46)
        self.login_btn.setDefault(True)
        connect_busy(self.login_btn, self.do_login, "Signing in...")
        form_layout.addWidget(self.login_btn)

        self.forgot_password_btn = QPushButton("Forgot password?")
        self.forgot_password_btn.setObjectName("loginTextAction")
        set_button_variant(self.forgot_password_btn, "tertiary")
        self.forgot_password_btn.clicked.connect(self.open_password_reset)
        forgot_row = QHBoxLayout()
        forgot_row.addStretch()
        forgot_row.addWidget(self.forgot_password_btn)
        form_layout.addLayout(forgot_row)

        separator = QFrame()
        separator.setObjectName("loginDivider")
        separator.setFrameShape(QFrame.HLine)
        form_layout.addWidget(separator)
        account_prompt = QLabel("New to STEEL SOLUTIONS?")
        account_prompt.setObjectName("mutedText")
        self.signup_btn = QPushButton("Create customer account")
        self.signup_btn.setObjectName("loginSignupButton")
        set_button_variant(self.signup_btn, "secondary")
        self.signup_btn.setMinimumHeight(42)
        self.signup_btn.clicked.connect(lambda: SignupDialog(self).exec())
        signup_row = QHBoxLayout()
        signup_row.addWidget(account_prompt, 1)
        signup_row.addWidget(self.signup_btn)
        form_layout.addLayout(signup_row)
        form_layout.addStretch(1)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(brand, 5)
        layout.addWidget(form_panel, 6)
        self.brand_panel = brand
        self.form_panel = form_panel

    def reset(self):
        self.password.clear()
        self.error.setText("")

    def do_login(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            user = auth.login(self.email.text(), self.password.text())
        except auth.AuthError as error:
            QApplication.restoreOverrideCursor()
            self.error.setText(str(error))
            self.password.setFocus()
            self.password.selectAll()
            return
        QApplication.restoreOverrideCursor()
        self.reset()
        self.logged_in.emit(user)

    def open_password_reset(self):
        PasswordResetDialog(self.email.text().strip(), self).exec()