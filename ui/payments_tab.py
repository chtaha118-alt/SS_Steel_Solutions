from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget, QGroupBox)

from core import payments
from ui.animations import connect_busy, run_busy_action
from ui.resizable_table import ResizableTableWidget
from ui.theme import SPACING, set_button_variant
from ui.table_helpers import format_timestamp, numeric_item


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
        for column, width in enumerate((75, 82, 155, 105, 130, 135, 155)):
            self.table.setColumnWidth(column, width)

        controls = QHBoxLayout()
        controls.setSpacing(SPACING["sm"])
        refresh = QPushButton("Refresh")
        set_button_variant(refresh, "tertiary")
        connect_busy(refresh, self.refresh, "Refreshing...")
        self.view_receipt = QPushButton("View receipt")
        set_button_variant(self.view_receipt, "secondary")
        self.view_receipt.clicked.connect(self.open_receipt)
        confirm = QPushButton("Confirm payment")
        set_button_variant(confirm, "primary")
        confirm.clicked.connect(lambda: self.review(True, confirm))
        reject = QPushButton("Reject payment")
        set_button_variant(reject, "danger")
        reject.clicked.connect(lambda: self.review(False, reject))
        controls.addWidget(refresh)
        controls.addStretch()
        controls.addWidget(self.view_receipt)
        controls.addWidget(confirm)
        controls.addWidget(reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        heading_row = QHBoxLayout()
        heading = QLabel("Payment review")
        heading.setObjectName("sectionTitle")
        self.summary = QLabel("Loading pending payments...")
        self.summary.setObjectName("mutedText")
        heading_row.addWidget(heading)
        heading_row.addStretch()
        heading_row.addWidget(self.summary)
        layout.addLayout(heading_row)
        instructions = QLabel(
            "Review submitted payments. Verify bank receipts and confirm cash only after it has "
            "been received."
        )
        instructions.setObjectName("mutedText")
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
            self.bank_name.setPlaceholderText("Bank name")
            self.account_name.setPlaceholderText("Account holder")
            self.account_number.setPlaceholderText("Account number")
            self.iban.setPlaceholderText("IBAN (if applicable)")
            form = QFormLayout(bank_group)
            form.setHorizontalSpacing(SPACING["md"])
            form.setVerticalSpacing(SPACING["sm"])
            form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            form.addRow("Bank", self.bank_name)
            form.addRow("Account name", self.account_name)
            form.addRow("Account number", self.account_number)
            form.addRow("IBAN", self.iban)
            save_bank = QPushButton("Save bank details")
            set_button_variant(save_bank, "primary")
            connect_busy(save_bank, self.save_bank_details, "Saving details...")
            form.addRow(save_bank)
            layout.addWidget(bank_group)
            self.load_bank_details()
        self.refresh()

    def refresh(self):
        try:
            self.rows = payments.list_pending_payments()
        except Exception as e:
            self.summary.setText("Pending payment list unavailable.")
            QMessageBox.warning(self, "Payments", f"Could not load pending payments:\n{e}")
            return
        self.summary.setText(
            f"{len(self.rows)} pending payment(s)"
            if self.rows else "No pending payments."
        )
        self.table.setRowCount(len(self.rows))
        for row_index, payment in enumerate(self.rows):
            values = [
                payment["id"], payment.get("order_id", ""),
                payment.get("customer_name", ""), payment["payment_stage"].title(),
                payment["payment_method"].replace("_", " ").title(),
                f"{float(payment['amount']):,.2f}",
                format_timestamp(payment.get("paid_at"), include_time=True),
            ]
            for column, value in enumerate(values):
                item = (
                    numeric_item(value, emphasize=column == 5)
                    if column in (0, 1, 5) else
                    QTableWidgetItem(str(value))
                )
                if column in (3, 4, 6):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column, item)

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

    def review(self, confirm, busy_button=None):
        payment = self.selected_payment()
        if not payment:
            return
        action = "confirm" if confirm else "reject"
        if QMessageBox.question(
            self, f"{action.title()} payment", f"Are you sure you want to {action} this payment?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) != QMessageBox.Yes:
            return

        def apply_review():
            try:
                payments.review_payment(payment["id"], confirm)
            except Exception as e:
                QMessageBox.warning(self, "Could not review payment", str(e))
                return
            self.refresh()

        if busy_button is not None:
            run_busy_action(busy_button, apply_review, "Reviewing...")
        else:
            apply_review()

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
