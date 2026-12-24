"""Cargo truck, material advisor and pop-up weight calculator."""
from PySide6.QtCore import Qt, QRectF, QVariantAnimation
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                               QComboBox, QDoubleSpinBox, QListWidget, QDialog, QFileDialog)
from html import escape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate
from core.stock import list_products
from ui.steel_art import draw_steel, kind_of, tooltip
from ui.calculator_widget import CalculatorWidget

DEFAULTS = ["Rod", "Channel", "Angle", "Sheet", "Beam", "Pipe", "Coil", "Plate"]


class TruckView(QWidget):
    def __init__(self):
        super().__init__(minimumHeight=280)
        self.load, self.t, self.scrap = [], 1.0, None
        self.anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=700)
        self.anim.valueChanged.connect(self.step)

    def step(self, v):
        self.t = v
        self.update()

    def play(self, scrap=None):
        self.scrap = scrap
        self.anim.stop()
        self.anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = min(self.width() / 900, self.height() / 300)
        p.scale(s, s)

        def box(colour, x, y, w, h, radius=6):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(colour))
            p.drawRoundedRect(QRectF(x, y, w, h), radius, radius)

        box("#3a414b", 0, 262, 900, 5)
        box("#ff7a1a", 20, 205, 620, 18)                 # flatbed
        box("#c9d1da", 650, 90, 125, 140, 18)            # cab
        box("#8ec9ee", 705, 105, 58, 50, 8)              # window
        box("#ff7a1a", 650, 190, 135, 14)
        for x in (90, 160, 520, 590, 720):
            box("#0b0d0f", x - 32, 203, 64, 64, 32)
            box("#aab4c0", x - 13, 222, 26, 26, 13)
        for i, (name, _t) in enumerate(self.load):
            newest = i == len(self.load) - 1 and self.scrap is None
            x = 26 + (i % 5) * 122
            y = 128 - (i // 5) * 78 - ((1 - self.t) * 90 if newest else 0)
            box("#22272e", x, y, 118, 76)
            draw_steel(p, QRectF(x + 9, y + 2, 100, 60), kind_of(name))
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(x, y + 60, 118, 16), Qt.AlignCenter, name[:18])
        box("#5c6370", 815, 205, 70, 58)                 # scrap bucket
        box("#ff7a1a", 810, 198, 80, 10, 3)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(815, 215, 70, 40), Qt.AlignCenter, "SCRAP")
        if self.scrap and self.t < 1:                    # removed cargo arcs into bucket
            x = 300 + 500 * self.t
            y = 100 - 260 * self.t * (1 - self.t) + 100 * self.t
            draw_steel(p, QRectF(x, y, 80 * (1 - .4 * self.t), 60 * (1 - .4 * self.t)),
                       kind_of(self.scrap))


class CargoTruck(QWidget):
    def __init__(self, interactive=True):
        super().__init__()
        self.product = None
        self.tonnes = None
        controls = QHBoxLayout()
        if interactive:
            try:
                names = [x["name"] for x in list_products()] or DEFAULTS
            except Exception:
                names = DEFAULTS
            self.product = QComboBox()
            for n in names:
                self.product.addItem(n)
                self.product.setItemData(self.product.count() - 1, tooltip(n), Qt.ToolTipRole)
            self.tonnes = QDoubleSpinBox(minimum=0.1, maximum=10, value=1, suffix=" t")
            controls.addWidget(self.product, 1)
            controls.addWidget(self.tonnes)
            for text, action in (("Load on truck", self.add), ("Remove selected", self.remove)):
                button = QPushButton(text)
                button.clicked.connect(action)
                controls.addWidget(button)
        self.view, self.items = TruckView(), QListWidget(maximumHeight=110, styleSheet="background:#0f1114;border:1px solid #353c45")
        self.meter = QLabel("0.0 t of 10 t")
        lay = QVBoxLayout(self)
        if interactive:
            lay.addLayout(controls)
        lay.addWidget(self.view, 1)
        lay.addWidget(self.meter)
        lay.addWidget(self.items)

    def total(self):
        return sum(t for _, t in self.view.load)

    def add(self):
        name, t = self.product.currentText(), self.tonnes.value()
        if len(self.view.load) >= 10 or self.total() + t > 10.000001:
            self.meter.setText("Truck full: limit is 10 t or 10 bundles")
            return
        self.view.load.append((name, t))
        self.items.addItem(f"{name}  ({t:g} t)")
        self.items.item(self.items.count() - 1).setToolTip(tooltip(name))
        self.meter.setText(f"{self.total():.1f} t of 10 t")
        self.view.play()

    def load_cart(self, items, scrap=None):
        self.view.load, skipped = [], 0
        self.items.clear()
        for name, t in items:
            if len(self.view.load) < 10 and self.total() + t <= 10.000001:
                self.view.load.append((name, t))
                label = f"{name}  ({t:g} t)"
            else:
                skipped += 1
                label = f"{name}  ({t:g} t) (not loaded)"
            self.items.addItem(label)
            self.items.item(self.items.count() - 1).setToolTip(tooltip(name))
        self.meter.setText(f"{self.total():.1f} t of 10 t" + (f" ({skipped} did not fit)" if skipped else ""))
        self.view.play(scrap=scrap)

    def remove(self):
        i = self.items.currentRow()
        if i < 0:
            i = len(self.view.load) - 1
        if i < 0:
            return
        name, _ = self.view.load.pop(i)
        self.items.takeItem(i)
        self.meter.setText(f"{self.total():.1f} t of 10 t")
        self.view.play(scrap=name)


PROJECTS = {
    "Main gate": "Pipe / square tube: frame\nSheet (16-18 gauge): cover\nFlat bar and rod: design, hinges",
    "Boundary grill / window": "Square bar or rod: vertical bars\nFlat bar: horizontal strips\nAngle: outer frame",
    "Shed / warehouse": "I-Beam: columns and rafters\nC-Channel: purlins\nSheet: roofing\nPlate: base plates\nAngle: bracing",
    "House roof (RCC slab)": "Rebar: slab reinforcement\nBinding wire: tying",
    "Steel stairs": "C-Channel: side stringers\nChequered plate: steps\nPipe: railing",
    "Water tank": "Sheet / plate: body\nAngle: frame and stand",
    "Truck body": "C-Channel: chassis frame\nPlate: floor\nSheet: side walls\nAngle: supports",
    "Furniture / racks": "Square tube: frame\nAngle: shelf supports\nSheet: shelves",
}


KG_PER_SQFT = dict(zip(PROJECTS, (4, 3, 6, 1, 8, 5, 10, 3)))


class MaterialAdvisor(QWidget):
    def __init__(self):
        super().__init__()
        self.choice = QComboBox()
        self.choice.addItems(list(PROJECTS))
        self.result = QLabel(wordWrap=True, styleSheet="font-size:16px;padding:12px")
        self.choice.currentTextChanged.connect(self.show_materials)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("What are you making?"))
        lay.addWidget(self.choice)
        lay.addWidget(self.result)
        self.w = QDoubleSpinBox(minimum=1, maximum=500, value=10, prefix="Width ", suffix=" ft")
        self.h = QDoubleSpinBox(minimum=1, maximum=500, value=8, prefix="Height/Length ", suffix=" ft")
        self.rate = QDoubleSpinBox(minimum=1, maximum=100000, value=280, prefix="Rate PKR ", suffix=" /kg")
        self.quote = QLabel(styleSheet="font-size:16px;font-weight:bold;color:#ff9a4d", wordWrap=True)
        row = QHBoxLayout()
        for box in (self.w, self.h, self.rate):
            row.addWidget(box)
            box.valueChanged.connect(self.estimate)
        lay.addLayout(row)
        lay.addWidget(self.quote)
        pdf = QPushButton("Save quotation PDF")
        pdf.clicked.connect(self.save_pdf)
        lay.addWidget(pdf)
        lay.addStretch()
        self.show_materials(self.choice.currentText())
        self.estimate()

    def show_materials(self, name):
        self.result.setText(PROJECTS[name] + "\n\nGeneral guide only: confirm sizes and "
                            "thickness with an engineer or fabricator.")
        if hasattr(self, "quote"):
            self.estimate()

    def estimate(self):
        area = self.w.value() * self.h.value()
        kg = area * KG_PER_SQFT[self.choice.currentText()]
        self.quote.setText(f"Rough estimate: {area:g} sq ft, about {kg:,.0f} kg, "
                           f"PKR {kg * self.rate.value():,.0f} (material only)")

    def save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Quotation", "quotation.pdf", "PDF (*.pdf)")
        if not path:
            return
        styles = getSampleStyleSheet()
        lines = ["STEEL SOLUTIONS - Quotation", self.choice.currentText(),
                 *PROJECTS[self.choice.currentText()].split("\n"), self.quote.text()]
        SimpleDocTemplate(path).build([Paragraph(escape(x), styles["Normal" if i else "Title"])
                                       for i, x in enumerate(lines)])


class CalculatorLauncher(QWidget):
    def __init__(self):
        super().__init__()
        self.dialog = None
        button = QPushButton("Open Weight Calculator")
        button.clicked.connect(self.open)
        lay = QVBoxLayout(self)
        lay.addWidget(button, 0, Qt.AlignCenter)

    def open(self):
        if not self.dialog:
            self.dialog = QDialog(self)
            self.dialog.setWindowTitle("STEEL SOLUTIONS - Weight Calculator")
            screen = self.screen().availableGeometry()
            width = min(520, int(screen.width() * 0.92))
            height = min(520, int(screen.height() * 0.9))
            self.dialog.setMinimumSize(min(380, width), min(400, height))
            self.dialog.resize(width, height)
            QVBoxLayout(self.dialog).addWidget(CalculatorWidget())
        self.dialog.show()
        self.dialog.raise_()

    def showEvent(self, event):
        super().showEvent(event)
        if not event.spontaneous():
            self.open()
