from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QGroupBox,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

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
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.saved = []        # rows shown in "All invoices"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        controls = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_list)
        self.pdf = QPushButton("Save PDF")
        self.pdf.clicked.connect(self.save_pdf)
        controls.addWidget(refresh)
        controls.addWidget(self.pdf)
        controls.addStretch()
        layout.addLayout(controls)

        self.status_tables = {}
        for status in ("Advance-paid", "Half/partially paid", "Fully paid", "Unpaid"):
            group = QGroupBox(status)
            table = _table(["", "Invoice #", "Customer", "Total (PKR)", "Paid (PKR)",
                            "Remaining (PKR)", "Date"])
            table.setSelectionBehavior(QAbstractItemView.SelectRows)
            group_layout = QVBoxLayout(group)
            group_layout.setContentsMargins(8, 8, 8, 8)
            group_layout.addWidget(table)
            layout.addWidget(group)
            self.status_tables[status] = table

        self.refresh_list()

    def refresh_list(self):
        try:
            self.saved = invoices.list_invoices()
        except Exception as e:
            QMessageBox.warning(self, "Invoices", f"Could not load invoices:\n{e}")
            return

        grouped = {status: [] for status in self.status_tables}
        for inv in self.saved:
            grouped.setdefault(inv["status"], []).append(inv)

        for status, table in self.status_tables.items():
            rows = grouped.get(status, [])
            table.setRowCount(len(rows))
            table._invoice_rows = rows
            for row_index, inv in enumerate(rows):
                icon = ""
                if status in ("Unpaid", "Half/partially paid"):
                    icon = "●"
                elif status == "Fully paid":
                    icon = "●"
                else:
                    icon = "●"

                values = [
                    icon,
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
                        item.setForeground(Qt.GlobalColor.red if status in (
                            "Unpaid", "Half/partially paid"
                        ) else Qt.GlobalColor.darkGreen if status == "Fully paid"
                        else Qt.GlobalColor.darkYellow)
                        item.setTextAlignment(Qt.AlignCenter)
                    table.setItem(row_index, column, item)

    def save_pdf(self):
        selected_invoice = None
        for table in self.status_tables.values():
            selected = table.selectionModel().selectedRows()
            if selected:
                rows = getattr(table, "_invoice_rows", [])
                if selected[0].row() < len(rows):
                    selected_invoice = rows[selected[0].row()]
                break
        if not selected_invoice:
            QMessageBox.information(self, "Invoices", "Select an invoice first.")
            return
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
