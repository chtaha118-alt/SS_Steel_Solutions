from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QLineEdit, QSpinBox, QDoubleSpinBox, QTableWidgetItem, QFileDialog, QMessageBox,
    QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QFrame,
    QHeaderView)
from core import inward, ledger
from core.stock import list_products
from reports.excel_export import export
from ui.animations import animate
from ui.resizable_table import ResizableTableWidget
from ui.theme import COLORS, SPACING, set_button_variant
from ui.table_helpers import format_timestamp, numeric_item

def table(headers):
    t = ResizableTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(ResizableTableWidget.NoEditTriggers)
    return t

def fill(t, data):
    t.setRowCount(len(data))
    for r, row in enumerate(data):
        for c, v in enumerate(row):
            display = f"{v:,.2f}" if isinstance(v, float) else str(v)
            item = numeric_item(display) if isinstance(v, (int, float)) else QTableWidgetItem(display)
            t.setItem(r, c, item)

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

INWARD = [
    "Received date", "Product", "Supplier", "Heat no.",
    "Pieces received", "Weight received (kg)", "Purchase rate / kg (PKR)",
]
LEDGER = ["Customer", "Billed (PKR)", "Paid (PKR)", "Balance (PKR)"]

class InwardEditorDialog(QDialog):
    def __init__(self, record, products, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit inward stock record")
        self.resize(520, 560)
        self.product = QComboBox()
        for product in products:
            self.product.addItem(product["name"], product["id"])
        self.product.setCurrentIndex(self.product.findData(record["product_id"]))
        self.supplier = QLineEdit(record["supplier"] or "")
        self.supplier.setPlaceholderText("Supplier name")
        self.heat = QLineEdit(record["heat_number"] or "")
        self.heat.setPlaceholderText("Heat / batch number")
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
        self.purchase_rate.setSuffix(" PKR/kg")
        self.purchase_rate.setValue(float(record.get("purchase_rate") or 0))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        receipt_group = QGroupBox("Supplier receipt")
        receipt_form = QFormLayout(receipt_group)
        receipt_form.setHorizontalSpacing(SPACING["md"])
        receipt_form.setVerticalSpacing(SPACING["sm"])
        receipt_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        receipt_form.addRow("Product *", self.product)
        receipt_form.addRow("Supplier *", self.supplier)
        receipt_form.addRow("Heat number *", self.heat)

        quantities_group = QGroupBox("Received quantities and cost")
        quantities_form = QFormLayout(quantities_group)
        quantities_form.setHorizontalSpacing(SPACING["md"])
        quantities_form.setVerticalSpacing(SPACING["sm"])
        quantities_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        quantities_form.addRow("Pieces received *", self.pieces)
        quantities_form.addRow("Weight received (kg) *", self.kg)
        quantities_form.addRow("Purchase rate *", self.purchase_rate)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        set_button_variant(buttons.button(QDialogButtonBox.Save), "primary")
        set_button_variant(buttons.button(QDialogButtonBox.Cancel), "tertiary")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(receipt_group)
        layout.addWidget(quantities_group)
        layout.addWidget(buttons)

    def values(self):
        return (
            self.product.currentData(), self.supplier.text(), self.heat.text(),
            self.pieces.value(), self.kg.value(), self.purchase_rate.value(),
        )


class InwardTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["md"])
        self.records = []
        heading = QLabel("Inward stock")
        heading.setObjectName("sectionTitle")
        actions = QHBoxLayout()
        actions.addWidget(heading)
        actions.addStretch()
        self.receipt_count = QLabel("Loading receipts...")
        self.receipt_count.setObjectName("mutedText")
        actions.addWidget(self.receipt_count)
        edit = QPushButton("Edit selected")
        set_button_variant(edit, "secondary")
        edit.clicked.connect(self.edit_selected)
        actions.addWidget(edit)
        refresh = QPushButton("Refresh")
        set_button_variant(refresh, "tertiary")
        refresh.clicked.connect(lambda: guard(self, self.load))
        actions.addWidget(refresh)
        lay.addLayout(actions)
        description = QLabel(
            "Supplier receipt quantities are shown here; current on-hand balances are in Stock."
        )
        description.setObjectName("mutedText")
        lay.addWidget(description)
        self.table = table(INWARD)
        for column, width in enumerate((115, 150, 135, 100, 105, 145, 155)):
            self.table.setColumnWidth(column, width)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        lay.addWidget(self.table)

    def showEvent(self, e):
        super().showEvent(e)
        guard(self, self.load)

    def load(self):
        self.records = inward.list_inward()
        self.receipt_count.setText(f"{len(self.records)} supplier receipt(s)")
        fill(self.table, inward_rows(self.records))
        for row, record in enumerate(self.records):
            self.table.item(row, 0).setText(format_timestamp(record["received_at"]))
            self.table.item(row, 4).setText(f"{int(record['pieces']):,}")
            self.table.item(row, 5).setText(f"{float(record['weight_kg']):,.3f}")
            self.table.item(row, 6).setText(
                f"{float(record.get('purchase_rate') or 0):,.2f}"
            )
            for column in (0, 1, 2, 3):
                self.table.item(row, column).setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            for column in (4, 5, 6):
                self.table.item(row, column).setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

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
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["md"])
        heading = QLabel("Customer ledger")
        heading.setObjectName("sectionTitle")
        description = QLabel("Billed amounts, confirmed payments and outstanding balances.")
        description.setObjectName("mutedText")
        lay.addWidget(heading)
        lay.addWidget(description)
        self.table = table(LEDGER)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        for column, width in enumerate((260, 160, 160, 180)):
            self.table.setColumnWidth(column, width)
        lay.addWidget(self.table)

    def showEvent(self, e):
        super().showEvent(e)
        guard(self, lambda: fill(self.table, ledger.ledger()))

class SalesChart(QWidget):
    def __init__(self):
        super().__init__(minimumHeight=280)
        self.data, self.grow = [], 0.0
        self.load_error = None

    def showEvent(self, e):
        super().showEvent(e)
        try:
            self.data = ledger.week_sales()
            self.load_error = None
        except Exception as error:
            self.data = []
            self.load_error = str(error)
        animate(self, 1, self.step)

    def step(self, v):
        self.grow = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        title_font = QFont("Bahnschrift", 11)
        title_font.setWeight(QFont.DemiBold)
        p.setFont(title_font)
        p.setPen(QColor(COLORS["text"]))
        p.drawText(QRectF(20, 12, self.width() - 40, 24), Qt.AlignLeft, "Weekly billed sales (PKR)")
        if self.load_error:
            p.setPen(QColor(COLORS["danger"]))
            p.drawText(
                QRectF(24, 44, self.width() - 48, self.height() - 64),
                Qt.AlignCenter | Qt.TextWordWrap,
                f"Could not load weekly sales: {self.load_error}",
            )
            p.end()
            return
        top = max((value for _, value in self.data), default=0)
        if not self.data or top <= 0:
            p.setPen(QColor(COLORS["secondary_text"]))
            p.drawText(
                QRectF(24, 44, self.width() - 48, self.height() - 64),
                Qt.AlignCenter,
                "No billed sales were recorded in the last seven days.",
            )
            p.end()
            return

        left, right, top_edge, bottom = 84, self.width() - 24, 48, self.height() - 34
        chart_height = max(bottom - top_edge, 1)
        chart_width = max(right - left, 1)
        label_font = QFont("Segoe UI", 8)
        p.setFont(label_font)
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = bottom - chart_height * fraction
            p.setPen(QColor(COLORS["border"]))
            p.drawLine(left, int(y), right, int(y))
            p.setPen(QColor(COLORS["secondary_text"]))
            p.drawText(
                QRectF(0, y - 9, left - 12, 18),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{top * fraction:,.0f}",
            )

        slot_width = chart_width / len(self.data)
        for index, (day, amount) in enumerate(self.data):
            bar_height = amount / top * chart_height * self.grow
            x = left + index * slot_width + slot_width * 0.2
            width = slot_width * 0.6
            y = bottom - bar_height
            color = COLORS["orange"] if index == len(self.data) - 1 else COLORS["steel_blue"]
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(x, y, width, bar_height), 3, 3)
            p.setPen(QColor(COLORS["text"]))
            p.drawText(
                QRectF(left + index * slot_width, y - 19, slot_width, 17),
                Qt.AlignCenter,
                f"{amount:,.0f}",
            )
            p.setPen(QColor(COLORS["secondary_text"]))
            p.drawText(
                QRectF(left + index * slot_width, bottom + 6, slot_width, 20),
                Qt.AlignCenter,
                day,
            )
        p.end()

class ReportsTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["md"])
        heading = QLabel("Reports")
        heading.setObjectName("sectionTitle")
        description = QLabel(
            "Review the weekly sales trend or export operational records to Excel."
        )
        description.setObjectName("mutedText")
        lay.addWidget(heading)
        lay.addWidget(description)
        chart_panel = QFrame()
        chart_panel.setObjectName("dashboardChartPanel")
        chart_layout = QVBoxLayout(chart_panel)
        chart_layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        chart_layout.addWidget(SalesChart())
        lay.addWidget(chart_panel, 1)
        button = QPushButton("Export Excel report")
        set_button_variant(button, "primary")
        button.clicked.connect(self.save)
        lay.addWidget(button)

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save report", "steel_report.xlsx", "Excel (*.xlsx)")
        if path and guard(self, lambda: export(path, {
                "Stock": (["Product", "Pieces", "Weight kg"],
                          [(p["name"], p["stock_pieces"], float(p["stock_kg"])) for p in list_products()]),
                "INWARD STOCK": (INWARD, inward_rows()), "Ledger": (LEDGER, ledger.ledger())})):
            QMessageBox.information(self, "Report", "Report saved.")
