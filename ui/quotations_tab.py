"""Admin inbox for customer material queries and quotations."""
from decimal import Decimal, ROUND_HALF_UP

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from core import quotations
from ui.resizable_table import ResizableTableWidget


class QuotationsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.queries = []
        self.selected_query = None
        self.line_rows = []

        self.request_table = ResizableTableWidget(0, 4)
        self.request_table.setHorizontalHeaderLabels(
            ["Query", "Customer", "Submitted", "Status"]
        )
        self.request_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.request_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.request_table.setAlternatingRowColors(True)
        self.request_table.verticalHeader().setVisible(False)
        self.request_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.request_table.itemSelectionChanged.connect(self.load_selected_query)

        self.request_details = QPlainTextEdit()
        self.request_details.setReadOnly(True)
        self.request_details.setMaximumHeight(100)

        self.line_table = QTableWidget(0, 6)
        self.line_table.setHorizontalHeaderLabels(
            ["Material", "Quantity", "Unit", "Rate (PKR)", "Amount (PKR)", ""]
        )
        self.line_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.line_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        line_rows_header = self.line_table.verticalHeader()
        line_rows_header.setVisible(False)
        line_rows_header.setDefaultSectionSize(44)
        line_rows_header.setMinimumSectionSize(44)
        line_header = self.line_table.horizontalHeader()
        line_header.setSectionResizeMode(QHeaderView.Interactive)
        line_header.setMinimumSectionSize(90)
        for column, width in enumerate((200, 140, 100, 170, 190, 110)):
            self.line_table.setColumnWidth(column, width)
        line_header.setStretchLastSection(False)
        self.line_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Optional quotation notes")
        self.notes.setMaximumHeight(90)
        self.total = QLabel("Quotation total: PKR 0.00")
        self.add_line_button = QPushButton("Add material")
        self.add_line_button.clicked.connect(lambda: self.add_line())
        self.save_button = QPushButton("Save and send quotation")
        self.save_button.clicked.connect(self.save_quotation)
        self.refresh_button = QPushButton("Refresh queries")
        self.refresh_button.clicked.connect(self.refresh)
        self.add_line_button.setEnabled(False)
        self.save_button.setEnabled(False)

        actions = QHBoxLayout()
        actions.addWidget(self.add_line_button)
        actions.addStretch()
        actions.addWidget(self.total)
        actions.addWidget(self.save_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.request_table, 1)
        layout.addWidget(QLabel("Customer request"))
        layout.addWidget(self.request_details)
        layout.addWidget(QLabel("Quotation materials"))
        layout.addWidget(self.line_table)
        layout.addLayout(actions)
        layout.addWidget(QLabel("Notes"))
        layout.addWidget(self.notes)
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        selected_id = self.selected_query.get("id") if self.selected_query else None
        try:
            self.queries = quotations.list_admin_queries()
        except Exception as e:
            QMessageBox.warning(self, "Could not load material queries", str(e))
            return

        self.request_table.blockSignals(True)
        self.request_table.setRowCount(len(self.queries))
        for row_index, query in enumerate(self.queries):
            status = "Quotation ready" if query.get("quotation") else "Awaiting quotation"
            values = [
                f"Query #{query['id']}",
                query.get("customer_name") or "Customer",
                str(query.get("created_at") or "")[:10],
                status,
            ]
            for column, value in enumerate(values):
                self.request_table.setItem(
                    row_index, column, QTableWidgetItem(str(value))
                )
        self.request_table.clearSelection()
        self.request_table.blockSignals(False)
        self.selected_query = None
        self.load_selected_query()

        if selected_id is not None:
            for row_index, query in enumerate(self.queries):
                if query["id"] == selected_id:
                    self.request_table.selectRow(row_index)
                    break

    def load_selected_query(self):
        selected = self.request_table.selectionModel().selectedRows()
        if not selected:
            self.selected_query = None
            self.request_details.clear()
            self._clear_lines()
            self.notes.clear()
            self.add_line_button.setEnabled(False)
            self.save_button.setEnabled(False)
            return

        self.selected_query = self.queries[selected[0].row()]
        self.request_details.setPlainText(self.selected_query["request_text"])
        self._clear_lines()
        quote = self.selected_query.get("quotation") or {}
        for item in quote.get("items", []):
            self.add_line(
                item["material_name"], item["quantity"], item["unit"], item["rate"]
            )
        if not quote:
            self.add_line()
        self.notes.setPlainText(quote.get("notes") or "")
        self.add_line_button.setEnabled(True)
        self.save_button.setEnabled(True)
        self.update_total()

    def _clear_lines(self):
        self.line_rows = []
        self.line_table.setRowCount(0)
        self.update_total()

    def add_line(self, material_name="", quantity=1, unit="kg", rate=0):
        row = self.line_table.rowCount()
        self.line_table.insertRow(row)

        material = QLineEdit(str(material_name))
        quantity_box = QDoubleSpinBox()
        quantity_box.setRange(0.001, 999_999_999.999)
        quantity_box.setDecimals(3)
        quantity_box.setValue(float(quantity))
        unit_box = QLineEdit(str(unit))
        unit_box.setMaximumWidth(100)
        rate_box = QDoubleSpinBox()
        rate_box.setRange(0, 1_000_000_000)
        rate_box.setDecimals(2)
        rate_box.setValue(float(rate))
        amount = QLabel("PKR 0.00")
        remove = QPushButton("Remove")
        for widget in (material, quantity_box, unit_box, rate_box, amount, remove):
            widget.setMinimumHeight(36)

        line = {
            "material": material,
            "quantity": quantity_box,
            "unit": unit_box,
            "rate": rate_box,
            "amount": amount,
        }
        remove.clicked.connect(
            lambda _, item_line=line: self.remove_line(item_line)
        )
        for column, widget in enumerate(
            (material, quantity_box, unit_box, rate_box, amount, remove)
        ):
            self.line_table.setCellWidget(row, column, widget)
        self.line_rows.append(line)
        quantity_box.valueChanged.connect(self.update_total)
        rate_box.valueChanged.connect(self.update_total)
        self.update_total()

    def remove_line(self, line):
        row = next(
            (index for index, current in enumerate(self.line_rows) if current is line),
            None,
        )
        if row is None:
            return
        self.line_rows.pop(row)
        self.line_table.removeRow(row)
        self.update_total()

    def update_total(self):
        total = Decimal("0.00")
        for line in self.line_rows:
            amount = (
                Decimal(str(line["quantity"].value()))
                * Decimal(str(line["rate"].value()))
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line["amount"].setText(f"PKR {amount:,.2f}")
            total += amount
        self.total.setText(f"Quotation total: PKR {total:,.2f}")

    def save_quotation(self):
        if not self.selected_query:
            return
        items = [
            {
                "material_name": line["material"].text(),
                "quantity": line["quantity"].value(),
                "unit": line["unit"].text(),
                "rate": line["rate"].value(),
            }
            for line in self.line_rows
        ]
        query_id = self.selected_query["id"]
        try:
            quotations.save_quotation(query_id, self.notes.toPlainText(), items)
        except Exception as e:
            QMessageBox.warning(self, "Could not save quotation", str(e))
            return
        QMessageBox.information(
            self, "Quotation sent", "The quotation is now available to the customer."
        )
        self.refresh()
