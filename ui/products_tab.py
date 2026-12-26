"""Product / stock table. Admin gets an 'Add product' form, customers see read-only."""
import re
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
                               QPushButton, QGroupBox, QFormLayout, QLineEdit,
                               QComboBox, QDoubleSpinBox, QSpinBox, QMessageBox, QAbstractItemView,
                               QLabel,
                               QDialog, QDialogButtonBox, QStackedWidget, QScrollArea)
from PySide6.QtCore import Qt
from core import stock
from core.product_dimensions import (
    LINEAR_UNITS, TYPES, convert_linear_dimension,
)
from ui.resizable_table import ResizableTableWidget

COLUMNS = [("id", "ID"), ("name", "Name"), ("category", "Category"), ("size_label", "Size"),
           ("grade", "Grade"), ("price_per_kg", "Price / kg"), ("stock_pieces", "Pieces"),
           ("stock_kg", "Stock (kg)"), ("low_stock_kg", "Low stock limit (kg)")]
CUSTOMER_COLUMNS = [
    ("name", "Product"),
    ("grade", "Grade"),
    ("price_per_kg", "Price / kg"),
]

from ui.steel_art import tooltip


def _add_dimension_field(form, param, label, unit, inputs, unit_boxes,
                         current_units, unit_changed):
    box = QDoubleSpinBox()
    box.setRange(0, 1_000_000)
    box.setDecimals(6)
    field = QWidget()
    field_layout = QHBoxLayout(field)
    field_layout.setContentsMargins(0, 0, 0, 0)
    field_layout.addWidget(box)
    if unit in LINEAR_UNITS:
        unit_box = QComboBox()
        for unit_option in LINEAR_UNITS:
            unit_box.addItem(unit_option, unit_option)
        unit_box.setCurrentIndex(unit_box.findData(unit))
        unit_boxes[param] = unit_box
        current_units[param] = unit
        unit_box.currentIndexChanged.connect(
            lambda _, field_param=param: unit_changed(field_param)
        )
        field_layout.addWidget(unit_box)
    else:
        box.setSuffix(f" {unit}")
    inputs[param] = box
    form.addRow(label, field)


def _update_dimension_unit(param, inputs, unit_boxes, current_units):
    new_unit = unit_boxes[param].currentData()
    old_unit = current_units[param]
    converted_value = convert_linear_dimension(
        inputs[param].value(), old_unit, new_unit
    )
    inputs[param].setMaximum(max(inputs[param].maximum(), converted_value))
    inputs[param].setValue(converted_value)
    current_units[param] = new_unit


def _dimension_unit_pattern(unit):
    units = "|".join(re.escape(item) for item in LINEAR_UNITS)
    pattern = f"(?:{units})" if unit in LINEAR_UNITS else re.escape(unit)
    return pattern


class ProductEditorDialog(QDialog):
    def __init__(self, product, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit product")
        self.name = QLineEdit(product["name"])
        self.category = QComboBox()
        self.category.addItems(stock.CATEGORIES)
        self.category.setCurrentText(product["category"])
        self.original_category = product["category"]
        self.original_size = product.get("size_label") or ""
        self.dimension_inputs = {}
        self.dimension_unit_boxes = {}
        self.current_dimension_units = {}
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

        self.low_limit = QDoubleSpinBox()
        self.low_limit.setRange(0, 100_000_000)
        self.low_limit.setDecimals(3)
        self.low_limit.setValue(float(product.get("low_stock_kg", 2000)))

        form = QFormLayout(self)
        form.setContentsMargins(20, 20, 20, 20)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.dimensions_widget = QWidget()
        self.dimensions_form = QFormLayout(self.dimensions_widget)
        self.dimensions_form.setContentsMargins(0, 0, 0, 0)
        for label, widget in [
            ("Name", self.name), ("Category", self.category),
            ("Dimensions", self.dimensions_widget), ("Grade", self.grade), ("Price per kg", self.price),
            ("Pieces in stock", self.pieces), ("Stock (kg)", self.kg),
            ("Low stock limit (kg)", self.low_limit),
        ]:
            form.addRow(label, widget)
        self.category.currentTextChanged.connect(self.build_dimension_fields)
        self.build_dimension_fields(self.category.currentText())
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return (
            self.name.text(), self.category.currentText(), self.dimension_size_label(), self.grade.text(),
            self.price.value(), self.pieces.value(), self.kg.value(),
            self.low_limit.value(),
        )

    def build_dimension_fields(self, category):
        while self.dimensions_form.rowCount():
            self.dimensions_form.removeRow(0)
        self.dimension_inputs = {}
        self.dimension_unit_boxes = {}
        self.current_dimension_units = {}
        for key, label, unit in TYPES[category][1]:
            _add_dimension_field(
                self.dimensions_form, key, label, unit, self.dimension_inputs,
                self.dimension_unit_boxes, self.current_dimension_units,
                self.update_dimension_unit,
            )
        if category == self.original_category:
            self._load_dimension_values(self.original_size)

    def update_dimension_unit(self, param):
        _update_dimension_unit(
            param, self.dimension_inputs, self.dimension_unit_boxes,
            self.current_dimension_units,
        )

    def _load_dimension_values(self, size_label):
        for key, label, unit in TYPES[self.original_category][1]:
            match = re.search(
                rf"{re.escape(label)}:\s*([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?)\s*"
                rf"({_dimension_unit_pattern(unit)})\b",
                size_label,
            )
            if match:
                value = float(match.group(1))
                stored_unit = match.group(2)
                if key in self.dimension_unit_boxes:
                    unit_box = self.dimension_unit_boxes[key]
                    unit_box.setCurrentIndex(unit_box.findData(stored_unit))
                else:
                    self.dimension_inputs[key].setSuffix(f" {stored_unit}")
                self.dimension_inputs[key].setValue(value)

    def dimension_size_label(self):
        fields = TYPES[self.category.currentText()][1]
        values = [(key, label, self.current_dimension_units.get(key, unit),
                   self.dimension_inputs[key].value())
                  for key, label, unit in fields]
        populated = [value > 0 for _, _, _, value in values]
        if not any(populated):
            if self.category.currentText() == self.original_category and self.original_size:
                return self.original_size
            raise ValueError("Enter all dimensions for the selected category.")
        if not all(populated):
            raise ValueError("Enter all dimensions for the selected category.")
        return "; ".join(
            f"{label}: {value:g} {unit}" for _, label, unit, value in values
        )


class ProductsTab(QWidget):
    def __init__(self, can_edit=False):
        super().__init__()
        self.can_edit = can_edit
        columns = COLUMNS if can_edit else CUSTOMER_COLUMNS
        self.products = []
        self.table = ResizableTableWidget(0, len(columns))
        self.table.setHorizontalHeaderLabels([column[1] for column in columns])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setMinimumHeight(220)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)

        stock_page = QWidget()
        stock_layout = QVBoxLayout(stock_page)
        stock_layout.setContentsMargins(0, 0, 0, 0)
        stock_layout.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addStretch()
        if can_edit:
            add_product = QPushButton("Add product")
            add_product.clicked.connect(self.show_add_page)
            bar.addWidget(add_product)
            edit = QPushButton("Edit selected")
            edit.clicked.connect(self.edit_selected)
            bar.addWidget(edit)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        bar.addWidget(refresh)
        stock_layout.addLayout(bar)
        stock_layout.addWidget(self.table, 1)
        self.pages.addWidget(stock_page)

        if can_edit:
            self.add_form = self.build_add_form()
            add_page = QWidget()
            add_layout = QVBoxLayout(add_page)
            add_layout.setContentsMargins(0, 0, 0, 0)
            add_layout.setSpacing(12)

            page_header = QHBoxLayout()
            page_titles = QVBoxLayout()
            page_titles.setSpacing(3)
            page_title = QLabel("Add stock product")
            page_title.setObjectName("sectionTitle")
            page_description = QLabel(
                "Opening stock creates an inward receipt; supplier, heat number, and "
                "purchase rate are required."
            )
            page_description.setObjectName("mutedText")
            page_titles.addWidget(page_title)
            page_titles.addWidget(page_description)
            page_header.addLayout(page_titles)
            page_header.addStretch()
            back = QPushButton("Back to stock")
            back.clicked.connect(self.show_stock_page)
            page_header.addWidget(back)
            add_layout.addLayout(page_header)

            form_scroll = QScrollArea()
            form_scroll.setWidgetResizable(True)
            form_scroll.setFrameShape(QScrollArea.NoFrame)
            form_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            form_scroll.setWidget(self.add_form)
            add_layout.addWidget(form_scroll, 1)
            self.pages.addWidget(add_page)
        self.refresh()

    def show_add_page(self):
        self.pages.setCurrentIndex(1)

    def show_stock_page(self):
        self.pages.setCurrentIndex(0)

    def build_add_form(self):
        box = QGroupBox("Add product")
        form = QFormLayout(box)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.f_name = QLineEdit()
        self.f_cat = QComboBox()
        self.f_cat.addItems(stock.CATEGORIES)
        self.f_dimension_inputs = {}
        self.f_dimension_unit_boxes = {}
        self.f_current_dimension_units = {}
        self.f_dimensions_widget = QWidget()
        self.f_dimensions_form = QFormLayout(self.f_dimensions_widget)
        self.f_dimensions_form.setContentsMargins(0, 0, 0, 0)
        self.f_grade = QLineEdit()
        self.f_price = QDoubleSpinBox()
        self.f_price.setRange(0, 10_000_000)
        self.f_supplier = QLineEdit()
        self.f_supplier.setPlaceholderText("Supplier name")
        self.f_heat = QLineEdit()
        self.f_heat.setPlaceholderText("Heat number")
        self.f_purchase_rate = QDoubleSpinBox()
        self.f_purchase_rate.setRange(0, 10_000_000)
        self.f_purchase_rate.setDecimals(2)
        self.f_purchase_rate.setSuffix(" Rs/kg")
        self.f_pieces = QSpinBox()
        self.f_pieces.setRange(0, 10_000_000)
        self.f_kg = QDoubleSpinBox()
        self.f_kg.setRange(0, 100_000_000)
        self.f_kg.setDecimals(3)
        for label, w in [("Name", self.f_name), ("Category", self.f_cat),
                         ("Dimensions", self.f_dimensions_widget),
                         ("Grade", self.f_grade), ("Price per kg", self.f_price),
                         ("Pieces in stock", self.f_pieces), ("Stock (kg)", self.f_kg),
                         ("Inward supplier (required)", self.f_supplier),
                         ("Heat number (required)", self.f_heat),
                         ("Purchase rate (required)", self.f_purchase_rate)]:
            form.addRow(label, w)
        self.f_cat.currentTextChanged.connect(self.build_add_dimension_fields)
        self.build_add_dimension_fields(self.f_cat.currentText())
        add = QPushButton("Add product")
        add.clicked.connect(self.add_product)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.show_stock_page)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(cancel)
        actions.addWidget(add)
        form.addRow(actions)
        return box

    def build_add_dimension_fields(self, category):
        while self.f_dimensions_form.rowCount():
            self.f_dimensions_form.removeRow(0)
        self.f_dimension_inputs = {}
        self.f_dimension_unit_boxes = {}
        self.f_current_dimension_units = {}
        for key, label, unit in TYPES[category][1]:
            _add_dimension_field(
                self.f_dimensions_form, key, label, unit, self.f_dimension_inputs,
                self.f_dimension_unit_boxes, self.f_current_dimension_units,
                self.update_add_dimension_unit,
            )

    def update_add_dimension_unit(self, param):
        _update_dimension_unit(
            param, self.f_dimension_inputs, self.f_dimension_unit_boxes,
            self.f_current_dimension_units,
        )

    def add_dimension_size_label(self):
        fields = TYPES[self.f_cat.currentText()][1]
        values = [(key, label, self.f_current_dimension_units.get(key, unit),
                   self.f_dimension_inputs[key].value())
                  for key, label, unit in fields]
        if not all(value > 0 for _, _, _, value in values):
            raise ValueError("Enter all dimensions for the selected category.")
        return "; ".join(
            f"{label}: {value:g} {unit}" for _, label, unit, value in values
        )

    def refresh(self):
        try:
            rows = self.products = stock.list_products()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Could not load products:\n{e}")
            return
        self.table.setRowCount(len(rows))
        for r, p in enumerate(rows):
            for c, (key, _) in enumerate(
                COLUMNS if self.can_edit else CUSTOMER_COLUMNS
            ):
                value = p.get(key)
                item = QTableWidgetItem("" if value is None else str(value))
                if key in ("price_per_kg", "stock_pieces", "stock_kg", "low_stock_kg"):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if COLUMNS[c][0] == "name":
                    item.setToolTip(tooltip(item.text()))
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
            stock.add_product(self.f_name.text(), self.f_cat.currentText(), self.add_dimension_size_label(),
                              self.f_grade.text(), self.f_price.value(),
                              self.f_pieces.value(), self.f_kg.value(),
                              self.f_supplier.text(), self.f_heat.text(),
                              self.f_purchase_rate.value())
        except Exception as e:
            QMessageBox.warning(self, "Could not add product", str(e))
            return
        self.f_name.clear()
        for field in self.f_dimension_inputs.values():
            field.setValue(0)
        self.f_grade.clear()
        self.f_supplier.clear()
        self.f_heat.clear()
        self.f_purchase_rate.setValue(0)
        self.refresh()
        self.show_stock_page()
