"""Product / stock table. Admin gets an 'Add product' form, customers see read-only."""
import re
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
                               QPushButton, QGroupBox, QFormLayout, QLineEdit,
                               QComboBox, QDoubleSpinBox, QSpinBox, QMessageBox, QAbstractItemView,
                               QLabel,
                               QDialog, QDialogButtonBox, QStackedWidget, QScrollArea,
                               QHeaderView)
from PySide6.QtCore import Qt, Signal
from core import stock
from core.product_dimensions import (
    LINEAR_UNITS, TYPES, convert_linear_dimension,
)
from ui.resizable_table import ResizableTableWidget
from ui.theme import SPACING, set_button_variant
from ui.table_helpers import numeric_item
from ui.animations import connect_busy

COLUMNS = [("id", "ID"), ("name", "Name"), ("category", "Category"), ("size_label", "Size"),
           ("grade", "Grade"), ("price_per_kg", "Sale price / kg (PKR)"),
           ("stock_pieces", "Pieces"), ("stock_kg", "Stock (kg)"),
           ("low_stock_kg", "Low stock limit (kg)")]
CUSTOMER_COLUMNS = [
    ("name", "Product"),
    ("category", "Category"),
    ("size_label", "Size / specification"),
    ("grade", "Grade"),
    ("stock_pieces", "Pieces"),
    ("stock_kg", "Available (kg)"),
    ("price_per_kg", "Price / kg (PKR)"),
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
        self.resize(620, 660)
        self.name = QLineEdit(product["name"])
        self.name.setPlaceholderText("Product name")
        self.category = QComboBox()
        self.category.addItems(stock.CATEGORIES)
        self.category.setCurrentText(product["category"])
        self.original_category = product["category"]
        self.original_size = product.get("size_label") or ""
        self.dimension_inputs = {}
        self.dimension_unit_boxes = {}
        self.current_dimension_units = {}
        self.grade = QLineEdit(product.get("grade") or "")
        self.grade.setPlaceholderText("Optional grade or specification")
        self.price = QDoubleSpinBox()
        self.price.setRange(0, 10_000_000)
        self.price.setDecimals(2)
        self.price.setSuffix(" PKR/kg")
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

        outer = QVBoxLayout(self)
        outer.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["lg"])
        outer.setSpacing(SPACING["md"])
        details_group = QGroupBox("Product details")
        details_form = QFormLayout(details_group)
        details_form.setHorizontalSpacing(SPACING["md"])
        details_form.setVerticalSpacing(SPACING["sm"])
        details_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.dimensions_widget = QWidget()
        self.dimensions_form = QFormLayout(self.dimensions_widget)
        self.dimensions_form.setContentsMargins(0, 0, 0, 0)
        for label, widget in [
            ("Name", self.name), ("Category", self.category),
            ("Dimensions", self.dimensions_widget), ("Grade", self.grade),
        ]:
            details_form.addRow(label, widget)

        inventory_group = QGroupBox("Price and inventory")
        inventory_form = QFormLayout(inventory_group)
        inventory_form.setHorizontalSpacing(SPACING["md"])
        inventory_form.setVerticalSpacing(SPACING["sm"])
        inventory_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        inventory_form.addRow("Sale price / kg", self.price)
        inventory_form.addRow("Pieces in stock", self.pieces)
        inventory_form.addRow("Stock weight (kg)", self.kg)
        inventory_form.addRow("Low stock limit (kg)", self.low_limit)
        outer.addWidget(details_group)
        outer.addWidget(inventory_group)

        self.category.currentTextChanged.connect(self.build_dimension_fields)
        self.build_dimension_fields(self.category.currentText())
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        set_button_variant(buttons.button(QDialogButtonBox.Save), "primary")
        set_button_variant(buttons.button(QDialogButtonBox.Cancel), "tertiary")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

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
    add_to_cart_requested = Signal(object, float)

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
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        widths = (55, 105, 75, 130, 65, 100, 62, 85, 110) if can_edit else (
            125, 75, 125, 65, 55, 100, 100
        )
        for column, width in enumerate(widths):
            self.table.setColumnWidth(column, width)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)

        stock_page = QWidget()
        stock_layout = QVBoxLayout(stock_page)
        stock_layout.setContentsMargins(0, 0, 0, 0)
        stock_layout.setSpacing(SPACING["md"])
        bar = QHBoxLayout()
        bar.setSpacing(8)
        title_block = QVBoxLayout()
        title_block.setSpacing(SPACING["xs"])
        page_title = QLabel("Stock inventory")
        page_title.setObjectName("sectionTitle")
        page_description = QLabel(
            "Product specifications, sale pricing and current on-hand balances."
        )
        page_description.setObjectName("mutedText")
        page_description.setWordWrap(True)
        title_block.addWidget(page_title)
        title_block.addWidget(page_description)
        bar.addLayout(title_block)
        bar.addStretch()
        self.product_count = QLabel("Loading products...")
        self.product_count.setObjectName("mutedText")
        bar.addWidget(self.product_count)
        if can_edit:
            add_product = QPushButton("Add product")
            set_button_variant(add_product, "primary")
            add_product.clicked.connect(self.show_add_page)
            bar.addWidget(add_product)
            edit = QPushButton("Edit selected")
            set_button_variant(edit, "secondary")
            connect_busy(edit, self.edit_selected, "Opening editor...")
            bar.addWidget(edit)
        refresh = QPushButton("Refresh")
        set_button_variant(refresh, "tertiary")
        refresh.clicked.connect(self.refresh)
        bar.addWidget(refresh)
        stock_layout.addLayout(bar)
        if not can_edit:
            filters = QHBoxLayout()
            filters.setSpacing(SPACING["sm"])
            self.search_field = QLineEdit()
            self.search_field.setPlaceholderText(
                "Search product, category, size or grade"
            )
            self.search_field.textChanged.connect(self.apply_catalog_filters)
            self.category_filter = QComboBox()
            self.category_filter.setMinimumWidth(150)
            self.category_filter.currentIndexChanged.connect(
                self.apply_catalog_filters
            )
            filters.addWidget(self.search_field, 1)
            filters.addWidget(self.category_filter)
            stock_layout.addLayout(filters)

            selection = QHBoxLayout()
            selection.setSpacing(SPACING["sm"])
            self.selection_note = QLabel("Select a product to add it to your cart.")
            self.selection_note.setObjectName("mutedText")
            self.catalog_quantity = QDoubleSpinBox()
            self.catalog_quantity.setRange(1, 1_000_000)
            self.catalog_quantity.setValue(1000)
            self.catalog_quantity.setSuffix(" kg")
            self.add_to_cart_button = QPushButton("Add to cart")
            set_button_variant(self.add_to_cart_button, "primary")
            self.add_to_cart_button.setEnabled(False)
            self.add_to_cart_button.clicked.connect(self.add_selected_to_cart)
            self.table.itemSelectionChanged.connect(self.update_catalog_action)
            selection.addWidget(self.selection_note, 1)
            selection.addWidget(self.catalog_quantity)
            selection.addWidget(self.add_to_cart_button)
            stock_layout.addLayout(selection)
        stock_layout.addWidget(self.table, 1)
        self.pages.addWidget(stock_page)

        if can_edit:
            self.add_form = self.build_add_form()
            add_page = QWidget()
            add_layout = QVBoxLayout(add_page)
            add_layout.setContentsMargins(0, 0, 0, 0)
            add_layout.setSpacing(SPACING["md"])

            page_header = QHBoxLayout()
            page_titles = QVBoxLayout()
            page_titles.setSpacing(SPACING["xs"])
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
            set_button_variant(back, "tertiary")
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
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(SPACING["md"])

        details_group = QGroupBox("Product details")
        details_form = QFormLayout(details_group)
        details_form.setHorizontalSpacing(SPACING["md"])
        details_form.setVerticalSpacing(SPACING["sm"])
        details_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.f_name = QLineEdit()
        self.f_name.setPlaceholderText("Product name")
        self.f_cat = QComboBox()
        self.f_cat.addItems(stock.CATEGORIES)
        self.f_dimension_inputs = {}
        self.f_dimension_unit_boxes = {}
        self.f_current_dimension_units = {}
        self.f_dimensions_widget = QWidget()
        self.f_dimensions_form = QFormLayout(self.f_dimensions_widget)
        self.f_dimensions_form.setContentsMargins(0, 0, 0, 0)
        self.f_grade = QLineEdit()
        self.f_grade.setPlaceholderText("Optional grade or specification")
        self.f_price = QDoubleSpinBox()
        self.f_price.setRange(0, 10_000_000)
        self.f_price.setSuffix(" PKR/kg")
        self.f_price.setDecimals(2)
        for label, widget in [
            ("Name *", self.f_name),
            ("Category *", self.f_cat),
            ("Dimensions *", self.f_dimensions_widget),
            ("Grade", self.f_grade),
            ("Sale price / kg", self.f_price),
        ]:
            details_form.addRow(label, widget)

        stock_group = QGroupBox("Opening inventory")
        stock_form = QFormLayout(stock_group)
        stock_form.setHorizontalSpacing(SPACING["md"])
        stock_form.setVerticalSpacing(SPACING["sm"])
        stock_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.f_pieces = QSpinBox()
        self.f_pieces.setRange(0, 10_000_000)
        self.f_kg = QDoubleSpinBox()
        self.f_kg.setRange(0, 100_000_000)
        self.f_kg.setDecimals(3)
        stock_form.addRow("Opening pieces", self.f_pieces)
        stock_form.addRow("Opening weight (kg)", self.f_kg)

        receipt_group = QGroupBox("Supplier receipt")
        receipt_form = QFormLayout(receipt_group)
        receipt_form.setHorizontalSpacing(SPACING["md"])
        receipt_form.setVerticalSpacing(SPACING["sm"])
        receipt_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.f_supplier = QLineEdit()
        self.f_supplier.setPlaceholderText("Required supplier name")
        self.f_heat = QLineEdit()
        self.f_heat.setPlaceholderText("Required heat / batch number")
        self.f_purchase_rate = QDoubleSpinBox()
        self.f_purchase_rate.setRange(0, 10_000_000)
        self.f_purchase_rate.setDecimals(2)
        self.f_purchase_rate.setSuffix(" PKR/kg")
        receipt_form.addRow("Supplier *", self.f_supplier)
        receipt_form.addRow("Heat number *", self.f_heat)
        receipt_form.addRow("Purchase rate *", self.f_purchase_rate)

        page_layout.addWidget(details_group)
        page_layout.addWidget(stock_group)
        page_layout.addWidget(receipt_group)
        self.f_cat.currentTextChanged.connect(self.build_add_dimension_fields)
        self.build_add_dimension_fields(self.f_cat.currentText())
        add = QPushButton("Add product")
        set_button_variant(add, "primary")
        connect_busy(add, self.add_product, "Adding product...")
        cancel = QPushButton("Cancel")
        set_button_variant(cancel, "tertiary")
        cancel.clicked.connect(self.show_stock_page)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(cancel)
        actions.addWidget(add)
        page_layout.addLayout(actions)
        page_layout.addStretch(1)
        return page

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
            self.product_count.setText("Product list unavailable.")
            QMessageBox.warning(self, "Error", f"Could not load products:\n{e}")
            return
        self.product_count.setText(f"{len(rows)} product(s)")
        self.table.setRowCount(len(rows))
        for r, p in enumerate(rows):
            for c, (key, _) in enumerate(
                COLUMNS if self.can_edit else CUSTOMER_COLUMNS
            ):
                value = p.get(key)
                if value is None:
                    display = ""
                elif key == "price_per_kg":
                    display = f"{float(value):,.2f}"
                elif key == "stock_pieces":
                    display = f"{int(value):,}"
                elif key in ("stock_kg", "low_stock_kg"):
                    display = f"{float(value):,.3f}"
                else:
                    display = str(value)
                if key in ("price_per_kg", "stock_pieces", "stock_kg", "low_stock_kg"):
                    item = numeric_item(display, emphasize=key == "price_per_kg")
                else:
                    item = QTableWidgetItem(display)
                if key == "name":
                    item.setToolTip(tooltip(item.text()))
                elif key == "size_label":
                    item.setToolTip(item.text())
                self.table.setItem(r, c, item)
        if not self.can_edit:
            selected_category = self.category_filter.currentData()
            self.category_filter.blockSignals(True)
            self.category_filter.clear()
            self.category_filter.addItem("All categories", None)
            for category in sorted({
                str(product.get("category") or "").strip()
                for product in rows if product.get("category")
            }):
                self.category_filter.addItem(category, category)
            category_index = self.category_filter.findData(selected_category)
            self.category_filter.setCurrentIndex(max(category_index, 0))
            self.category_filter.blockSignals(False)
            self.apply_catalog_filters()

    def apply_catalog_filters(self, *_):
        if self.can_edit:
            return
        search = self.search_field.text().strip().casefold()
        category = self.category_filter.currentData()
        visible = 0
        for row, product in enumerate(self.products):
            text = " ".join(
                str(product.get(key) or "")
                for key in ("name", "category", "size_label", "grade")
            ).casefold()
            matches = (not search or search in text) and (
                category is None or product.get("category") == category
            )
            self.table.setRowHidden(row, not matches)
            visible += int(matches)
        if not visible:
            message = (
                "No products match your filters."
                if self.products else "No products are available."
            )
        else:
            message = f"Showing {visible} of {len(self.products)} products"
        self.product_count.setText(message)
        self.update_catalog_action()

    def update_catalog_action(self):
        if self.can_edit:
            return
        selected = self.table.selectionModel().selectedRows()
        product = (
            self.products[selected[0].row()]
            if selected and not self.table.isRowHidden(selected[0].row())
            else None
        )
        self.add_to_cart_button.setEnabled(product is not None)
        if product is None:
            self.selection_note.setText("Select a product to add it to your cart.")
            return
        available = float(product.get("stock_kg") or 0)
        self.selection_note.setText(
            f"{product['name']} · {available:,.3f} kg available"
        )

    def add_selected_to_cart(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return
        row = selected[0].row()
        if self.table.isRowHidden(row):
            return
        self.add_to_cart_requested.emit(
            self.products[row], self.catalog_quantity.value()
        )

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
