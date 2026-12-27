from PySide6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout, QLabel, QLineEdit, QPushButton,
                               QDialog, QMessageBox, QApplication, QFrame, QSizePolicy)
from PySide6.QtCore import Signal, Qt
from core import auth
from ui.theme import PORTAL_STYLESHEET


class SignupDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Create customer account")
        self.name = QLineEdit()
        self.phone = QLineEdit()
        self.email = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.otp = QLineEdit()
        self.otp.setPlaceholderText("Email verification code")
        self.otp_status = QLabel("")
        self.verify_button = QPushButton("Verify email code")
        self.verify_button.clicked.connect(self.verify_email)
        self.resend_button = QPushButton("Resend verification code")
        self.resend_button.clicked.connect(self.resend_code)
        form = QFormLayout()
        form.setContentsMargins(20, 20, 20, 12)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.addRow("Full name *", self.name)
        form.addRow("Phone *", self.phone)
        form.addRow("Email *", self.email)
        form.addRow("Password *", self.password)
        self.signup_button = QPushButton("Create account")
        self.signup_button.clicked.connect(self.submit)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 8, 20, 20)
        lay.setSpacing(10)
        lay.addLayout(form)
        lay.addWidget(self.signup_button)
        lay.addWidget(self.otp_status)
        lay.addWidget(self.otp)
        lay.addWidget(self.verify_button)
        lay.addWidget(self.resend_button)
        self.otp_status.hide()
        self.otp.hide()
        self.verify_button.hide()
        self.resend_button.hide()

    def submit(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            signed_up = auth.signup_customer(self.email.text(), self.password.text(),
                                             self.name.text(), self.phone.text())
        except auth.AuthError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Signup", str(e))
            return
        QApplication.restoreOverrideCursor()
        if signed_up:
            QMessageBox.information(self, "Signup", "Account created. You can log in now.")
            self.accept()
            return

        self.name.setEnabled(False)
        self.phone.setEnabled(False)
        self.email.setEnabled(False)
        self.password.setEnabled(False)
        self.signup_button.hide()
        self.otp_status.setText(f"Enter the verification code sent to {self.email.text().strip()}.")
        self.otp_status.show()
        self.otp.show()
        self.verify_button.show()
        self.resend_button.show()

    def resend_code(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.resend_email_otp(self.email.text(), "signup")
        except auth.AuthError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Email verification", str(e))
            return
        QApplication.restoreOverrideCursor()
        QMessageBox.information(
            self, "Email verification", "A new verification code has been requested."
        )

    def verify_email(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.complete_customer_signup(self.email.text(), self.otp.text())
        except auth.AuthError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Email verification", str(e))
            return
        QApplication.restoreOverrideCursor()
        QMessageBox.information(
            self, "Email verified", "Your email is verified. You can now log in."
        )
        self.accept()


class PasswordResetDialog(QDialog):
    def __init__(self, email="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Reset password")
        self.email = QLineEdit(email)
        self.email.setPlaceholderText("Email")
        self.code = QLineEdit()
        self.code.setPlaceholderText("Email reset code")
        self.new_password = QLineEdit()
        self.new_password.setPlaceholderText("New password")
        self.new_password.setEchoMode(QLineEdit.Password)
        self.confirm_password = QLineEdit()
        self.confirm_password.setPlaceholderText("Confirm new password")
        self.confirm_password.setEchoMode(QLineEdit.Password)
        self.status = QLabel("")
        self.status.setWordWrap(True)

        form = QFormLayout()
        form.setContentsMargins(20, 20, 20, 12)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.addRow("Email", self.email)
        form.addRow("Reset code", self.code)
        form.addRow("New password", self.new_password)
        form.addRow("Confirm password", self.confirm_password)

        self.send_button = QPushButton("Send reset code")
        self.send_button.clicked.connect(self.send_code)
        self.reset_button = QPushButton("Reset password")
        self.reset_button.clicked.connect(self.reset_password)
        self.resend_button = QPushButton("Resend reset code")
        self.resend_button.clicked.connect(self.send_code)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        layout.addLayout(form)
        layout.addWidget(self.status)
        layout.addWidget(self.send_button)
        layout.addWidget(self.reset_button)
        layout.addWidget(self.resend_button)
        self.code.hide()
        self.new_password.hide()
        self.confirm_password.hide()
        self.reset_button.hide()
        self.resend_button.hide()

    def send_code(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.request_password_reset(self.email.text())
        except auth.AuthError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Password reset", str(e))
            return
        QApplication.restoreOverrideCursor()
        self.email.setEnabled(False)
        self.code.show()
        self.new_password.show()
        self.confirm_password.show()
        self.send_button.hide()
        self.resend_button.show()
        self.reset_button.show()
        self.status.setText(
            "If this email is eligible for password reset, a reset code has been sent."
        )

    def reset_password(self):
        if self.new_password.text() != self.confirm_password.text():
            QMessageBox.warning(self, "Password reset", "The passwords do not match.")
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            auth.complete_password_reset(
                self.email.text(), self.code.text(), self.new_password.text()
            )
        except auth.AuthError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Password reset", str(e))
            return
        QApplication.restoreOverrideCursor()
        QMessageBox.information(
            self, "Password reset", "Your password has been changed. You can now log in."
        )
        self.accept()


class LoginWindow(QWidget):
    logged_in = Signal(dict)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("STEEL SOLUTIONS - Login")
        self.setObjectName("LoginWindow")
        screen = QApplication.primaryScreen().availableGeometry()
        width = min(420, int(screen.width() * 0.92))
        height = min(460, int(screen.height() * 0.92))
        self.setFixedWidth(width)
        self.setMinimumHeight(min(400, height))
        self.resize(width, height)
        self.setStyleSheet(PORTAL_STYLESHEET)

        title = QLabel('STEEL <span style="color: #ff7a29;">SOLUTIONS</span>')
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(
            "font-family: 'Bahnschrift', 'Segoe UI'; font-size: 34px;"
            "font-weight: bold; color: #ffffff; padding: 0px;"
        )
        sub = QLabel("A secure access to your operations")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 14px; font-style: italic;"
            "color: #a9b0b8; padding: 0px;"
        )

        self.email = QLineEdit()
        self.email.setPlaceholderText("Email")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.returnPressed.connect(self.do_login)
        self.error = QLabel("")
        self.error.setStyleSheet("color: #c0392b;")
        self.error.setWordWrap(True)

        login_btn = QPushButton("Login")
        login_btn.clicked.connect(self.do_login)
        self.forgot_password_btn = QPushButton("Forgot password?")
        self.forgot_password_btn.clicked.connect(self.open_password_reset)
        self.signup_btn = QPushButton("Create customer account")
        self.signup_btn.clicked.connect(lambda: SignupDialog(self).exec())

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 30, 28, 30)
        lay.setSpacing(14)
        header = QVBoxLayout()
        header.setSpacing(2)  # gap between heading and tagline
        for label in (title, sub):
            label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
            header.addWidget(label)
        lay.addLayout(header)
        accent = QFrame()
        accent.setObjectName("accentLine")
        lay.addWidget(accent)
        lay.addSpacing(8)
        for w in (
            self.email,
            self.password,
            self.error,
            login_btn,
            self.forgot_password_btn,
            self.signup_btn,
        ):
            lay.addWidget(w)

    def reset(self):
        self.password.clear()
        self.error.setText("")

    def do_login(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            user = auth.login(self.email.text(), self.password.text())
        except auth.AuthError as e:
            QApplication.restoreOverrideCursor()
            self.error.setText(str(e))
            return
        QApplication.restoreOverrideCursor()
        self.reset()
        self.logged_in.emit(user)

    def open_password_reset(self):
        PasswordResetDialog(self.email.text().strip(), self).exec()