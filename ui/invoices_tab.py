from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QFileDialog,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core import invoices
from reports.invoice_pdf import build_invoice_pdf
from ui.resizable_table import ResizableTableWidget


def _table(headers):
    table = ResizableTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    return table


class InvoicesTab(QWidget):
    status_order = ("Advance-paid", "Half/partially paid", "Fully paid", "Unpaid")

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
        controls.addWidget(refresh)
        controls.addWidget(self.pdf)
        controls.addStretch()
        layout.addWidget(self.heading)
        layout.addWidget(self.summary)
        layout.addLayout(controls)

        self.list_table = _table(
            ["Status", "Invoice #", "Customer", "Total (PKR)", "Paid (PKR)",
             "Remaining (PKR)", "Date"]
        )
        self.list_table.setMinimumHeight(360)
        header = self.list_table.horizontalHeader()
        for column, width in enumerate((90, 95, 190, 145, 145, 165, 175)):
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
            if self.current_status in ("Unpaid", "Half/partially paid") else
            Qt.GlobalColor.darkGreen
            if self.current_status == "Fully paid" else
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
                str(inv.get("created_at") or "")[:16],
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setForeground(icon_color)
                    item.setTextAlignment(Qt.AlignCenter)
                self.list_table.setItem(row_index, column, item)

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
