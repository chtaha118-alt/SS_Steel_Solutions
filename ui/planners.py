from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit
from core.cutting import plan_cuts
from ui.animations import animate
from core.stock import list_products
from core.supabase_client import supabase
from PySide6.QtWidgets import QComboBox, QMessageBox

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
        self.rods, self.progress = [], 0.0

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(Qt.NoPen)
        scale = (self.width() - 10) / 12
        for row, rod in enumerate(self.rods):
            y, x = row * 50 + 5, 0
            p.setBrush(QColor("#2c323a"))
            p.drawRect(QRectF(0, y, 12 * scale, 40))
            for piece in rod:
                width = max(0, min(piece, self.progress - row * 12 - x)) * scale
                if width:
                    block(p, QRectF(x * scale, y, width - 2, 40), COLOURS[int(piece * 2) % 5], f"{piece:g} m")
                x += piece

class CuttingOptimizer(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Piece lengths in metres (stock rod is 12 m)"))
        self.input = QLineEdit("3, 4, 2.5, 3, 2.5, 1.5, 2, 2.5, 1.5")
        button = QPushButton("Make cutting plan")
        button.clicked.connect(self.run)
        self.result = QLabel("", styleSheet="font-size:18px;font-weight:700;color:#3ecf8e")
        self.view = Rods()
        self.product, self.pieces = QComboBox(), []
        try:
            for p in list_products():
                if p["stock_pieces"] > 0:
                    self.product.addItem(p["name"], float(p["stock_kg"]) / p["stock_pieces"])
                    self.product.setItemData(self.product.count() - 1, p["id"], Qt.UserRole + 1)
        except Exception:
            pass
        save = QPushButton("Save cutting job")
        save.clicked.connect(self.save)
        for w in (self.product, self.input, button, save, self.result, self.view):
            lay.addWidget(w)
        lay.addStretch()

    def run(self):
        try:
            pieces = [float(x) for x in self.input.text().split(",") if x.strip()]
            after, before = plan_cuts(pieces), plan_cuts(pieces, optimise=False)
            if not pieces:
                raise ValueError("Enter at least one length.")
        except ValueError as e:
            self.result.setText(str(e))
            return
        waste = lambda r: 100 * (1 - sum(pieces) / (12 * len(r)))
        self.result.setText(f"Rods: {len(before)} → {len(after)}    Waste: {waste(before):.0f}% → {waste(after):.0f}%")
        self.pieces = pieces
        self.view.rods = after
        self.view.setMinimumHeight(len(after) * 50 + 10)
        animate(self, len(after) * 12, self.step, 1800)

    def save(self):
        kg, pid = self.product.currentData(), self.product.currentData(Qt.UserRole + 1)
        if not self.pieces or not kg:
            QMessageBox.warning(self, "Save", "Choose a 12 m product and make a plan first.")
            return
        per_m, rods = kg / 12, self.view.rods
        left = [12 - sum(r) for r in rods]
        keep = [x for x in left if x >= 1]
        try:
            supabase.table("cutting_jobs").insert({"product_id": pid, "input_pieces": len(rods),
                "input_kg": round(len(rods) * kg, 3), "output_kg": round(sum(self.pieces) * per_m, 3),
                "reusable_kg": round(sum(keep) * per_m, 3),
                "scrap_kg": round((sum(left) - sum(keep)) * per_m, 3)}).execute()
            if keep:
                supabase.table("leftovers").insert([{"product_id": pid, "length_m": round(x, 3),
                    "weight_kg": round(x * per_m, 3)} for x in keep]).execute()
        except Exception as e:
            QMessageBox.warning(self, "Error", str(e))
            return
        self.pieces = []
        QMessageBox.information(self, "Saved", "Cutting job saved.")

    def step(self, v):
        self.view.progress = v
        self.view.update()
