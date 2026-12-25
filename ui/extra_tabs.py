from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QLineEdit, QSpinBox, QDoubleSpinBox, QTableWidgetItem, QFileDialog, QMessageBox)
from core import inward, ledger
from core.stock import list_products
from reports.excel_export import export
from ui.animations import animate
from ui.resizable_table import ResizableTableWidget

def table(headers):
    t = ResizableTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(ResizableTableWidget.NoEditTriggers)
    return t

def fill(t, data):
    t.setRowCount(len(data))
    for r, row in enumerate(data):
        for c, v in enumerate(row):
            t.setItem(r, c, QTableWidgetItem(f"{v:,.2f}" if isinstance(v, float) else str(v)))

def guard(widget, action):
    try:
        action()
        return True
    except Exception as e:
        QMessageBox.warning(widget, "Error", str(e))
        return False

def inward_rows():
    return [(r["received_at"][:10], (r["products"] or {}).get("name", ""), r["supplier"], r["heat_number"],
             r["pieces"], float(r["weight_kg"]), float(r.get("purchase_rate") or 0))
            for r in inward.list_inward()]

INWARD = ["Date", "Product", "Supplier", "Heat no.", "Pieces", "Weight kg", "Purchase rate / kg"]
LEDGER = ["Customer", "Billed Rs", "Paid Rs", "Balance Rs"]

class InwardTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.product, self.supplier, self.heat = QComboBox(), QLineEdit(), QLineEdit()
        self.supplier.setPlaceholderText("Supplier")
        self.heat.setPlaceholderText("Heat number")
        self.pieces = QSpinBox(maximum=1000000, suffix=" pcs")
        self.kg = QDoubleSpinBox(maximum=10000000, suffix=" kg")
        self.purchase_rate = QDoubleSpinBox(maximum=10000000, suffix=" Rs/kg")
        self.purchase_rate.setDecimals(2)
        button = QPushButton("Record receipt")
        button.clicked.connect(self.save)
        row = QHBoxLayout()
        for w in (self.product, self.supplier, self.heat, self.pieces, self.kg,
                  self.purchase_rate, button):
            row.addWidget(w)
        lay.addLayout(row)
        self.table = table(INWARD)
        lay.addWidget(self.table)

    def showEvent(self, e):
        super().showEvent(e)
        guard(self, self.load)

    def load(self):
        self.product.clear()
        for p in list_products():
            self.product.addItem(p["name"], p["id"])
        fill(self.table, inward_rows())

    def save(self):
        if guard(self, lambda: inward.record_receipt(
                self.product.currentData(), self.supplier.text(), self.heat.text(),
                self.pieces.value(), self.kg.value(), self.purchase_rate.value())):
            self.pieces.setValue(0)
            self.kg.setValue(0)
            self.purchase_rate.setValue(0)
            guard(self, self.load)

class LedgerTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.table = table(LEDGER)
        lay.addWidget(self.table)

    def showEvent(self, e):
        super().showEvent(e)
        guard(self, lambda: fill(self.table, ledger.ledger()))

class SalesChart(QWidget):
    def __init__(self):
        super().__init__(minimumHeight=200)
        self.data, self.grow = [], 0.0

    def showEvent(self, e):
        super().showEvent(e)
        try:
            self.data = ledger.week_sales()
        except Exception:
            self.data = []
        animate(self, 1, self.step)

    def step(self, v):
        self.grow = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(QColor("#e8eaed"))
        p.drawText(0, 14, "Sales, last 7 days (Rs)")
        top = max((v for _, v in self.data), default=0) or 1
        w = self.width() / 7
        for i, (day, v) in enumerate(self.data):
            h = v / top * (self.height() - 70) * self.grow
            y = self.height() - 22 - h
            p.fillRect(QRectF(i * w + 12, y, w - 24, h), QColor("#ff7a1a" if i == 6 else "#5c6370"))
            p.drawText(QRectF(i * w, y - 18, w, 16), Qt.AlignCenter, f"{v:,.0f}")
            p.drawText(QRectF(i * w, self.height() - 18, w, 16), Qt.AlignCenter, day)

class ReportsTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(SalesChart(), 1)
        button = QPushButton("Export Excel report")
        button.clicked.connect(self.save)
        lay.addWidget(button)

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save report", "steel_report.xlsx", "Excel (*.xlsx)")
        if path and guard(self, lambda: export(path, {
                "Stock": (["Product", "Pieces", "Weight kg"],
                          [(p["name"], p["stock_pieces"], float(p["stock_kg"])) for p in list_products()]),
                "INWARD STOCK": (INWARD, inward_rows()), "Ledger": (LEDGER, ledger.ledger())})):
            QMessageBox.information(self, "Report", "Report saved.")
