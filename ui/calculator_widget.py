"""Weight calculator tab, shared by Admin and Customer windows."""
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout, QComboBox,
                               QDoubleSpinBox, QSpinBox, QLabel, QPushButton)
from PySide6.QtCore import Qt
from core.weight_calculator import calculate
from core.product_dimensions import TYPES

UNIT_TO_METRES = {"mm": 0.001, "in": 0.0254, "ft": 0.3048, "m": 1}


class CalculatorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.inputs = {}
        self.input_units = {}
        self.current_unit = "mm"

        self.type_box = QComboBox()
        for key, (label, _) in TYPES.items():
            self.type_box.addItem(label, key)
        self.type_box.currentIndexChanged.connect(self.build_fields)
        self.unit_box = QComboBox()
        self.unit_box.addItem("Millimetres (mm)", "mm")
        self.unit_box.addItem("Inches (in)", "in")
        self.unit_box.addItem("Feet (ft)", "ft")
        self.unit_box.addItem("Metres (m)", "m")
        self.unit_box.currentIndexChanged.connect(self.update_units)

        self.form = QFormLayout()
        self.form.setHorizontalSpacing(12)
        self.form.setVerticalSpacing(10)
        self.form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.qty = QSpinBox()
        self.qty.setRange(1, 1_000_000)
        self.price = QDoubleSpinBox()
        self.price.setRange(0, 10_000_000)
        self.price.setDecimals(2)
        self.price.setPrefix("Rs ")
        self.price.setSuffix(" / kg")

        btn = QPushButton("Calculate")
        btn.clicked.connect(self.run)
        self.result = QLabel("")
        self.result.setWordWrap(True)
        self.result.setStyleSheet("font-size: 24px; font-weight: 700; color: #ff9a4d; background: #1c2025; border-radius: 10px; padding: 18px;")

        top = QFormLayout()
        top.setHorizontalSpacing(12)
        top.setVerticalSpacing(10)
        top.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addRow("Steel type", self.type_box)
        top.addRow("Dimension unit", self.unit_box)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addLayout(top)
        layout.addLayout(self.form)
        bottom = QFormLayout()
        bottom.setHorizontalSpacing(12)
        bottom.setVerticalSpacing(10)
        bottom.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bottom.addRow("Quantity (pieces)", self.qty)
        bottom.addRow("Price (optional)", self.price)
        layout.addLayout(bottom)
        layout.addWidget(btn)
        layout.addWidget(self.result)
        layout.addStretch()
        self.build_fields()

    def build_fields(self):
        while self.form.rowCount():
            self.form.removeRow(0)
        self.inputs = {}
        self.input_units = {}
        key = self.type_box.currentData()
        for param, label, unit in TYPES[key][1]:
            box = QDoubleSpinBox()
            box.setRange(0, 1_000_000)
            box.setDecimals(6)
            if unit in ("mm", "m"):
                self.input_units[param] = unit
                box.setSuffix(f" {self.current_unit}")
            else:
                box.setSuffix(f" {unit}")
            self.inputs[param] = box
            self.form.addRow(label, box)
        self.result.setText("")

    def update_units(self):
        new_unit = self.unit_box.currentData()
        old_factor = UNIT_TO_METRES[self.current_unit]
        new_factor = UNIT_TO_METRES[new_unit]
        for param, box in self.inputs.items():
            if param in self.input_units:
                converted_value = box.value() * old_factor / new_factor
                box.setMaximum(max(box.maximum(), converted_value))
                box.setValue(converted_value)
                box.setSuffix(f" {new_unit}")
        self.current_unit = new_unit

    def run(self):
        key = self.type_box.currentData()
        factor = UNIT_TO_METRES[self.current_unit]
        dims = {
            param: box.value() * factor / UNIT_TO_METRES[self.input_units[param]]
            if param in self.input_units else box.value()
            for param, box in self.inputs.items()
        }
        try:
            one = calculate(key, **dims)
            total = calculate(key, qty=self.qty.value(), **dims)
        except ValueError as e:
            self.result.setStyleSheet("font-size: 15px; padding: 8px; color: #c0392b;")
            self.result.setText(f"Check your values: {e}")
            return
        self.result.setStyleSheet("font-size: 15px; padding: 8px;")
        text = (f"Weight per piece: {one:,.3f} kg\n"
                f"Total weight: {total:,.3f} kg  ({total / 1000:,.3f} tons)")
        if self.price.value() > 0:
            text += f"\nEstimated cost: Rs {total * self.price.value():,.2f}"
        self.result.setText(text)
