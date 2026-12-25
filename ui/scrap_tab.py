from PySide6.QtWidgets import (QAbstractItemView, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QTabWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from core import scrap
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
        self.add_weight = _spin()
        self.add_value = _spin(2)
        self.add_note = QLineEdit()
        add_btn = QPushButton("Add scrap")
        add_btn.clicked.connect(self.add_scrap)
        add_form = QFormLayout(add_box)
        add_form.addRow("Weight (kg)", self.add_weight)
        add_form.addRow("Value (PKR, optional)", self.add_value)
        add_form.addRow("Note", self.add_note)
        add_form.addRow(add_btn)

        # --- sell scrap ---
        sell_box = QGroupBox("Sell scrap")
        self.party = QLineEdit()
        self.sell_weight = _spin()
        self.sell_rate = _spin(2)
        self.sell_note = QLineEdit()
        self.sell_total = QLabel("Total: PKR 0.00")
        self.sell_weight.valueChanged.connect(self.update_total)
        self.sell_rate.valueChanged.connect(self.update_total)
        sell_btn = QPushButton("Sell scrap")
        sell_btn.clicked.connect(self.sell_scrap)
        sell_form = QFormLayout(sell_box)
        sell_form.addRow("Party name", self.party)
        sell_form.addRow("Weight (kg)", self.sell_weight)
        sell_form.addRow("Rate per kg (PKR)", self.sell_rate)
        sell_form.addRow("Note", self.sell_note)
        sell_form.addRow(self.sell_total)
        sell_form.addRow(sell_btn)

        forms = QHBoxLayout()
        forms.addWidget(add_box)
        forms.addWidget(sell_box)

        self.entries = _table(["ID", "Weight (kg)", "Value (PKR)", "Note", "Date"])
        self.sales = _table(["ID", "Party", "Weight (kg)", "Rate", "Total (PKR)", "Date"])
        tabs = QTabWidget()
        tabs.addTab(self.entries, "Scrap entries")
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

    def update_total(self):
        total = self.sell_weight.value() * self.sell_rate.value()
        self.sell_total.setText(f"Total: PKR {total:,.2f}")

    def refresh(self):
        try:
            s = scrap.stock()
            entries = scrap.list_scrap()
            sales = scrap.list_sales()
        except Exception as e:
            QMessageBox.warning(self, "Scrap", f"Could not load scrap data:\n{e}")
            return
        self.summary.setText(
            f"Collected: {s['collected']:,.3f} kg   |   Sold: {s['sold']:,.3f} kg   |   "
            f"Available: {s['available']:,.3f} kg")
        _fill(self.entries, [
            [e["id"], f"{float(e['weight_kg']):,.3f}", f"{float(e.get('value') or 0):,.2f}",
             e.get("note") or "", str(e.get("created_at") or "")[:16]] for e in entries])
        _fill(self.sales, [
            [x["id"], x["party_name"], f"{float(x['weight_kg']):,.3f}",
             f"{float(x['rate_per_kg']):,.2f}", f"{float(x['total']):,.2f}",
             str(x["created_at"])[:16]] for x in sales])

    def add_scrap(self):
        try:
            scrap.add_scrap(self.add_weight.value(), self.add_value.value(),
                            self.add_note.text())
        except Exception as e:
            QMessageBox.warning(self, "Could not add scrap", str(e))
            return
        self.add_weight.setValue(0)
        self.add_value.setValue(0)
        self.add_note.clear()
        self.refresh()

    def sell_scrap(self):
        try:
            scrap.sell_scrap(self.party.text(), self.sell_weight.value(),
                             self.sell_rate.value(), self.sell_note.text())
        except Exception as e:
            QMessageBox.warning(self, "Could not sell scrap", str(e))
            return
        self.party.clear()
        self.sell_weight.setValue(0)
        self.sell_rate.setValue(0)
        self.sell_note.clear()
        self.refresh()
