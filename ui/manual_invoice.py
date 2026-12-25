"""Dialog for creating a manual (walk-in) invoice."""
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QSpinBox, QTableWidgetItem,
                               QVBoxLayout)

from core import invoices, stock
from ui.resizable_table import ResizableTableWidget


def _spin(decimals, maximum):
    box = QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setRange(0, maximum)
    return box


class ManualInvoiceDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New manual invoice")
        self.resize(720, 620)
        self.items = []
        self.invoice_id = None

        self.customer = QComboBox()
        self.customer.addItem("New walk-in customer", None)
        self.name, self.phone, self.address = QLineEdit(), QLineEdit(), QLineEdit()
        for row in invoices.list_customers():
            label = row["name"] or f"Customer #{row['id']}"
            if row.get("phone"):
                label += f" ({row['phone']})"
            self.customer.addItem(label, row["id"])
        self.customer.currentIndexChanged.connect(self.customer_changed)

        self.product = QComboBox()
        for product in stock.list_products():
            self.product.addItem(product["name"], product)
        self.pieces = QSpinBox()
        self.pieces.setRange(0, 10_000_000)
        self.pieces.setSpecialValueText("Auto")
        self.kg = _spin(3, 100_000_000)
        self.rate = _spin(2, 10_000_000)
        self.stock_note = QLabel()
        self.product.currentIndexChanged.connect(self.product_changed)
        add = QPushButton("Add item")
        add.clicked.connect(self.add_item)

        self.table = ResizableTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Product", "Pieces", "Weight (kg)", "Rate", "Amount (PKR)"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        remove = QPushButton("Remove selected item")
        remove.clicked.connect(self.remove_item)
        self.total_label = QLabel("Total: PKR 0.00")

        self.paid = _spin(2, 1_000_000_000_000)
        self.method = QComboBox()
        self.method.addItem("Cash", "cash")
        self.method.addItem("Bank transfer", "bank_transfer")

        customer_form = QFormLayout()
        customer_form.addRow("Customer", self.customer)
        customer_form.addRow("Name", self.name)
        customer_form.addRow("Phone", self.phone)
        customer_form.addRow("Address", self.address)
        item_form = QFormLayout()
        item_form.addRow("Product", self.product)
        item_form.addRow("", self.stock_note)
        item_form.addRow("Pieces", self.pieces)
        item_form.addRow("Weight (kg)", self.kg)
        item_form.addRow("Rate per kg (PKR)", self.rate)
        item_form.addRow(add)
        paid_row = QHBoxLayout()
        paid_row.addWidget(self.paid, 1)
        paid_row.addWidget(self.method)
        paid_form = QFormLayout()
        paid_form.addRow("Amount received now (PKR)", paid_row)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Create invoice")
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(customer_form)
        layout.addLayout(item_form)
        layout.addWidget(self.table)
        layout.addWidget(remove)
        layout.addWidget(self.total_label)
        layout.addLayout(paid_form)
        layout.addWidget(buttons)
        # Enter must not create the invoice by accident while typing.
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
            button.setDefault(False)
        self.product_changed()

    def customer_changed(self):
        is_new = self.customer.currentData() is None
        for field in (self.name, self.phone, self.address):
            field.setEnabled(is_new)

    def product_changed(self):
        product = self.product.currentData()
        if not product:
            self.stock_note.setText("No products")
            return
        self.rate.setValue(float(product["price_per_kg"]))
        self.stock_note.setText(
            f"In stock: {product['stock_pieces']} pieces, {float(product['stock_kg']):,.3f} kg")

    def add_item(self):
        product = self.product.currentData()
        if not product or self.kg.value() <= 0:
            QMessageBox.warning(self, "Manual invoice", "Choose a product and enter the weight.")
            return
        self.items.append({
            "product_id": product["id"], "name": product["name"],
            "pieces": self.pieces.value(), "weight_kg": round(self.kg.value(), 3),
            "rate": round(self.rate.value(), 2),
        })
        self.pieces.setValue(0)
        self.kg.setValue(0)
        self.refresh_items()

    def remove_item(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.items):
            self.items.pop(row)
            self.refresh_items()

    def total(self):
        return round(sum(round(i["weight_kg"] * i["rate"], 2) for i in self.items), 2)

    def refresh_items(self):
        self.table.setRowCount(len(self.items))
        for r, item in enumerate(self.items):
            values = [item["name"], item["pieces"] or "Auto", f"{item['weight_kg']:,.3f}",
                      f"{item['rate']:,.2f}", f"{item['weight_kg'] * item['rate']:,.2f}"]
            for c, value in enumerate(values):
                self.table.setItem(r, c, QTableWidgetItem(str(value)))
        self.total_label.setText(f"Total: PKR {self.total():,.2f}")

    def save(self):
        payload = [{key: item[key] for key in ("product_id", "pieces", "weight_kg", "rate")}
                   for item in self.items]
        try:
            self.invoice_id = invoices.create_counter_invoice(
                payload, self.customer.currentData(), self.name.text(), self.phone.text(),
                self.address.text(), round(self.paid.value(), 2), self.method.currentData(),
            )
        except Exception as e:
            QMessageBox.warning(self, "Could not create invoice", str(e))
            return
        self.accept()
