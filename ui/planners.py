from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
                               QComboBox, QMessageBox, QDoubleSpinBox, QAbstractItemView,
                               QTableWidgetItem)
from core import cutting_jobs
from core.cutting import can_cut, plan_cuts, rod_length_m
from ui.animations import animate
from core.stock import list_products
from ui.resizable_table import ResizableTableWidget

COLOURS = ["#ff7a1a", "#7aa2f7", "#5eead4", "#f4b740", "#c4a7ff"]
BUNDLES = [("Rebar", 1.5), ("MS Sheet", 2.0), ("I-Beam", 2.5), ("Angle", 1.0), ("GI Pipe", 1.2)]

def block(p, rect, colour, text):
    p.setBrush(QColor(colour))
    p.drawRoundedRect(rect, 4, 4)
    p.setPen(QColor("#14171b"))
    p.drawText(rect, Qt.AlignCenter, text)
    p.setPen(Qt.NoPen)

class Truck(QWidget):
    def __init__(self):
        super().__init__(minimumHeight=260)
        self.load, self.drop = [], 1.0

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.scale(self.width() / 800, self.width() / 800)
        p.setBrush(QColor("#5c6370"))
        p.drawRect(40, 180, 580, 16)
        p.setBrush(QColor("#ff7a1a"))
        p.drawRoundedRect(630, 100, 120, 96, 14, 14)
        p.setBrush(QColor("#aab2bd"))
        for x in (110, 200, 690):
            p.drawEllipse(x - 28, 180, 56, 56)
        x = 45
        for i, n in enumerate(self.load):
            name, t = BUNDLES[n]
            fall = (1 - self.drop) * 120 if i == len(self.load) - 1 else 0
            block(p, QRectF(x, 110 - fall, t * 57, 68), COLOURS[n], f"{name}\n{t} t")
            x += t * 57 + 1

class TruckPlanner(QWidget):
    def __init__(self):
        super().__init__()
        try:
            real = [(p["name"], 1.0) for p in list_products() if float(p["stock_kg"]) >= 1000][:5]
            BUNDLES[:] = real or BUNDLES
        except Exception:
            pass
        lay = QVBoxLayout(self)
        self.truck = Truck()
        self.meter = QLabel(styleSheet="font-size:24px;font-weight:700")
        lay.addWidget(self.truck, 1)
        lay.addWidget(self.meter)
        row = QHBoxLayout()
        for i, (name, t) in enumerate(BUNDLES):
            b = QPushButton(f"+ {name} ({t} t)")
            b.clicked.connect(lambda _, n=i: self.add(n))
            row.addWidget(b)
        undo = QPushButton("Undo last")
        undo.clicked.connect(self.undo)
        row.addWidget(undo)
        lay.addLayout(row)
        self.refresh()

    def total(self):
        return sum(BUNDLES[n][1] for n in self.truck.load)

    def add(self, n):
        if self.total() + BUNDLES[n][1] > 10 + 1e-9:
            self.meter.setText(f"{self.total():.1f} t: adding this would cross the 10 t limit")
            return
        self.truck.load.append(n)
        self.refresh()
        animate(self, 1, self.fall, 500)

    def fall(self, v):
        self.truck.drop = v
        self.truck.update()

    def undo(self):
        if self.truck.load:
            self.truck.load.pop()
        self.refresh()

    def refresh(self):
        self.meter.setText(f"{self.total():.1f} tonnes of 10 t")
        self.truck.update()

class Rods(QWidget):
    def __init__(self):
        super().__init__(minimumHeight=300)
        self.rods, self.progress, self.length = [], 0.0, 12.0

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(Qt.NoPen)
        scale = (self.width() - 10) / self.length
        for row, rod in enumerate(self.rods):
            y, x = row * 50 + 5, 0
            p.setBrush(QColor("#2c323a"))
            p.drawRect(QRectF(0, y, self.length * scale, 40))
            for piece in rod:
                width = max(0, min(piece, self.progress - row * self.length - x)) * scale
                if width:
                    block(p, QRectF(x * scale, y, width - 2, 40), COLOURS[int(piece * 2) % 5], f"{piece:g} m")
                x += piece

class CuttingOptimizer(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.input = QLineEdit("3, 4, 2.5, 3, 2.5, 1.5, 2, 2.5, 1.5")
        button = QPushButton("Make cutting plan")
        button.clicked.connect(self.run)
        self.result = QLabel("", styleSheet="font-size:18px;font-weight:700;color:#3ecf8e")
        self.view = Rods()
        self.product, self.pieces = QComboBox(), []
        self.rod_length = QDoubleSpinBox(minimum=0.1, maximum=100, value=12, suffix=" m")
        self.rod_length.setDecimals(3)
        save = QPushButton("Save cutting job")
        save.clicked.connect(self.save)

        rod_row = QHBoxLayout()
        rod_row.addWidget(QLabel("Stock rod length"))
        rod_row.addWidget(self.rod_length)
        rod_row.addStretch()

        self.leftovers, self.leftover_rows = ResizableTableWidget(0, 5), []
        self.leftovers.setHorizontalHeaderLabels(["Job", "Product", "Length (m)", "Weight (kg)", "Date"])
        self.leftovers.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.leftovers.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.leftovers.setMinimumHeight(180)
        used = QPushButton("Mark selected leftover as used")
        used.clicked.connect(self.mark_used)

        lay.addWidget(self.product)
        lay.addLayout(rod_row)
        lay.addWidget(QLabel("Piece lengths in metres, separated by commas"))
        for w in (self.input, button, save, self.result, self.view,
                  QLabel("Reusable leftovers"), self.leftovers, used):
            lay.addWidget(w)
        lay.addStretch()

        self.product.currentIndexChanged.connect(self.product_changed)
        self.rod_length.valueChanged.connect(self.clear_plan)
        self.input.textChanged.connect(self.clear_plan)
        self.load_products()
        self.load_leftovers()

    def showEvent(self, event):
        super().showEvent(event)
        self.load_products()
        self.load_leftovers()

    def load_products(self):
        """Reload the list, keeping the selected product and its plan if it is still there."""
        try:
            products = list_products()
        except Exception as e:
            self.result.setText(f"Could not load products: {e}")
            return
        current = self.product.currentData()
        self.product.blockSignals(True)
        self.product.clear()
        for p in products:
            if can_cut(p) and p["stock_pieces"] > 0:
                self.product.addItem(f"{p['name']} ({p['stock_pieces']} in stock)", p)
        index = next((i for i in range(self.product.count())
                      if current and self.product.itemData(i)["id"] == current["id"]), None)
        if index is not None:
            self.product.setCurrentIndex(index)
        self.product.blockSignals(False)
        if index is None:
            self.product_changed()

    def product_changed(self):
        product = self.product.currentData()
        self.rod_length.setValue((rod_length_m(product) if product else None) or 12)
        self.clear_plan()

    def clear_plan(self):
        """A plan is only valid for the inputs it was made from."""
        self.pieces = []
        self.view.rods = []
        self.result.setText("")
        self.view.update()

    def run(self):
        rod = self.rod_length.value()
        try:
            pieces = [float(x) for x in self.input.text().split(",") if x.strip()]
            if not pieces:
                raise ValueError("Enter at least one length.")
            after, before = plan_cuts(pieces, rod), plan_cuts(pieces, rod, optimise=False)
        except ValueError as e:
            self.result.setText(str(e))
            return
        waste = lambda r: 100 * (1 - sum(pieces) / (rod * len(r)))
        self.result.setText(f"Rods: {len(before)} → {len(after)}    Waste: {waste(before):.0f}% → {waste(after):.0f}%")
        self.pieces = pieces
        self.view.rods, self.view.length = after, rod
        self.view.setMinimumHeight(len(after) * 50 + 10)
        animate(self, len(after) * rod, self.step, 1800)

    def save(self):
        product = self.product.currentData()
        if not self.pieces or not product:
            QMessageBox.warning(self, "Save", "Choose a product and make a plan first.")
            return
        rods = self.view.rods
        question = (f"Take {len(rods)} rod(s) of {self.view.length:g} m from "
                    f"{product['name']} stock and save this job?")
        if QMessageBox.question(self, "Save cutting job", question) != QMessageBox.Yes:
            return
        try:
            cutting_jobs.save_job(product["id"], self.view.length, rods)
        except Exception as e:
            QMessageBox.warning(self, "Could not save cutting job", str(e))
            return
        self.clear_plan()
        self.load_products()
        self.load_leftovers()
        QMessageBox.information(
            self, "Saved", "Cutting job saved. Stock is updated and any waste is in the Scrap tab.")

    def load_leftovers(self):
        try:
            self.leftover_rows = cutting_jobs.list_leftovers()
        except Exception as e:
            self.result.setText(f"Could not load leftovers: {e}")
            return
        self.leftovers.setRowCount(len(self.leftover_rows))
        for r, row in enumerate(self.leftover_rows):
            values = [row.get("cutting_job_id") or "-", (row.get("products") or {}).get("name", ""),
                      f"{float(row['length_m']):g}", f"{float(row['weight_kg']):,.3f}",
                      str(row.get("created_at") or "")[:10]]
            for c, value in enumerate(values):
                self.leftovers.setItem(r, c, QTableWidgetItem(str(value)))

    def mark_used(self):
        selected = self.leftovers.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Leftovers", "Select a leftover first.")
            return
        try:
            cutting_jobs.mark_leftover_used(self.leftover_rows[selected[0].row()]["id"])
        except Exception as e:
            QMessageBox.warning(self, "Leftovers", str(e))
            return
        self.load_leftovers()

    def step(self, v):
        self.view.progress = v
        self.view.update()
