from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDoubleSpinBox, QFileDialog,
                               QHBoxLayout, QHeaderView, QInputDialog, QLabel, QMessageBox,
                               QPushButton, QSpinBox, QTabWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core import invoices
from reports.invoice_pdf import build_invoice_pdf


def _table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    return table


def _spin(decimals, maximum=1_000_000_000):
    box = QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setRange(0, maximum)
    return box


class InvoicesTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.items = []        # items of the invoice being built
        self.products = []
        self.customers = []
        self.saved = []        # rows shown in "All invoices"

        tabs = QTabWidget()
        tabs.addTab(self._build_new_tab(), "New invoice")
        tabs.addTab(self._build_list_tab(), "All invoices")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(tabs)

        self.load_lookups()
        self.refresh_list()

    # ---------- new invoice ----------
    def _build_new_tab(self):
        page = QWidget()
        self.customer_box = QComboBox()
        new_customer = QPushButton("New customer")
        new_customer.clicked.connect(self.new_customer)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Customer"))
        row1.addWidget(self.customer_box, 1)
        row1.addWidget(new_customer)

        self.product_box = QComboBox()
        self.product_box.currentIndexChanged.connect(self.product_changed)
        self.pieces = QSpinBox()
        self.pieces.setRange(0, 1_000_000)
        self.weight = _spin(3)
        self.rate = _spin(2)
        add_item = QPushButton("Add item")
        add_item.clicked.connect(self.add_item)
        row2 = QHBoxLayout()
        row2.addWidget(self.product_box, 2)
        for label, widget in (("Pieces", self.pieces), ("Weight kg", self.weight),
                              ("Rate/kg", self.rate)):
            row2.addWidget(QLabel(label))
            row2.addWidget(widget)
        row2.addWidget(add_item)

        self.items_table = _table(["Product", "Pieces", "Weight (kg)", "Rate", "Amount (PKR)"])
        remove = QPushButton("Remove selected item")
        remove.clicked.connect(self.remove_item)

        self.discount = _spin(2)
        self.discount.valueChanged.connect(self.update_totals)
        self.total_label = QLabel()
        self.total_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        create = QPushButton("Create invoice")
        create.clicked.connect(self.create_invoice)
        row3 = QHBoxLayout()
        row3.addWidget(remove)
        row3.addStretch()
        row3.addWidget(QLabel("Discount (PKR)"))
        row3.addWidget(self.discount)
        row3.addWidget(self.total_label)
        row3.addWidget(create)

        lay = QVBoxLayout(page)
        lay.addLayout(row1)
        lay.addLayout(row2)
        lay.addWidget(self.items_table)
        lay.addLayout(row3)
        self.update_totals()
        return page

    def load_lookups(self):
        try:
            self.customers = invoices.list_customers()
            self.products = invoices.list_products()
        except Exception as e:
            QMessageBox.warning(self, "Invoices", f"Could not load customers/products:\n{e}")
            return
        self.customer_box.clear()
        for c in self.customers:
            self.customer_box.addItem(f"{c['name']}  {c.get('phone') or ''}".strip(), c["id"])
        self.product_box.clear()
        for p in self.products:
            label = f"{p['name']} ({p.get('size_label') or '-'}) - {float(p['stock_kg']):,.1f} kg in stock"
            self.product_box.addItem(label, p["id"])

    def product_changed(self):
        index = self.product_box.currentIndex()
        if 0 <= index < len(self.products):
            self.rate.setValue(float(self.products[index]["price_per_kg"]))

    def new_customer(self):
        name, ok = QInputDialog.getText(self, "New customer", "Customer name:")
        if not ok:
            return
        phone, ok = QInputDialog.getText(self, "New customer", "Phone (optional):")
        if not ok:
            return
        try:
            new_id = invoices.add_customer(name, phone)
        except Exception as e:
            QMessageBox.warning(self, "Could not add customer", str(e))
            return
        self.load_lookups()
        index = self.customer_box.findData(new_id)
        if index >= 0:
            self.customer_box.setCurrentIndex(index)

    def add_item(self):
        index = self.product_box.currentIndex()
        if index < 0:
            return
        if self.weight.value() <= 0:
            QMessageBox.information(self, "Invoices", "Enter the weight in kg.")
            return
        product = self.products[index]
        self.items.append({
            "product_id": product["id"], "name": product["name"],
            "pieces": self.pieces.value(), "weight_kg": self.weight.value(),
            "rate": self.rate.value(),
        })
        self.pieces.setValue(0)
        self.weight.setValue(0)
        self.render_items()

    def remove_item(self):
        selected = self.items_table.selectionModel().selectedRows()
        if selected:
            del self.items[selected[0].row()]
            self.render_items()

    def subtotal(self):
        return sum(round(i["weight_kg"] * i["rate"], 2) for i in self.items)

    def render_items(self):
        self.items_table.setRowCount(len(self.items))
        for r, i in enumerate(self.items):
            values = [i["name"], i["pieces"], f"{i['weight_kg']:,.3f}", f"{i['rate']:,.2f}",
                      f"{i['weight_kg'] * i['rate']:,.2f}"]
            for c, v in enumerate(values):
                self.items_table.setItem(r, c, QTableWidgetItem(str(v)))
        self.update_totals()

    def update_totals(self):
        total = self.subtotal() - self.discount.value()
        self.total_label.setText(f"Total: PKR {total:,.2f}")

    def create_invoice(self):
        if self.customer_box.currentIndex() < 0:
            QMessageBox.information(self, "Invoices", "Select or add a customer first.")
            return
        if not self.items:
            QMessageBox.information(self, "Invoices", "Add at least one item.")
            return
        payload = [{"product_id": i["product_id"], "pieces": i["pieces"],
                    "weight_kg": i["weight_kg"], "rate": i["rate"]} for i in self.items]
        try:
            invoice_id = invoices.create_invoice(
                self.customer_box.currentData(), self.discount.value(), payload)
        except Exception as e:
            QMessageBox.warning(self, "Could not create invoice", str(e))
            return
        self.items = []
        self.discount.setValue(0)
        self.render_items()
        self.load_lookups()      # stock changed
        self.refresh_list()
        QMessageBox.information(self, "Invoices",
                                f"Invoice #{invoice_id} created. Stock updated.")

    # ---------- all invoices ----------
    def _build_list_tab(self):
        page = QWidget()
        self.list_table = _table(["Invoice #", "Customer", "Discount", "Total (PKR)", "Date"])
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_list)
        pdf = QPushButton("Save PDF")
        pdf.clicked.connect(self.save_pdf)
        row = QHBoxLayout()
        row.addWidget(refresh)
        row.addWidget(pdf)
        row.addStretch()
        lay = QVBoxLayout(page)
        lay.addLayout(row)
        lay.addWidget(self.list_table)
        return page

    def refresh_list(self):
        try:
            self.saved = invoices.list_invoices()
        except Exception as e:
            QMessageBox.warning(self, "Invoices", f"Could not load invoices:\n{e}")
            return
        self.list_table.setRowCount(len(self.saved))
        for r, inv in enumerate(self.saved):
            values = [inv["id"], (inv.get("customers") or {}).get("name", ""),
                      f"{float(inv['discount']):,.2f}", f"{float(inv['total']):,.2f}",
                      str(inv.get("created_at") or "")[:16]]
            for c, v in enumerate(values):
                self.list_table.setItem(r, c, QTableWidgetItem(str(v)))

    def save_pdf(self):
        selected = self.list_table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Invoices", "Select an invoice first.")
            return
        invoice_id = self.saved[selected[0].row()]["id"]
        path, _ = QFileDialog.getSaveFileName(
            self, "Save invoice", f"invoice_{invoice_id}.pdf", "PDF (*.pdf)")
        if not path:
            return
        try:
            build_invoice_pdf(invoices.get_invoice(invoice_id), path)
        except Exception as e:
            QMessageBox.warning(self, "Could not create PDF", str(e))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
