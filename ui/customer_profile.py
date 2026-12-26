from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)
from core import orders
from ui.animations import connect_busy
from ui.theme import SPACING, set_button_variant


class CustomerProfileDetails(QWidget):
    def __init__(self, profile=None, editable=False, parent=None):
        super().__init__(parent)
        self.editable = editable

        self.email = QLineEdit()
        self.email.setReadOnly(True)
        self.name = QLineEdit()
        self.name.setReadOnly(not editable)
        self.phone = QLineEdit()
        self.phone.setReadOnly(not editable)
        self.phone.setPlaceholderText("Add your phone number")
        self.address = QPlainTextEdit()
        self.address.setReadOnly(not editable)
        self.address.setMinimumHeight(72)
        self.address.setMaximumHeight(120)
        self.address.setPlaceholderText("Enter your delivery address")

        group = QGroupBox("Customer profile")
        form = QFormLayout(group)
        form.setHorizontalSpacing(SPACING["md"])
        form.setVerticalSpacing(SPACING["sm"])
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.addRow("Email", self.email)
        form.addRow("Full name", self.name)
        form.addRow("Phone", self.phone)
        form.addRow("Address *" if editable else "Address", self.address)

        layout = QVBoxLayout(self)
        layout.addWidget(group)
        self.set_profile(profile or {})

    def set_profile(self, profile):
        values = {
            "email": profile.get("email"),
            "name": profile.get("full_name"),
            "phone": profile.get("phone"),
            "address": profile.get("address"),
        }
        for field_name, value in values.items():
            field = getattr(self, field_name)
            text = (value or "").strip()
            if field_name == "email" or not self.editable:
                text = text or "Not provided"
            if field_name == "address":
                field.setPlainText(text)
            else:
                field.setText(text)


class CustomerProfileTab(QWidget):
    profile_saved = Signal(str)

    def __init__(self, user):
        super().__init__()
        self.user = user
        self.details = CustomerProfileDetails(editable=True)
        self.status_note = QLabel()
        self.status_note.setObjectName("interactionStatus")
        self.status_note.setWordWrap(True)
        self.status_note.hide()

        refresh = QPushButton("Refresh")
        set_button_variant(refresh, "tertiary")
        refresh.clicked.connect(self.load_profile)
        save = QPushButton("Save profile")
        set_button_variant(save, "primary")
        connect_busy(save, self.save_profile, "Saving profile...")
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(refresh)
        actions.addWidget(save)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        title = QLabel("Your customer profile")
        title.setObjectName("dashboardPanelTitle")
        description = QLabel(
            "Keep your contact and delivery details current for order coordination."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(description)
        layout.addWidget(self.status_note)
        layout.addWidget(self.details)
        layout.addLayout(actions)
        layout.addStretch()

    def load_profile(self):
        try:
            profile = orders.get_customer_profile_for_user(self.user["id"])
        except Exception as error:
            self._set_status(f"Could not load profile details: {error}", error=True)
            QMessageBox.warning(
                self, "Customer profile", f"Could not load profile details:\n{error}"
            )
            profile = {}
        else:
            self.status_note.hide()
        profile = profile or {}
        self.details.set_profile({
            "email": profile.get("email") or self.user.get("email"),
            "full_name": profile.get("full_name") or self.user.get("full_name"),
            "phone": profile.get("phone") or self.user.get("phone"),
            "address": profile.get("address"),
        })

    def save_profile(self):
        full_name = self.details.name.text().strip()
        if not full_name:
            self._set_status("Enter your full name.", error=True)
            QMessageBox.warning(self, "Customer profile", "Enter your full name.")
            self.details.name.setFocus()
            return
        address = self.details.address.toPlainText().strip()
        if not address:
            self._set_status("Enter your delivery address.", error=True)
            QMessageBox.warning(
                self, "Customer profile", "Enter your delivery address."
            )
            self.details.address.setFocus()
            return
        phone = self.details.phone.text().strip()
        try:
            orders.save_customer_profile(full_name, address, phone)
        except Exception as error:
            self._set_status(f"Could not save profile details: {error}", error=True)
            QMessageBox.warning(
                self, "Customer profile", f"Could not save profile details:\n{error}"
            )
            return
        self.user["full_name"] = full_name
        self.user["phone"] = phone
        self.details.set_profile({
            "email": self.details.email.text(),
            "full_name": full_name,
            "phone": phone,
            "address": address,
        })
        self.profile_saved.emit(full_name)
        self._set_status("Profile details saved successfully.", success=True)
        QMessageBox.information(self, "Customer profile", "Profile details saved.")

    def _set_status(self, message, error=False, success=False):
        self.status_note.setText(message)
        self.status_note.setProperty("errorState", error)
        self.status_note.setProperty("successState", success)
        self.status_note.style().unpolish(self.status_note)
        self.status_note.style().polish(self.status_note)
        self.status_note.show()


class CustomerProfileDialog(QDialog):
    def __init__(self, profile, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Customer profile")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        layout.addWidget(CustomerProfileDetails(profile, editable=False))
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)