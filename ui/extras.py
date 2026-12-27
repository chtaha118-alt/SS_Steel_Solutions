"""Cargo truck, project quotation requests and pop-up weight calculator."""
from PySide6.QtCore import Qt, QRectF, QUrl, QVariantAnimation
from PySide6.QtGui import QDesktopServices, QPainter, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                               QComboBox, QDoubleSpinBox, QListWidget, QDialog, QScrollArea,
                               QFileDialog, QAbstractItemView, QPlainTextEdit,
                               QMessageBox, QTableWidgetItem, QGroupBox)
from core import quotations
from core.stock import list_products
from reports.quotation_pdf import build_quotation_pdf
from ui.resizable_table import ResizableTableWidget
from ui.steel_art import draw_steel, kind_of, tooltip
from ui.calculator_widget import CalculatorWidget
from ui.theme import COLORS, SPACING, set_button_variant
from ui.table_helpers import status_item
from ui.animations import connect_busy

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

        box(COLORS["border"], 0, 262, 900, 5)
        box(COLORS["orange"], 20, 205, 620, 18)
        box(COLORS["secondary_text"], 650, 90, 125, 140, 18)
        box(COLORS["steel_blue"], 705, 105, 58, 50, 8)
        box(COLORS["orange"], 650, 190, 135, 14)
        for x in (90, 160, 520, 590, 720):
            box(COLORS["background"], x - 32, 203, 64, 64, 32)
            box(COLORS["secondary_text"], x - 13, 222, 26, 26, 13)
        for i, (name, _t) in enumerate(self.load):
            newest = i == len(self.load) - 1 and self.scrap is None
            x = 26 + (i % 5) * 122
            y = 128 - (i // 5) * 78 - ((1 - self.t) * 90 if newest else 0)
            box(COLORS["elevated"], x, y, 118, 76)
            draw_steel(p, QRectF(x + 9, y + 2, 100, 60), kind_of(name))
            p.setPen(QColor(COLORS["text"]))
            p.drawText(QRectF(x, y + 60, 118, 16), Qt.AlignCenter, name[:18])
        box(COLORS["border"], 815, 205, 70, 58)
        box(COLORS["orange"], 810, 198, 80, 10, 3)
        p.setPen(QColor(COLORS["text"]))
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
                set_button_variant(
                    button, "primary" if text == "Load on truck" else "danger"
                )
                button.clicked.connect(action)
                controls.addWidget(button)
        self.view = TruckView()
        self.items = QListWidget(maximumHeight=110)
        self.items.setObjectName("truckItemList")
        self.meter = QLabel("0.0 t of 10 t")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["sm"])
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


class MaterialQueryTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.customer_name = user.get("full_name") or "Customer"
        self.queries = []

        self.request_text = QPlainTextEdit()
        self.request_text.setPlaceholderText(
            "Describe your project, what you need, and any known dimensions or requirements."
        )
        self.request_text.setMaximumHeight(130)
        self.request_text.setMinimumHeight(96)
        send_button = QPushButton("Send query to admin")
        set_button_variant(send_button, "primary")
        connect_busy(send_button, self.submit_query, "Sending query...")

        self.query_table = ResizableTableWidget(0, 3)
        self.query_table.setHorizontalHeaderLabels(["Your request", "Submitted", "Status"])
        self.query_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.query_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.query_table.setAlternatingRowColors(True)
        self.query_table.verticalHeader().setVisible(False)
        self.query_table.itemSelectionChanged.connect(self.update_download_button)

        self.download_button = QPushButton("Download quotation PDF")
        set_button_variant(self.download_button, "secondary")
        self.download_button.setEnabled(False)
        self.download_button.clicked.connect(self.download_quotation)
        refresh_button = QPushButton("Refresh")
        set_button_variant(refresh_button, "tertiary")
        refresh_button.clicked.connect(self.refresh)

        request_group = QGroupBox("Project requirements")
        request_layout = QVBoxLayout(request_group)
        request_layout.setSpacing(SPACING["sm"])
        request_hint = QLabel(
            "Share the material and dimensions you need. The admin team can respond "
            "with a quotation."
        )
        request_hint.setObjectName("mutedText")
        request_hint.setWordWrap(True)
        request_layout.addWidget(request_hint)
        request_layout.addWidget(self.request_text)
        request_actions = QHBoxLayout()
        request_actions.addStretch()
        request_actions.addWidget(send_button)
        request_layout.addLayout(request_actions)

        query_group = QGroupBox("Requests and quotations")
        query_layout = QVBoxLayout(query_group)
        query_layout.setSpacing(SPACING["sm"])
        self.query_count = QLabel("Your submitted requests")
        self.query_count.setObjectName("mutedText")
        self.empty_note = QLabel("Your submitted requests will appear here.")
        self.empty_note.setObjectName("tableEmptyState")
        self.empty_note.setAlignment(Qt.AlignCenter)
        query_layout.addWidget(self.query_count)
        query_layout.addWidget(self.empty_note)
        query_layout.addWidget(self.query_table, 1)

        actions = QHBoxLayout()
        actions.addWidget(self.download_button)
        actions.addStretch()
        actions.addWidget(refresh_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        layout.addWidget(request_group)
        layout.addWidget(query_group, 1)
        layout.addLayout(actions)
        self.refresh()

    def submit_query(self):
        text = self.request_text.toPlainText().strip()
        if not text:
            QMessageBox.information(
                self, "Material query", "Describe what you are planning to make first."
            )
            return
        try:
            quotations.submit_query(text)
        except Exception as e:
            QMessageBox.warning(self, "Could not send query", str(e))
            return
        self.request_text.clear()
        self.refresh()
        QMessageBox.information(
            self, "Query sent", "Your project request has been sent to the admin."
        )

    def refresh(self):
        try:
            self.queries = quotations.list_customer_queries()
        except Exception as e:
            QMessageBox.warning(self, "Could not load your queries", str(e))
            self.query_count.setText("Requests could not be loaded.")
            self.empty_note.setText("Could not load requests. Try refreshing.")
            self.empty_note.show()
            return
        self.query_count.setText(
            f"{len(self.queries)} request{'s' if len(self.queries) != 1 else ''}"
        )
        self.empty_note.setText("No material requests yet.")
        self.empty_note.setVisible(not self.queries)
        self.query_table.setRowCount(len(self.queries))
        for row_index, query in enumerate(self.queries):
            status = (
                "Quotation ready" if query.get("quotation")
                else "Waiting for admin"
            )
            values = [
                query["request_text"],
                str(query.get("created_at") or "")[:10],
                status,
            ]
            for column, value in enumerate(values):
                item = (
                    status_item(value) if column == 2
                    else QTableWidgetItem(str(value))
                )
                self.query_table.setItem(row_index, column, item)
        self.download_button.setEnabled(False)

    def update_download_button(self):
        selected = self.query_table.selectionModel().selectedRows()
        has_quotation = (
            bool(selected)
            and self.queries[selected[0].row()].get("quotation") is not None
        )
        self.download_button.setEnabled(has_quotation)

    def download_quotation(self):
        selected = self.query_table.selectionModel().selectedRows()
        if not selected:
            return
        query = self.queries[selected[0].row()]
        quotation = query.get("quotation")
        if not quotation:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save quotation", f"quotation_{quotation['id']}.pdf", "PDF (*.pdf)"
        )
        if not path:
            return
        try:
            build_quotation_pdf(query, quotation, self.customer_name, path)
        except Exception as e:
            QMessageBox.warning(self, "Could not create quotation PDF", str(e))
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            QMessageBox.information(
                self, "Quotation saved", "The PDF was saved, but could not be opened automatically."
            )


class CalculatorLauncher(QWidget):
    def __init__(self):
        super().__init__()
        self.dialog = None
        button = QPushButton("Open Weight Calculator")
        set_button_variant(button, "primary")
        button.clicked.connect(self.open)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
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
            area = QScrollArea(widgetResizable=True)
            area.setWidget(CalculatorWidget())
            QVBoxLayout(self.dialog).addWidget(area)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def hideEvent(self, event):
        # Leaving the calculator section also closes its popup.
        if self.dialog and not event.spontaneous():
            self.dialog.close()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if not event.spontaneous():
            self.open()
