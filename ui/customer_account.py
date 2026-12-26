from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QLabel, QMessageBox, QGroupBox,
)
from core import auth
from ui.animations import connect_busy
from ui.theme import SPACING, set_button_variant


class CustomerAccountTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user

        self.email = QLineEdit(user.get("email") or "")
        self.email.setReadOnly(True)
        self.new_email = QLineEdit()
        self.new_email.setPlaceholderText("New email address")
        self.email_code = QLineEdit()
        self.email_code.setPlaceholderText("Code from new email")
        self.current_email_code = QLineEdit()
        self.current_email_code.setPlaceholderText("Code from current email")
        send_email_code = QPushButton("Send code")
        set_button_variant(send_email_code, "secondary")
        connect_busy(send_email_code, self.send_email_code, "Requesting code...")
        self.resend_email_code_button = QPushButton("Resend code")
        set_button_variant(self.resend_email_code_button, "tertiary")
        connect_busy(
            self.resend_email_code_button, self.resend_email_code, "Requesting code..."
        )
        self.resend_email_code_button.hide()
        verify_email_code = QPushButton("Verify email")
        set_button_variant(verify_email_code, "primary")
        connect_busy(verify_email_code, self.verify_email_code, "Verifying...")

        email_form = QFormLayout()
        email_form.setHorizontalSpacing(SPACING["md"])
        email_form.setVerticalSpacing(SPACING["sm"])
        email_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        email_form.addRow("Current email", self.email)
        email_form.addRow("New email", self.new_email)
        email_form.addRow("New email code", self.email_code)
        email_form.addRow("Current email code (if requested)", self.current_email_code)
        email_controls = QHBoxLayout()
        email_controls.addWidget(send_email_code)
        email_controls.addWidget(self.resend_email_code_button)
        email_controls.addWidget(verify_email_code)
        email_form.addRow("Actions", email_controls)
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
        set_button_variant(save_password, "primary")
        connect_busy(save_password, self.change_password, "Updating password...")

        password_form = QFormLayout()
        password_form.setHorizontalSpacing(SPACING["md"])
        password_form.setVerticalSpacing(SPACING["sm"])
        password_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        password_form.addRow("Current password", self.current_password)
        password_form.addRow("New password", self.new_password)
        password_form.addRow("Confirm new password", self.confirm_password)
        password_form.addRow(save_password)
        password_group = QGroupBox("Change password")
        password_group.setLayout(password_form)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        title = QLabel("Account security")
        title.setObjectName("dashboardPanelTitle")
        description = QLabel(
            "Verify changes to your contact email and update your sign-in password."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(description)
        layout.addWidget(email_group)
        layout.addWidget(password_group)
        layout.addStretch()

    def send_email_code(self):
        try:
            auth.request_email_change(self.new_email.text())
        except auth.AuthError as error:
            QMessageBox.warning(self, "Change email", str(error))
            return
        self.email_code.clear()
        self.current_email_code.clear()
        QMessageBox.information(
            self, "Change email",
            "A verification code request was sent. Check both email inboxes. If a "
            "code only arrives at the new address, enable Secure email change in "
            "your hosted Supabase Auth settings.",
        )
        self.resend_email_code_button.show()

    def resend_email_code(self):
        try:
            auth.resend_email_otp(self.new_email.text(), "email_change")
        except auth.AuthError as error:
            QMessageBox.warning(self, "Change email", str(error))
            return
        QMessageBox.information(
            self, "Change email",
            "A new verification code request was sent. Check both email inboxes.",
        )

    def verify_email_code(self):
        target_email = self.new_email.text().strip().lower()
        if not target_email:
            QMessageBox.warning(self, "Change email", "Enter your new email address.")
            return

        pending_confirmation = False
        confirmations = (
            (target_email, self.email_code),
            (self.email.text().strip().lower(), self.current_email_code),
        )
        for verification_email, code_field in confirmations:
            code = code_field.text().strip()
            if not code:
                continue
            try:
                complete = auth.verify_contact_change(
                    "email", verification_email, code, target_email
                )
            except auth.AuthError as error:
                QMessageBox.warning(self, "Change email", str(error))
                return
            if complete:
                self._finish_email_change(target_email)
                return
            code_field.clear()
            pending_confirmation = True

        if pending_confirmation:
            QMessageBox.information(
                self, "Change email",
                "The code was accepted, but Supabase still requires confirmation "
                "from the other email address. Enter that address's code above.",
            )
            return
        QMessageBox.warning(
            self, "Change email", "Enter a verification code from either inbox."
        )

    def _finish_email_change(self, updated_email):
        self.user["email"] = updated_email
        self.email.setText(updated_email)
        self.new_email.clear()
        self.email_code.clear()
        self.current_email_code.clear()
        self.resend_email_code_button.hide()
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
