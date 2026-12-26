"""Admin inbox for customer material queries and quotations."""
from decimal import Decimal, ROUND_HALF_UP

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPlainTextEdit, QPushButton, QTableWidgetItem, QVBoxLayout,
    QWidget, QGroupBox, QSplitter,
)

from core import quotations
from ui.animations import connect_busy
from ui.resizable_table import ResizableTableWidget
from ui.theme import SPACING, set_button_variant
from ui.table_helpers import format_timestamp, status_item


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
        self.request_table.setMinimumHeight(130)
        self.request_table.itemSelectionChanged.connect(self.load_selected_query)

        self.request_details = QPlainTextEdit()
        self.request_details.setReadOnly(True)
        self.request_details.setMaximumHeight(78)

        self.line_table = ResizableTableWidget(0, 6)
        self.line_table.setHorizontalHeaderLabels(
            ["Material", "Quantity", "Unit", "Rate (PKR)", "Amount (PKR)", "Action"]
        )
        self.line_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.line_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.line_table.setMinimumHeight(155)
        line_rows_header = self.line_table.verticalHeader()
        line_rows_header.setVisible(False)
        line_rows_header.setDefaultSectionSize(44)
        line_rows_header.setMinimumSectionSize(44)
        line_header = self.line_table.horizontalHeader()
        line_header.setSectionResizeMode(QHeaderView.Interactive)
        line_header.setMinimumSectionSize(64)
        for column, width in enumerate((175, 100, 70, 120, 135, 85)):
            self.line_table.setColumnWidth(column, width)
        line_header.setStretchLastSection(False)
        self.line_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Optional notes for the customer")
        self.notes.setMaximumHeight(72)
        self.total = QLabel("Quotation total: PKR 0.00")
        self.total.setObjectName("moneyText")
        self.add_line_button = QPushButton("Add material")
        set_button_variant(self.add_line_button, "secondary")
        self.add_line_button.clicked.connect(lambda: self.add_line())
        self.save_button = QPushButton("Save and send quotation")
        set_button_variant(self.save_button, "primary")
        connect_busy(
            self.save_button, self.save_quotation, "Sending quotation..."
        )
        self.refresh_button = QPushButton("Refresh queries")
        set_button_variant(self.refresh_button, "tertiary")
        connect_busy(self.refresh_button, self.refresh, "Refreshing...")
        self.add_line_button.setEnabled(False)
        self.save_button.setEnabled(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        title_row = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(SPACING["xs"])
        heading = QLabel("Quotation desk")
        heading.setObjectName("sectionTitle")
        description = QLabel("Review material requests and prepare customer quotations.")
        description.setObjectName("mutedText")
        title_block.addWidget(heading)
        title_block.addWidget(description)
        title_row.addLayout(title_block)
        title_row.addStretch()
        self.request_count = QLabel("Loading requests...")
        self.request_count.setObjectName("mutedText")
        title_row.addWidget(self.request_count)
        title_row.addWidget(self.refresh_button)
        layout.addLayout(title_row)

        requests_group = QGroupBox("Customer requests")
        requests_layout = QVBoxLayout(requests_group)
        requests_layout.addWidget(self.request_table, 1)
        requests_layout.addWidget(QLabel("Request details"))
        requests_layout.addWidget(self.request_details)
        requests_group.setMinimumHeight(230)

        quotation_group = QGroupBox("Quotation materials")
        quotation_layout = QVBoxLayout(quotation_group)
        quotation_layout.addWidget(self.line_table, 1)
        notes_row = QHBoxLayout()
        notes_label = QLabel("Customer notes")
        notes_row.addWidget(notes_label)
        quotation_layout.addLayout(notes_row)
        quotation_layout.addWidget(self.notes)
        quotation_group.setMinimumHeight(255)

        actions = QHBoxLayout()
        actions.addWidget(self.add_line_button)
        actions.addStretch()
        actions.addWidget(self.total)
        actions.addWidget(self.save_button)
        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(requests_group)
        splitter.addWidget(quotation_group)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        splitter.setChildrenCollapsible(False)
        splitter.setSizes([230, 360])
        layout.addWidget(splitter, 1)
        layout.addLayout(actions)
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        selected_id = self.selected_query.get("id") if self.selected_query else None
        try:
            self.queries = quotations.list_admin_queries()
        except Exception as e:
            self.request_count.setText("Request list unavailable.")
            QMessageBox.warning(self, "Could not load material queries", str(e))
            return

        self.request_count.setText(f"{len(self.queries)} material request(s)")
        self.request_table.blockSignals(True)
        self.request_table.setRowCount(len(self.queries))
        for row_index, query in enumerate(self.queries):
            status = "Quotation ready" if query.get("quotation") else "Awaiting quotation"
            values = [
                f"Query #{query['id']}",
                query.get("customer_name") or "Customer",
                format_timestamp(query.get("created_at")),
                status,
            ]
            for column, value in enumerate(values):
                item = status_item(value) if column == 3 else QTableWidgetItem(str(value))
                if column == 2:
                    item.setTextAlignment(Qt.AlignCenter)
                self.request_table.setItem(row_index, column, item)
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
        material.setPlaceholderText("Material description")
        quantity_box = QDoubleSpinBox()
        quantity_box.setRange(0.001, 999_999_999.999)
        quantity_box.setDecimals(3)
        quantity_box.setValue(float(quantity))
        unit_box = QLineEdit(str(unit))
        unit_box.setMaximumWidth(100)
        unit_box.setPlaceholderText("Unit")
        rate_box = QDoubleSpinBox()
        rate_box.setRange(0, 1_000_000_000)
        rate_box.setDecimals(2)
        rate_box.setValue(float(rate))
        amount = QLabel("PKR 0.00")
        amount.setObjectName("moneyText")
        amount.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        remove = QPushButton("Remove")
        set_button_variant(remove, "danger")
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
