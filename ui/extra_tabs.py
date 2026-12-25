from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QLineEdit, QSpinBox, QDoubleSpinBox, QTableWidgetItem, QFileDialog, QMessageBox,
    QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout)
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

def inward_rows(records=None):
    if records is None:
        records = inward.list_inward()
    return [(r["received_at"][:10], (r["products"] or {}).get("name", ""), r["supplier"], r["heat_number"],
             r["pieces"], float(r["weight_kg"]), float(r.get("purchase_rate") or 0))
            for r in records]

INWARD = ["Date", "Product", "Supplier", "Heat no.", "Pieces", "Weight kg", "Purchase rate / kg"]
LEDGER = ["Customer", "Billed Rs", "Paid Rs", "Balance Rs"]

class InwardEditorDialog(QDialog):
    def __init__(self, record, products, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit inward stock record")
        self.product = QComboBox()
        for product in products:
            self.product.addItem(product["name"], product["id"])
        self.product.setCurrentIndex(self.product.findData(record["product_id"]))
        self.supplier = QLineEdit(record["supplier"] or "")
        self.heat = QLineEdit(record["heat_number"] or "")
        self.pieces = QSpinBox()
        self.pieces.setRange(1, 1_000_000)
        self.pieces.setValue(record["pieces"])
        self.kg = QDoubleSpinBox()
        self.kg.setRange(0.001, 10_000_000)
        self.kg.setDecimals(3)
        self.kg.setValue(float(record["weight_kg"]))
        self.purchase_rate = QDoubleSpinBox()
        self.purchase_rate.setRange(0.01, 10_000_000)
        self.purchase_rate.setDecimals(2)
        self.purchase_rate.setSuffix(" Rs/kg")
        self.purchase_rate.setValue(float(record.get("purchase_rate") or 0))

        form = QFormLayout(self)
        form.setContentsMargins(20, 20, 20, 20)
        for label, widget in [
            ("Product", self.product), ("Supplier", self.supplier),
            ("Heat number", self.heat), ("Pieces", self.pieces),
            ("Weight (kg)", self.kg), ("Purchase rate", self.purchase_rate),
        ]:
            form.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return (
            self.product.currentData(), self.supplier.text(), self.heat.text(),
            self.pieces.value(), self.kg.value(), self.purchase_rate.value(),
        )


class InwardTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.records = []
        actions = QHBoxLayout()
        actions.addStretch()
        edit = QPushButton("Edit selected")
        edit.clicked.connect(self.edit_selected)
        actions.addWidget(edit)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(lambda: guard(self, self.load))
        actions.addWidget(refresh)
        lay.addLayout(actions)
        self.table = table(INWARD)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        lay.addWidget(self.table)

    def showEvent(self, e):
        super().showEvent(e)
        guard(self, self.load)

    def load(self):
        self.records = inward.list_inward()
        fill(self.table, inward_rows(self.records))

    def edit_selected(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Edit inward stock", "Select a receipt first.")
            return
        record = self.records[selected[0].row()]
        try:
            dialog = InwardEditorDialog(record, list_products(), self)
            if dialog.exec() != QDialog.Accepted:
                return
            inward.update_receipt(record["id"], *dialog.values())
        except Exception as e:
            QMessageBox.warning(self, "Could not update inward record", str(e))
            return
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
