from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTabWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from PySide6.QtCore import Qt

from core import scrap, stock
from ui.animations import connect_busy, run_busy_action, set_action_enabled
from ui.resizable_table import ResizableTableWidget
from ui.theme import SPACING, set_button_variant
from ui.table_helpers import format_timestamp, numeric_item


def _spin(decimals=3, maximum=1_000_000_000):
    box = QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setRange(0, maximum)
    return box


def _table(headers):
    table = ResizableTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    return table


def _fill(table, rows, numeric_columns=()):
    table.setRowCount(len(rows))
    for r, values in enumerate(rows):
        for c, value in enumerate(values):
            item = numeric_item(value, emphasize=c in numeric_columns) if c in numeric_columns else QTableWidgetItem(str(value))
            table.setItem(r, c, item)


class ScrapTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user

        self.summary = QLabel()
        self.summary.setObjectName("dashboardSummary")

        add_box = QGroupBox("Add scrap")
        self.add_product = QComboBox()
        self.add_weight = _spin()
        self.add_weight.setSuffix(" kg")
        self.add_value = _spin(2)
        self.add_value.setSuffix(" PKR")
        self.add_note = QLineEdit()
        self.add_note.setPlaceholderText("Optional handling note")
        add_btn = QPushButton("Add scrap")
        set_button_variant(add_btn, "primary")
        connect_busy(add_btn, self.add_scrap, "Adding scrap...")
        add_form = QFormLayout(add_box)
        add_form.setHorizontalSpacing(SPACING["md"])
        add_form.setVerticalSpacing(SPACING["sm"])
        add_form.addRow("Product *", self.add_product)
        add_form.addRow("Weight (kg) *", self.add_weight)
        add_form.addRow("Estimated value (optional)", self.add_value)
        add_form.addRow("Note", self.add_note)
        add_form.addRow(add_btn)

        forms = QHBoxLayout()
        forms.addWidget(add_box)

        self.entries = _table([
            "ID", "Product", "Weight (kg)", "Available (kg)", "Value (PKR)", "Note", "Date & time",
        ])
        for column, width in enumerate((65, 145, 115, 125, 125, 150, 155)):
            self.entries.setColumnWidth(column, width)
        self.entries.itemSelectionChanged.connect(self.entry_selected)
        self.selected_entry_label = QLabel("Select a scrap entry to sell.")
        self.sell_btn = QPushButton("Sell scrap")
        set_button_variant(self.sell_btn, "primary")
        set_action_enabled(self.sell_btn, False)
        self.sell_btn.clicked.connect(self.sell_scrap)
        entries_header = QHBoxLayout()
        entries_header.addWidget(self.selected_entry_label)
        entries_header.addStretch()
        entries_header.addWidget(self.sell_btn)
        entries_tab = QWidget()
        entries_layout = QVBoxLayout(entries_tab)
        entries_layout.setContentsMargins(0, 0, 0, 0)
        entries_layout.addLayout(entries_header)
        entries_layout.addWidget(self.entries)
        self.sales = _table(["ID", "Party", "Weight (kg)", "Rate", "Total (PKR)", "Date"])
        for column, width in enumerate((65, 155, 120, 120, 140, 155)):
            self.sales.setColumnWidth(column, width)
        tabs = QTabWidget()
        tabs.addTab(entries_tab, "Scrap entries")
        tabs.addTab(self.sales, "Scrap sales")

        refresh = QPushButton("Refresh")
        set_button_variant(refresh, "tertiary")
        connect_busy(refresh, self.refresh, "Refreshing...")
        top = QHBoxLayout()
        title = QLabel("Scrap management")
        title.setObjectName("sectionTitle")
        top.addWidget(title)
        top.addStretch()
        top.addWidget(refresh)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        layout.addLayout(top)
        layout.addWidget(self.summary)
        layout.addLayout(forms)
        layout.addWidget(tabs)
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        try:
            s = scrap.stock()
            entries = scrap.list_scrap()
            sales = scrap.list_sales()
            products = stock.list_products()
        except Exception as e:
            QMessageBox.warning(self, "Scrap", f"Could not load scrap data:\n{e}")
            return
        self.add_product.clear()
        self.add_product.addItem("Select a product", None)
        for product in products:
            self.add_product.addItem(
                f"{product['name']} ({float(product.get('stock_kg') or 0):,.3f} kg in stock)",
                product["id"],
            )
        self.summary.setText(
            f"Collected: {s['collected']:,.3f} kg   |   Sold: {s['sold']:,.3f} kg   |   "
            f"Available: {s['available']:,.3f} kg")
        _fill(self.entries, [
            [e["id"], (e.get("products") or {}).get("name") or "Unassigned",
             f"{float(e['weight_kg']):,.3f}", f"{e['available_kg']:,.3f}",
             f"{float(e.get('value') or 0):,.2f}", e.get("note") or "",
             format_timestamp(e.get("created_at"), include_time=True)] for e in entries],
            numeric_columns=(0, 2, 3, 4))
        for row in range(self.entries.rowCount()):
            self.entries.item(row, 6).setTextAlignment(Qt.AlignCenter)
        for row, entry in enumerate(entries):
            self.entries.item(row, 0).setData(Qt.UserRole, entry.get("product_id"))
            self.entries.item(row, 0).setData(Qt.UserRole + 1, entry["id"])
        _fill(self.sales, [
            [x["id"], x["party_name"], f"{float(x['weight_kg']):,.3f}",
             f"{float(x['rate_per_kg']):,.2f}", f"{float(x['total']):,.2f}",
             format_timestamp(x.get("created_at"), include_time=True)] for x in sales],
            numeric_columns=(0, 2, 3, 4))
        for row in range(self.sales.rowCount()):
            self.sales.item(row, 5).setTextAlignment(Qt.AlignCenter)
        self.selected_entry_label.setText("Select a scrap entry to sell.")
        set_action_enabled(self.sell_btn, False)

    def entry_selected(self):
        row = self.entries.currentRow()
        selected = 0 <= row < self.entries.rowCount()
        set_action_enabled(self.sell_btn, False)
        if not selected:
            self.selected_entry_label.setText("Select a scrap entry to sell.")
            return

        available = float(self.entries.item(row, 3).text().replace(",", ""))
        name = self.entries.item(row, 1).text()
        self.selected_entry_label.setText(
            f"Selected: {name} | Available: {available:,.3f} kg")
        set_action_enabled(self.sell_btn, available > 0)

    def add_scrap(self):
        try:
            scrap.add_scrap(self.add_product.currentData(), self.add_weight.value(),
                            self.add_value.value(), self.add_note.text())
        except Exception as e:
            QMessageBox.warning(self, "Could not add scrap", str(e))
            return
        self.add_weight.setValue(0)
        self.add_value.setValue(0)
        self.add_note.clear()
        self.refresh()

    def sell_scrap(self):
        row = self.entries.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Could not sell scrap", "Select a scrap entry first.")
            return
        product_id = self.entries.item(row, 0).data(Qt.UserRole)
        scrap_id = self.entries.item(row, 0).data(Qt.UserRole + 1)
        product_name = self.entries.item(row, 1).text()
        available = float(self.entries.item(row, 3).text().replace(",", ""))
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Sell scrap - {product_name}")
        dialog.resize(480, 420)
        party = QLineEdit()
        party.setPlaceholderText("Buyer or party name")
        weight = _spin()
        weight.setMaximum(available)
        weight.setSuffix(" kg")
        rate = _spin(2)
        rate.setSuffix(" PKR/kg")
        note = QLineEdit()
        note.setPlaceholderText("Optional sale note")
        total = QLabel("Total: PKR 0.00")
        total.setObjectName("moneyText")

        def update_total():
            total.setText(f"Total: PKR {weight.value() * rate.value():,.2f}")

        weight.valueChanged.connect(update_total)
        rate.valueChanged.connect(update_total)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["lg"])
        layout.setSpacing(SPACING["md"])
        group = QGroupBox("Sale details")
        form = QFormLayout(group)
        form.setHorizontalSpacing(SPACING["md"])
        form.setVerticalSpacing(SPACING["sm"])
        form.addRow("Product", QLabel(product_name))
        form.addRow("Available to sell", QLabel(f"{available:,.3f} kg"))
        form.addRow("Party name *", party)
        form.addRow("Weight (kg)", weight)
        form.addRow("Rate per kg (PKR)", rate)
        form.addRow("Note", note)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Record sale")
        set_button_variant(buttons.button(QDialogButtonBox.Ok), "primary")
        set_button_variant(buttons.button(QDialogButtonBox.Cancel), "tertiary")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(group)
        layout.addWidget(total)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.Accepted:
            return

        def record_sale():
            try:
                scrap.sell_scrap(
                    product_id, party.text(), weight.value(),
                    rate.value(), note.text(), scrap_id=scrap_id,
                )
            except Exception as e:
                QMessageBox.warning(self, "Could not sell scrap", str(e))
                return
            self.refresh()

        run_busy_action(self.sell_btn, record_sale, "Recording sale...")
