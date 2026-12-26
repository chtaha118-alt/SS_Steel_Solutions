from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget, QGroupBox)

from core import payments
from ui.resizable_table import ResizableTableWidget


class PaymentsTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.rows = []

        self.table = ResizableTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Payment", "Order", "Customer", "Stage", "Method", "Amount (PKR)", "Submitted"]
        )
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        self.view_receipt = QPushButton("View receipt")
        self.view_receipt.clicked.connect(self.open_receipt)
        confirm = QPushButton("Confirm payment")
        confirm.clicked.connect(lambda: self.review(True))
        reject = QPushButton("Reject payment")
        reject.clicked.connect(lambda: self.review(False))
        controls.addWidget(refresh)
        controls.addWidget(self.view_receipt)
        controls.addWidget(confirm)
        controls.addWidget(reject)
        controls.addStretch()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        instructions = QLabel(
            "Confirm bank transfers after checking the receipt. Confirm cash only after an admin "
            "receive it. Confirmed advance payment is required before delivery."
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        layout.addLayout(controls)
        layout.addWidget(self.table)

        if user.get("role") == "admin":
            bank_group = QGroupBox("Bank details shown to customers")
            self.bank_name = QLineEdit()
            self.account_name = QLineEdit()
            self.account_number = QLineEdit()
            self.iban = QLineEdit()
            form = QFormLayout(bank_group)
            form.setHorizontalSpacing(12)
            form.setVerticalSpacing(8)
            form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            form.addRow("Bank", self.bank_name)
            form.addRow("Account name", self.account_name)
            form.addRow("Account number", self.account_number)
            form.addRow("IBAN", self.iban)
            save_bank = QPushButton("Save bank details")
            save_bank.clicked.connect(self.save_bank_details)
            form.addRow(save_bank)
            layout.addWidget(bank_group)
            self.load_bank_details()
        self.refresh()

    def refresh(self):
        try:
            self.rows = payments.list_pending_payments()
        except Exception as e:
            QMessageBox.warning(self, "Payments", f"Could not load pending payments:\n{e}")
            return
        self.table.setRowCount(len(self.rows))
        for row_index, payment in enumerate(self.rows):
            values = [
                payment["id"], payment.get("order_id", ""),
                payment.get("customer_name", ""), payment["payment_stage"],
                payment["payment_method"], f"{float(payment['amount']):,.2f}",
                payment.get("paid_at", ""),
            ]
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(str(value)))

    def selected_payment(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Payments", "Select a payment first.")
            return None
        return self.rows[selected[0].row()]

    def open_receipt(self):
        payment = self.selected_payment()
        if not payment:
            return
        if not payment.get("proof_path"):
            QMessageBox.information(
                self, "Payment receipt", "This is a cash payment; there is no uploaded receipt."
            )
            return
        try:
            url = payments.create_receipt_url(payment["proof_path"])
        except Exception as e:
            QMessageBox.warning(self, "Payment receipt", f"Could not create receipt link:\n{e}")
            return
        if not url:
            QMessageBox.warning(self, "Payment receipt", "Supabase did not return a receipt link.")
            return
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, "Payment receipt", "Could not open the receipt link.")

    def review(self, confirm):
        payment = self.selected_payment()
        if not payment:
            return
        action = "confirm" if confirm else "reject"
        if QMessageBox.question(
            self, f"{action.title()} payment", f"Are you sure you want to {action} this payment?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            payments.review_payment(payment["id"], confirm)
        except Exception as e:
            QMessageBox.warning(self, "Could not review payment", str(e))
            return
        self.refresh()

    def load_bank_details(self):
        try:
            details = payments.get_bank_details()
        except Exception as e:
            QMessageBox.warning(self, "Bank details", f"Could not load bank details:\n{e}")
            return
        if details:
            self.bank_name.setText(details.get("bank_name") or "")
            self.account_name.setText(details.get("account_name") or "")
            self.account_number.setText(details.get("account_number") or "")
            self.iban.setText(details.get("iban") or "")

    def save_bank_details(self):
        try:
            payments.save_bank_details(
                self.bank_name.text(),
                self.account_name.text(),
                self.account_number.text(),
                self.iban.text(),
            )
        except Exception as e:
            QMessageBox.warning(self, "Could not save bank details", str(e))
            return
        QMessageBox.information(self, "Bank details", "Bank details saved.")
