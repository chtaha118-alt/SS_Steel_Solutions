"""Product / stock table. Admin gets an 'Add product' form, customers see read-only."""
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
                               QHeaderView, QPushButton, QGroupBox, QFormLayout, QLineEdit,
                               QComboBox, QDoubleSpinBox, QSpinBox, QMessageBox, QAbstractItemView,
                               QDialog, QDialogButtonBox)
from PySide6.QtCore import Qt
from core import stock

COLUMNS = [("id", "ID"), ("name", "Name"), ("category", "Category"), ("size_label", "Size"),
           ("grade", "Grade"), ("price_per_kg", "Price / kg"), ("stock_pieces", "Pieces"),
           ("stock_kg", "Stock (kg)")]


class ProductEditorDialog(QDialog):
    def __init__(self, product, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit product")
        self.name = QLineEdit(product["name"])
        self.category = QComboBox()
        self.category.addItems(stock.CATEGORIES)
        self.category.setCurrentText(product["category"])
        self.size = QLineEdit(product.get("size_label") or "")
        self.grade = QLineEdit(product.get("grade") or "")
        self.price = QDoubleSpinBox()
        self.price.setRange(0, 10_000_000)
        self.price.setDecimals(2)
        self.price.setValue(float(product["price_per_kg"]))
        self.pieces = QSpinBox()
        self.pieces.setRange(0, 10_000_000)
        self.pieces.setValue(int(product["stock_pieces"]))
        self.kg = QDoubleSpinBox()
        self.kg.setRange(0, 100_000_000)
        self.kg.setDecimals(3)
        self.kg.setValue(float(product["stock_kg"]))

        form = QFormLayout(self)
        form.setContentsMargins(20, 20, 20, 20)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        for label, widget in [
            ("Name", self.name), ("Category", self.category), ("Size", self.size),
            ("Grade", self.grade), ("Price per kg", self.price),
            ("Pieces in stock", self.pieces), ("Stock (kg)", self.kg),
        ]:
            form.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return (
            self.name.text(), self.category.currentText(), self.size.text(), self.grade.text(),
            self.price.value(), self.pieces.value(), self.kg.value(),
        )


class ProductsTab(QWidget):
    def __init__(self, can_edit=False):
        super().__init__()
        self.can_edit = can_edit
        self.products = []
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([c[1] for c in COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addStretch()
        if can_edit:
            edit = QPushButton("Edit selected")
            edit.clicked.connect(self.edit_selected)
            bar.addWidget(edit)
        bar.addWidget(refresh)
        layout.addLayout(bar)
        layout.addWidget(self.table)

        if can_edit:
            layout.addWidget(self.build_add_form())
        self.refresh()

    def build_add_form(self):
        box = QGroupBox("Add product")
        form = QFormLayout(box)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.f_name = QLineEdit()
        self.f_cat = QComboBox()
        self.f_cat.addItems(stock.CATEGORIES)
        self.f_size = QLineEdit()
        self.f_grade = QLineEdit()
        self.f_price = QDoubleSpinBox()
        self.f_price.setRange(0, 10_000_000)
        self.f_pieces = QSpinBox()
        self.f_pieces.setRange(0, 10_000_000)
        self.f_kg = QDoubleSpinBox()
        self.f_kg.setRange(0, 100_000_000)
        self.f_kg.setDecimals(3)
        for label, w in [("Name", self.f_name), ("Category", self.f_cat), ("Size", self.f_size),
                         ("Grade", self.f_grade), ("Price per kg", self.f_price),
                         ("Pieces in stock", self.f_pieces), ("Stock (kg)", self.f_kg)]:
            form.addRow(label, w)
        add = QPushButton("Add product")
        add.clicked.connect(self.add_product)
        form.addRow(add)
        return box

    def refresh(self):
        try:
            rows = self.products = stock.list_products()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Could not load products:\n{e}")
            return
        self.table.setRowCount(len(rows))
        for r, p in enumerate(rows):
            for c, (key, _) in enumerate(COLUMNS):
                value = p.get(key)
                item = QTableWidgetItem("" if value is None else str(value))
                if key in ("price_per_kg", "stock_pieces", "stock_kg"):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, item)

    def edit_selected(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Edit product", "Select a product first.")
            return
        product = self.products[selected[0].row()]
        dialog = ProductEditorDialog(product, self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            stock.update_product(product["id"], *dialog.values())
        except Exception as e:
            QMessageBox.warning(self, "Could not update product", str(e))
            return
        self.refresh()

    def add_product(self):
        try:
            stock.add_product(self.f_name.text(), self.f_cat.currentText(), self.f_size.text(),
                              self.f_grade.text(), self.f_price.value(),
                              self.f_pieces.value(), self.f_kg.value())
        except Exception as e:
            QMessageBox.warning(self, "Could not add product", str(e))
            return
        self.f_name.clear()
        self.f_size.clear()
        self.f_grade.clear()
        self.refresh()
