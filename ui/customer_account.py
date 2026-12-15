from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QLabel, QMessageBox, QGroupBox,
)
from core import auth


class CustomerAccountTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user

        self.email = QLineEdit(user.get("email") or "")
        self.email.setReadOnly(True)
        self.new_email = QLineEdit()
        self.new_email.setPlaceholderText("New email address")
        self.email_code = QLineEdit()
        self.email_code.setPlaceholderText("Email OTP")
        send_email_code = QPushButton("Send code")
        send_email_code.clicked.connect(self.send_email_code)
        verify_email_code = QPushButton("Verify email")
        verify_email_code.clicked.connect(self.verify_email_code)

        email_form = QFormLayout()
        email_form.setHorizontalSpacing(12)
        email_form.setVerticalSpacing(10)
        email_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        email_form.addRow("Current email", self.email)
        email_form.addRow("New email", self.new_email)
        email_controls = QHBoxLayout()
        email_controls.addWidget(self.email_code)
        email_controls.addWidget(send_email_code)
        email_controls.addWidget(verify_email_code)
        email_form.addRow("Verification", email_controls)
        email_group = QGroupBox("Change email")
        email_group.setLayout(email_form)

        self.current_password = QLineEdit()
        self.current_password.setEchoMode(QLineEdit.Password)
        self.current_password.setPlaceholderText("Current password")
        self.new_password = QLineEdit()
        self.new_password.setEchoMode(QLineEdit.Password)
        self.new_password.setPlaceholderText("New password")
        self.confirm_password = QLineEdit()
        self.confirm_password.setEchoMode(QLineEdit.Password)
        self.confirm_password.setPlaceholderText("Confirm new password")
        save_password = QPushButton("Change password")
        save_password.clicked.connect(self.change_password)

        password_form = QFormLayout()
        password_form.setHorizontalSpacing(12)
        password_form.setVerticalSpacing(10)
        password_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        password_form.addRow("Current password", self.current_password)
        password_form.addRow("New password", self.new_password)
        password_form.addRow("Confirm new password", self.confirm_password)
        password_form.addRow(save_password)
        password_group = QGroupBox("Change password")
        password_group.setLayout(password_form)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(email_group)
        layout.addWidget(password_group)
        layout.addStretch()

    def send_email_code(self):
        try:
            auth.request_email_change(self.new_email.text())
        except auth.AuthError as error:
            QMessageBox.warning(self, "Change email", str(error))
            return
        QMessageBox.information(
            self, "Change email",
            "A verification code has been requested. Check your new email address.",
        )

    def verify_email_code(self):
        try:
            auth.verify_contact_change(
                "email", self.new_email.text(), self.email_code.text()
            )
        except auth.AuthError as error:
            QMessageBox.warning(self, "Change email", str(error))
            return
        updated_email = self.new_email.text().strip().lower()
        self.user["email"] = updated_email
        self.email.setText(updated_email)
        self.new_email.clear()
        self.email_code.clear()
        QMessageBox.information(self, "Change email", "Your email has been verified and updated.")

    def change_password(self):
        try:
            auth.change_customer_password(
                self.current_password.text(),
                self.new_password.text(),
                self.confirm_password.text(),
            )
        except auth.AuthError as error:
            QMessageBox.warning(self, "Change password", str(error))
            return
        self.current_password.clear()
        self.new_password.clear()
        self.confirm_password.clear()
        QMessageBox.information(self, "Change password", "Your password has been changed.")
