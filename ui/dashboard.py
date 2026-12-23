from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QProgressBar
from core.stock import list_products
from ui.animations import animate
from ui.extra_tabs import SalesChart

CARD = "QFrame{background:#1c2025;border:1px solid #2c323a;border-radius:10px}QLabel{border:0}"

class Dashboard(QWidget):
    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        cards = QHBoxLayout()
        self.values = []
        for name, colour in (("Total stock (tonnes)", "#e8eaed"), ("Products", "#ff9a4d"),
                             ("Low stock items (under 2 t)", "#ff8a8a")):
            box = QFrame(styleSheet=CARD)
            lay = QVBoxLayout(box)
            lay.addWidget(QLabel(name))
            value = QLabel("0", styleSheet=f"font-size:34px;font-weight:700;color:{colour}")
            lay.addWidget(value)
            cards.addWidget(box)
            self.values.append(value)
        root.addLayout(cards)
        root.addWidget(SalesChart())
        self.status = QLabel("")
        root.addWidget(self.status)
        self.rows = QVBoxLayout()
        root.addLayout(self.rows)
        root.addStretch()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            items = list_products()
        except Exception as e:
            self.status.setText(f"Could not load stock: {e}")
            return
        tonnes = [float(p["stock_kg"]) / 1000 for p in items]
        totals = (sum(tonnes), len(items), sum(t < 2 for t in tonnes))
        for i, (label, total) in enumerate(zip(self.values, totals)):
            animate(self, total, lambda v, l=label, d=i == 0: l.setText(f"{v:.1f}" if d else f"{v:.0f}"))
        while self.rows.count():
            self.rows.takeAt(0).widget().deleteLater()
        self.status.setText("Stock levels (8 lowest)")
        top = max(tonnes, default=1) or 1
        for t, p in sorted(zip(tonnes, items), key=lambda x: x[0])[:8]:
            colour = "#ff8a8a" if t < 2 else "#f4b740" if t < 5 else "#3ecf8e"
            bar = QProgressBar(maximum=1000, fixedHeight=22)
            bar.setFormat(f"{p['name']}  |  {t:.1f} t")
            bar.setStyleSheet("QProgressBar{background:#2c323a;border:0;border-radius:6px;text-align:right}"
                              f"QProgressBar::chunk{{background:{colour};border-radius:6px}}")
            self.rows.addWidget(bar)
            animate(bar, t / top * 650, lambda v, b=bar: b.setValue(int(v)))
