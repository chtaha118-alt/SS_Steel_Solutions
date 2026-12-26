"""Weight calculator tab, shared by Admin and Customer windows."""
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout, QComboBox,
                               QDoubleSpinBox, QSpinBox, QLabel, QPushButton,
                               QHBoxLayout, QGroupBox)
from PySide6.QtCore import Qt
from core.weight_calculator import calculate
from core.product_dimensions import (
    LINEAR_UNITS, TYPES, convert_linear_dimension,
)
from ui.theme import SPACING, set_button_variant


class CalculatorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.inputs = {}
        self.input_units = {}
        self.unit_boxes = {}
        self.current_units = {}

        self.type_box = QComboBox()
        for key, (label, _) in TYPES.items():
            self.type_box.addItem(label, key)
        self.type_box.currentIndexChanged.connect(self.build_fields)

        self.form = QFormLayout()
        self.form.setHorizontalSpacing(SPACING["md"])
        self.form.setVerticalSpacing(SPACING["sm"])
        self.form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.qty = QSpinBox()
        self.qty.setRange(1, 1_000_000)
        self.price = QDoubleSpinBox()
        self.price.setRange(0, 10_000_000)
        self.price.setDecimals(2)
        self.price.setPrefix("Rs ")
        self.price.setSuffix(" / kg")

        btn = QPushButton("Calculate")
        set_button_variant(btn, "primary")
        btn.clicked.connect(self.run)
        self.result = QLabel("")
        self.result.setObjectName("calculatorResult")
        self.result.setWordWrap(True)
        self.result.setProperty("errorState", False)

        top = QFormLayout()
        top.setHorizontalSpacing(SPACING["md"])
        top.setVerticalSpacing(SPACING["sm"])
        top.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addRow("Steel type", self.type_box)
        specification_group = QGroupBox("Steel specification")
        specification_layout = QVBoxLayout(specification_group)
        specification_layout.setSpacing(SPACING["sm"])
        specification_layout.addLayout(top)
        specification_layout.addLayout(self.form)

        quantity_group = QGroupBox("Quantity and optional price")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        bottom = QFormLayout()
        bottom.setHorizontalSpacing(SPACING["md"])
        bottom.setVerticalSpacing(SPACING["sm"])
        bottom.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bottom.addRow("Quantity (pieces)", self.qty)
        bottom.addRow("Price (optional)", self.price)
        quantity_group.setLayout(bottom)
        title = QLabel("Weight calculator")
        title.setObjectName("dashboardPanelTitle")
        description = QLabel(
            "Estimate steel weight and, when a rate is provided, material cost."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(description)
        layout.addWidget(specification_group)
        layout.addWidget(quantity_group)
        layout.addWidget(btn)
        layout.addWidget(self.result)
        layout.addStretch()
        self.build_fields()

    def build_fields(self):
        while self.form.rowCount():
            self.form.removeRow(0)
        self.inputs = {}
        self.input_units = {}
        self.unit_boxes = {}
        self.current_units = {}
        key = self.type_box.currentData()
        for param, label, unit in TYPES[key][1]:
            box = QDoubleSpinBox()
            box.setRange(0, 1_000_000)
            box.setDecimals(6)
            field = QWidget()
            field_layout = QHBoxLayout(field)
            field_layout.setContentsMargins(0, 0, 0, 0)
            field_layout.addWidget(box)
            if unit in ("mm", "m"):
                self.input_units[param] = unit
                unit_box = QComboBox()
                for unit_option in LINEAR_UNITS:
                    unit_box.addItem(unit_option, unit_option)
                unit_box.setCurrentIndex(unit_box.findData(unit))
                self.unit_boxes[param] = unit_box
                self.current_units[param] = unit
                unit_box.currentIndexChanged.connect(
                    lambda _, field_param=param: self.update_unit(field_param)
                )
                field_layout.addWidget(unit_box)
            else:
                box.setSuffix(f" {unit}")
            self.inputs[param] = box
            self.form.addRow(label, field)
        self.result.setText("")

    def update_unit(self, param):
        new_unit = self.unit_boxes[param].currentData()
        old_unit = self.current_units[param]
        converted_value = convert_linear_dimension(
            self.inputs[param].value(), old_unit, new_unit
        )
        self.inputs[param].setMaximum(
            max(self.inputs[param].maximum(), converted_value)
        )
        self.inputs[param].setValue(converted_value)
        self.current_units[param] = new_unit

    def run(self):
        key = self.type_box.currentData()
        dims = {
            param: (
                convert_linear_dimension(
                    box.value(), self.current_units[param], self.input_units[param]
                )
                if param in self.input_units else box.value()
            )
            for param, box in self.inputs.items()
        }
        try:
            one = calculate(key, **dims)
            total = calculate(key, qty=self.qty.value(), **dims)
        except ValueError as e:
            self.result.setProperty("errorState", True)
            self.result.style().unpolish(self.result)
            self.result.style().polish(self.result)
            self.result.setText(f"Check your values: {e}")
            return
        self.result.setProperty("errorState", False)
        self.result.style().unpolish(self.result)
        self.result.style().polish(self.result)
        text = (f"Weight per piece: {one:,.3f} kg\n"
                f"Total weight: {total:,.3f} kg  ({total / 1000:,.3f} tons)")
        if self.price.value() > 0:
            text += f"\nEstimated cost: Rs {total * self.price.value():,.2f}"
        self.result.setText(text)
