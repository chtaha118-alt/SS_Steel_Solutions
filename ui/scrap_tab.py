from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTabWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from PySide6.QtCore import Qt

from core import scrap, stock
from ui.resizable_table import ResizableTableWidget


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


def _fill(table, rows):
    table.setRowCount(len(rows))
    for r, values in enumerate(rows):
        for c, value in enumerate(values):
            table.setItem(r, c, QTableWidgetItem(str(value)))


class ScrapTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user

        self.summary = QLabel()
        self.summary.setStyleSheet("font-size: 15px; font-weight: bold;")

        # --- add scrap ---
        add_box = QGroupBox("Add scrap")
        self.add_product = QComboBox()
        self.add_weight = _spin()
        self.add_value = _spin(2)
        self.add_note = QLineEdit()
        add_btn = QPushButton("Add scrap")
        add_btn.clicked.connect(self.add_scrap)
        add_form = QFormLayout(add_box)
        add_form.addRow("Product", self.add_product)
        add_form.addRow("Weight (kg)", self.add_weight)
        add_form.addRow("Value (PKR, optional)", self.add_value)
        add_form.addRow("Note", self.add_note)
        add_form.addRow(add_btn)

        forms = QHBoxLayout()
        forms.addWidget(add_box)

        self.entries = _table([
            "ID", "Product", "Weight (kg)", "Available (kg)", "Value (PKR)", "Note", "Date & time",
        ])
        self.entries.itemSelectionChanged.connect(self.entry_selected)
        self.selected_entry_label = QLabel("Select a scrap entry to sell.")
        self.sell_btn = QPushButton("Sell scrap")
        self.sell_btn.setEnabled(False)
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
        tabs = QTabWidget()
        tabs.addTab(entries_tab, "Scrap entries")
        tabs.addTab(self.sales, "Scrap sales")

        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        top = QHBoxLayout()
        top.addWidget(self.summary)
        top.addStretch()
        top.addWidget(refresh)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addLayout(top)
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
             str(e.get("created_at") or "").replace("T", " ")[:19]] for e in entries])
        for row, entry in enumerate(entries):
            self.entries.item(row, 0).setData(Qt.UserRole, entry.get("product_id"))
            self.entries.item(row, 0).setData(Qt.UserRole + 1, entry["id"])
        _fill(self.sales, [
            [x["id"], x["party_name"], f"{float(x['weight_kg']):,.3f}",
             f"{float(x['rate_per_kg']):,.2f}", f"{float(x['total']):,.2f}",
             str(x["created_at"])[:16]] for x in sales])
        self.selected_entry_label.setText("Select a scrap entry to sell.")
        self.sell_btn.setEnabled(False)

    def entry_selected(self):
        row = self.entries.currentRow()
        selected = 0 <= row < self.entries.rowCount()
        self.sell_btn.setEnabled(False)
        if not selected:
            self.selected_entry_label.setText("Select a scrap entry to sell.")
            return

        available = float(self.entries.item(row, 3).text().replace(",", ""))
        name = self.entries.item(row, 1).text()
        self.selected_entry_label.setText(
            f"Selected: {name} | Available: {available:,.3f} kg")
        self.sell_btn.setEnabled(available > 0)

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
        party = QLineEdit()
        weight = _spin()
        weight.setMaximum(available)
        rate = _spin(2)
        note = QLineEdit()
        total = QLabel("Total: PKR 0.00")

        def update_total():
            total.setText(f"Total: PKR {weight.value() * rate.value():,.2f}")

        weight.valueChanged.connect(update_total)
        rate.valueChanged.connect(update_total)
        form = QFormLayout(dialog)
        form.addRow("Product", QLabel(product_name))
        form.addRow("Available (kg)", QLabel(f"{available:,.3f}"))
        form.addRow("Party name", party)
        form.addRow("Weight (kg)", weight)
        form.addRow("Rate per kg (PKR)", rate)
        form.addRow("Note", note)
        form.addRow(total)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Record sale")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.Accepted:
            return

        try:
            scrap.sell_scrap(product_id, party.text(), weight.value(),
                             rate.value(), note.text(), scrap_id=scrap_id)
        except Exception as e:
            QMessageBox.warning(self, "Could not sell scrap", str(e))
            return
        self.refresh()
