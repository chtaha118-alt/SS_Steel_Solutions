from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                               QLineEdit, QPushButton, QDateEdit, QTableWidget,
                               QTableWidgetItem, QAbstractItemView, QMessageBox)
from core import orders
from ui.resizable_table import ResizableTableWidget


def _date_field(value=None, maximum=None):
    field = QDateEdit()
    field.setCalendarPopup(True)
    field.setDisplayFormat("yyyy-MM-dd")
    field.setDate(value or QDate.currentDate())
    if maximum:
        field.setMaximumDate(maximum)
    return field


class AdminApplicationTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.application = None

        self.email = QLineEdit(user.get("email") or "")
        self.email.setReadOnly(True)
        self.cnic = QLineEdit()
        self.dob = _date_field(QDate.currentDate().addYears(-30), QDate.currentDate())
        self.expiry = _date_field(QDate.currentDate().addYears(5))
        self.expiry.setMinimumDate(QDate.currentDate())
        initial_status = (
            "Email confirmed. Complete CNIC details and submit your application."
            if user.get("email_confirmed") else
            "Confirm your email before applying."
        )
        self.status = QLabel(initial_status)

        form = QFormLayout()
        form.setContentsMargins(16, 16, 16, 16)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.addRow("Verified account email", self.email)
        form.addRow("CNIC number", self.cnic)
        form.addRow("CNIC date of birth", self.dob)
        form.addRow("CNIC expiry date", self.expiry)

        self.submit_button = QPushButton("Submit admin application")
        self.submit_button.clicked.connect(self.submit_application)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addLayout(form)
        layout.addWidget(self.submit_button)
        layout.addWidget(self.status)
        self.refresh_application()

    def refresh_application(self):
        try:
            self.application = orders.get_admin_application(self.user["id"])
        except Exception as e:
            QMessageBox.warning(self, "Admin application", f"Could not load application:\n{e}")
            return
        if self.application:
            state = self.application["status"]
            if state == "pending":
                self.status.setText("Application pending owner review.")
                self.submit_button.setEnabled(False)
            elif state == "approved":
                self.status.setText("This account has admin access.")
                self.submit_button.setEnabled(False)
            else:
                self.status.setText("Previous application was declined. You may apply again.")

    def submit_application(self):
        if not self.user.get("email_confirmed"):
            QMessageBox.warning(self, "Admin application", "Confirm your email before applying.")
            return
        try:
            orders.submit_admin_application(
                self.cnic.text(), self.dob.date().toPython(), self.expiry.date().toPython()
            )
        except Exception as e:
            QMessageBox.warning(self, "Could not submit application", str(e))
            return
        QMessageBox.information(
            self, "Admin application",
            "Application submitted. Your account remains a customer until an admin approves it.",
        )
        self.refresh_application()


class AdminApplicationsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.table = ResizableTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Email", "CNIC", "Date of birth", "Expiry", "Submitted", "User ID"]
        )
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addStretch()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        approve = QPushButton("Approve")
        approve.clicked.connect(lambda: self.review(True))
        reject = QPushButton("Reject")
        reject.clicked.connect(lambda: self.review(False))
        controls.addWidget(refresh)
        controls.addWidget(approve)
        controls.addWidget(reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addLayout(controls)
        layout.addWidget(self.table)
        layout.addWidget(QLabel("Review the submitted CNIC details outside the app before approval."))

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        try:
            self.rows = orders.list_admin_applications()
        except Exception as e:
            QMessageBox.warning(self, "Applications", f"Could not load applications:\n{e}")
            return
        self.table.setRowCount(len(self.rows))
        keys = ["email", "cnic_number", "cnic_dob", "cnic_expiry", "created_at", "user_id"]
        for row_index, application in enumerate(self.rows):
            for column, key in enumerate(keys):
                self.table.setItem(row_index, column, QTableWidgetItem(str(application.get(key, ""))))

    def review(self, approve):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Applications", "Select an application first.")
            return
        application = self.rows[selected[0].row()]
        if approve and QMessageBox.question(
            self, "Approve admin",
            f"Give {application['email']} full admin access?",
        ) != QMessageBox.Yes:
            return
        try:
            orders.review_admin_application(application["user_id"], approve)
        except Exception as e:
            QMessageBox.warning(self, "Could not review application", str(e))
            return
        if approve:
            QMessageBox.information(
                self, "Admin application",
                "Approved. The applicant must log out and log back in to open the admin dashboard.",
            )
        self.refresh()


class AdminAccountTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.cnic = QLineEdit()
        self.dob = _date_field(QDate.currentDate().addYears(-30), QDate.currentDate())
        self.expiry = _date_field(QDate.currentDate().addYears(5))
        self.expiry.setMinimumDate(QDate.currentDate())

        self.load_identity()
        form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.addRow("CNIC number", self.cnic)
        form.addRow("Date of birth", self.dob)
        form.addRow("Expiry date", self.expiry)
        save_identity = QPushButton("Save CNIC details")
        save_identity.clicked.connect(self.save_identity)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addLayout(form)
        layout.addWidget(save_identity)
        layout.addStretch()

    def load_identity(self):
        try:
            identity = orders.get_admin_identity(self.user["id"])
        except Exception as e:
            QMessageBox.warning(self, "Admin account", f"Could not load identity details:\n{e}")
            return
        if identity:
            self.cnic.setText(identity.get("cnic_number") or "")
            dob = QDate.fromString(str(identity.get("cnic_dob") or ""), Qt.ISODate)
            expiry = QDate.fromString(str(identity.get("cnic_expiry") or ""), Qt.ISODate)
            if dob.isValid():
                self.dob.setDate(dob)
            if expiry.isValid():
                self.expiry.setDate(expiry)

    def save_identity(self):
        try:
            orders.update_admin_identity(
                self.cnic.text(), self.dob.date().toPython(), self.expiry.date().toPython()
            )
        except Exception as e:
            QMessageBox.warning(self, "Could not save CNIC details", str(e))
            return
        QMessageBox.information(self, "Admin account", "CNIC details updated.")
