"""Dialog for creating a manual (walk-in) invoice."""
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QSpinBox, QTableWidgetItem,
                               QVBoxLayout, QGroupBox)

from core import invoices, stock
from ui.animations import connect_busy
from ui.resizable_table import ResizableTableWidget
from ui.theme import SPACING, set_button_variant
from ui.table_helpers import numeric_item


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
        self.name.setPlaceholderText("Customer name")
        self.phone.setPlaceholderText("Phone number")
        self.address.setPlaceholderText("Delivery address")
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
        self.rate.setSuffix(" PKR/kg")
        self.stock_note = QLabel()
        self.product.currentIndexChanged.connect(self.product_changed)
        add = QPushButton("Add item")
        set_button_variant(add, "secondary")
        add.clicked.connect(self.add_item)

        self.table = ResizableTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Product", "Pieces", "Weight (kg)", "Rate / kg (PKR)", "Amount (PKR)"]
        )
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        for column, width in enumerate((220, 72, 110, 125, 140)):
            self.table.setColumnWidth(column, width)
        remove = QPushButton("Remove selected item")
        set_button_variant(remove, "danger")
        remove.clicked.connect(self.remove_item)
        remove.setEnabled(False)
        self.table.itemSelectionChanged.connect(
            lambda: remove.setEnabled(self.table.currentRow() >= 0)
        )
        self.total_label = QLabel("Total: PKR 0.00")
        self.total_label.setObjectName("moneyText")

        self.paid = _spin(2, 1_000_000_000_000)
        self.paid.setSuffix(" PKR")
        self.method = QComboBox()
        self.method.addItem("Cash", "cash")
        self.method.addItem("Bank transfer", "bank_transfer")

        customer_group = QGroupBox("Customer")
        customer_form = QFormLayout(customer_group)
        customer_form.setHorizontalSpacing(SPACING["md"])
        customer_form.setVerticalSpacing(SPACING["sm"])
        customer_form.addRow("Customer", self.customer)
        customer_form.addRow("Name (walk-in)", self.name)
        customer_form.addRow("Phone", self.phone)
        customer_form.addRow("Address", self.address)

        items_group = QGroupBox("Invoice items")
        items_layout = QVBoxLayout(items_group)
        item_form = QFormLayout()
        item_form.setHorizontalSpacing(SPACING["md"])
        item_form.setVerticalSpacing(SPACING["sm"])
        item_form.addRow("Product *", self.product)
        item_form.addRow("", self.stock_note)
        item_form.addRow("Pieces", self.pieces)
        item_form.addRow("Weight (kg) *", self.kg)
        item_form.addRow("Rate per kg (PKR)", self.rate)
        item_form.addRow(add)
        items_layout.addLayout(item_form)
        items_layout.addWidget(self.table, 1)
        item_actions = QHBoxLayout()
        item_actions.addWidget(remove)
        item_actions.addStretch()
        item_actions.addWidget(self.total_label)
        items_layout.addLayout(item_actions)

        payment_group = QGroupBox("Payment received")
        paid_row = QHBoxLayout()
        paid_row.addWidget(self.paid, 1)
        paid_row.addWidget(self.method)
        paid_form = QFormLayout(payment_group)
        paid_form.setHorizontalSpacing(SPACING["md"])
        paid_form.setVerticalSpacing(SPACING["sm"])
        paid_form.addRow("Amount received now (PKR)", paid_row)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Create invoice")
        set_button_variant(buttons.button(QDialogButtonBox.Save), "primary")
        set_button_variant(buttons.button(QDialogButtonBox.Cancel), "tertiary")
        connect_busy(
            buttons.button(QDialogButtonBox.Save), self.save, "Creating invoice..."
        )
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["lg"])
        layout.setSpacing(SPACING["md"])
        layout.addWidget(customer_group)
        layout.addWidget(items_group, 1)
        layout.addWidget(payment_group)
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
                table_item = (
                    numeric_item(value, emphasize=c == 4)
                    if c in (1, 2, 3, 4) else
                    QTableWidgetItem(str(value))
                )
                self.table.setItem(r, c, table_item)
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
