from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QFileDialog,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QTableWidgetItem, QVBoxLayout, QWidget, QDialog,
                               QInputDialog)

from core import invoices
from reports.invoice_pdf import build_invoice_pdf
from ui.resizable_table import ResizableTableWidget
from ui.manual_invoice import ManualInvoiceDialog


def _table(headers):
    table = ResizableTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    return table


class InvoicesTab(QWidget):
    status_order = ("Advance-paid", "Fully paid", "Unpaid", "Refunded", "Cancelled")

    def __init__(self, user):
        super().__init__()
        self.user = user
        self.saved = []
        self.current_status = self.status_order[0]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)
        self.heading = QLabel()
        self.heading.setStyleSheet("font-size: 20px; font-weight: bold;")
        self.summary = QLabel()
        self.summary.setObjectName("mutedText")
        controls = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_list)
        self.pdf = QPushButton("Save PDF")
        self.pdf.clicked.connect(self.save_pdf)
        new_invoice = QPushButton("New manual invoice")
        new_invoice.clicked.connect(self.new_manual_invoice)
        record = QPushButton("Record payment")
        record.clicked.connect(self.record_payment)
        controls.addWidget(new_invoice)
        controls.addWidget(record)
        controls.addWidget(refresh)
        controls.addWidget(self.pdf)
        controls.addStretch()
        layout.addWidget(self.heading)
        layout.addWidget(self.summary)
        layout.addLayout(controls)

        self.list_table = _table(
            ["Status", "Invoice #", "Customer", "Total (PKR)", "Paid (PKR)",
             "Remaining (PKR)", "Refunded (PKR)", "Date"]
        )
        self.list_table.setMinimumHeight(360)
        header = self.list_table.horizontalHeader()
        for column, width in enumerate((90, 95, 190, 145, 145, 145, 145, 175)):
            header.setSectionResizeMode(column, QHeaderView.Interactive)
            self.list_table.setColumnWidth(column, width)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(self.list_table, 1)

        self.refresh_list()

    def set_status(self, status):
        if status not in self.status_order:
            return
        self.current_status = status
        self.refresh_table()

    def refresh_list(self):
        try:
            self.saved = invoices.list_invoices()
        except Exception as e:
            QMessageBox.warning(self, "Invoices", f"Could not load invoices:\n{e}")
            return

        self.refresh_table()

    def refresh_table(self):
        rows = [inv for inv in self.saved if inv["status"] == self.current_status]
        self.heading.setText(self.current_status)
        self.summary.setText(f"{len(rows)} invoice(s)")
        self.list_table.setRowCount(len(rows))
        self.list_table._invoice_rows = rows

        icon_color = (
            Qt.GlobalColor.red
            if self.current_status == "Unpaid" else
            Qt.GlobalColor.darkGreen
            if self.current_status in ("Fully paid", "Refunded") else
            Qt.GlobalColor.darkYellow
        )
        for row_index, inv in enumerate(rows):
            values = [
                "●",
                inv["id"],
                (inv.get("customers") or {}).get("name", ""),
                f"{float(inv['total']):,.2f}",
                f"{float(inv['paid']):,.2f}",
                f"{float(inv['remaining']):,.2f}",
                f"{float(inv.get('refunded') or 0):,.2f}",
                str(inv.get("created_at") or "")[:16],
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setForeground(icon_color)
                    item.setTextAlignment(Qt.AlignCenter)
                self.list_table.setItem(row_index, column, item)

    def new_manual_invoice(self):
        try:
            dialog = ManualInvoiceDialog(self)
        except Exception as e:
            QMessageBox.warning(self, "Manual invoice", f"Could not load form data:\n{e}")
            return
        if dialog.exec() != QDialog.Accepted:
            return
        self.refresh_list()
        QMessageBox.information(
            self, "Manual invoice",
            f"Invoice #{dialog.invoice_id} created. Find it under its payment status to save the PDF.")

    def record_payment(self):
        selected = self.list_table.selectionModel().selectedRows()
        rows = getattr(self.list_table, "_invoice_rows", [])
        if not selected or selected[0].row() >= len(rows):
            QMessageBox.information(self, "Invoices", "Select an invoice first.")
            return
        invoice = rows[selected[0].row()]
        if invoice["status"] in ("Cancelled", "Refunded"):
            QMessageBox.information(
                self, "Record payment",
                "Cancelled orders cannot receive further payments.",
            )
            return
        if invoice.get("order_id"):
            QMessageBox.information(
                self, "Record payment",
                "This invoice belongs to an online order. Use the Payments tab for it.")
            return
        if invoice["remaining"] < 0.01:
            QMessageBox.information(self, "Record payment", "This invoice is already paid.")
            return
        amount, ok = QInputDialog.getDouble(
            self, "Record payment", f"Amount received for invoice #{invoice['id']} (PKR)",
            invoice["remaining"], 0.01, invoice["remaining"], 2)
        if not ok:
            return
        method, ok = QInputDialog.getItem(
            self, "Record payment", "Method", ["Cash", "Bank transfer"], 0, False)
        if not ok:
            return
        try:
            invoices.record_payment(
                invoice["id"], round(amount, 2),
                "cash" if method == "Cash" else "bank_transfer")
        except Exception as e:
            QMessageBox.warning(self, "Could not record payment", str(e))
            return
        self.refresh_list()

    def save_pdf(self):
        selected = self.list_table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Invoices", "Select an invoice first.")
            return
        rows = getattr(self.list_table, "_invoice_rows", [])
        if selected[0].row() >= len(rows):
            QMessageBox.information(self, "Invoices", "Select an invoice first.")
            return
        selected_invoice = rows[selected[0].row()]
        invoice_id = selected_invoice["id"]
        path, _ = QFileDialog.getSaveFileName(
            self, "Save invoice", f"invoice_{invoice_id}.pdf", "PDF (*.pdf)")
        if not path:
            return
        try:
            build_invoice_pdf(invoices.get_invoice(invoice_id), path)
        except Exception as e:
            QMessageBox.warning(self, "Could not create PDF", str(e))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
