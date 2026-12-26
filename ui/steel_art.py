"""Drawn steel shapes, shared by the truck loader and hover previews."""
from PySide6.QtCore import Qt, QRectF, QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QPainter, QColor, QPen, QPixmap
from ui.theme import COLORS

KINDS = (("channel", "channel"), ("angle", "angle"), ("sheet", "sheet"), ("plate", "plate"),
         ("coil", "coil"), ("beam", "beam"), ("girder", "beam"), ("pipe", "pipe"),
         ("tube", "pipe"), ("rod", "rod"), ("rebar", "rod"), ("sarya", "rod"), ("bar", "rod"))


def kind_of(name):
    return next((k for word, k in KINDS if word in name.lower()), "box")


def draw_steel(p, r, kind):
    p.save()
    p.translate(r.x(), r.y())
    p.scale(r.width() / 100, r.height() / 80)
    edge, fill = QPen(QColor(COLORS["text"]), 2), QColor(COLORS["steel_blue"])
    p.setPen(edge)
    p.setBrush(fill)
    if kind in ("rod", "pipe"):
        d, rows = (16, (6, 5, 4, 3)) if kind == "rod" else (30, (3, 2))
        for row, n in enumerate(rows):
            for i in range(n):
                x, y = (100 - n * d) / 2 + i * d, 78 - (row + 1) * d * .95
                p.setBrush(fill)
                p.drawEllipse(QRectF(x, y, d, d))
                if kind == "pipe":
                    p.setBrush(QColor(COLORS["background"]))
                    p.drawEllipse(QRectF(x + 6, y + 6, d - 12, d - 12))
    elif kind in ("sheet", "plate"):
        h, n = (5, 9) if kind == "sheet" else (16, 3)
        for i in range(n):
            p.drawRect(QRectF(4, 76 - (i + 1) * (h + 2), 92, h))
    elif kind == "coil":
        for x in (4, 52):
            for d in (44, 30, 16):
                p.setBrush(QColor(COLORS["background"]) if d == 16 else fill)
                p.drawEllipse(QRectF(x + (44 - d) / 2, 30 + (44 - d) / 2, d, d))
    elif kind in ("beam", "channel", "angle"):
        parts = {"beam": [(0, 0, 40, 9), (15, 9, 10, 44), (0, 53, 40, 9)],
                 "channel": [(0, 0, 36, 10), (0, 10, 10, 42), (0, 52, 36, 10)],
                 "angle": [(0, 0, 11, 62), (11, 51, 30, 11)]}[kind]
        p.setPen(Qt.NoPen)
        for dx in (5, 55):
            for x, y, w, h in parts:
                p.setBrush(QColor(COLORS["secondary_text"]))
                p.drawRect(QRectF(dx + x, 14 + y, w, h))
    else:
        p.drawRoundedRect(QRectF(6, 18, 88, 58), 4, 4)
    p.restore()


def tooltip(name):
    """Rich-text tooltip holding a picture of the product."""
    pix = QPixmap(200, 160)
    pix.fill(QColor(COLORS["surface"]))
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    draw_steel(p, QRectF(0, 0, 200, 160), kind_of(name))
    p.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    pix.save(buf, "PNG")
    return f"<img src='data:image/png;base64,{bytes(data.toBase64()).decode()}'><br><b>{name}</b>"
