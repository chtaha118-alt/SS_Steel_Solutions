"""Customer dashboard, tracking, cart, ledger, feedback and notifications."""
from PySide6.QtCore import Qt, QRectF, QTimer, QDateTime, Signal
from PySide6.QtGui import QPainter, QColor, QDesktopServices, QPen, QFont
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QComboBox, QDoubleSpinBox, QTableWidgetItem, QFileDialog, QMessageBox,
    QPlainTextEdit, QAbstractItemView, QFrame, QHeaderView, QGroupBox,
)
from core import invoices, orders, stock
from core.supabase_client import supabase
from ui.extras import CargoTruck
from ui.animations import connect_busy, set_action_enabled
from ui.sounds import play
from ui.resizable_table import ResizableTableWidget
from ui.theme import COLORS, SPACING, set_button_variant
from ui.table_helpers import numeric_item, status_item
from reports.invoice_pdf import build_invoice_pdf

STAGES = ["pending", "approved", "prepared", "delivered"]
ORDER_STATUSES = (
    ("pending", "Pending", "warning"),
    ("approved", "Approved", "success"),
    ("prepared", "Prepared", "steel"),
    ("delivered", "Delivered", "success"),
    ("completed", "Completed", "success"),
    ("rejected", "Rejected", "danger"),
    ("cancelled", "Cancelled", "danger"),
)


def table(headers):
    t = ResizableTableWidget(0, len(headers))
    t.setMinimumHeight(180)
    t.setHorizontalHeaderLabels(headers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    return t


def fill(t, rows):
    t.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            t.setItem(r, c, QTableWidgetItem(str(value)))


def button(text, action, variant="secondary", busy_text=None):
    b = QPushButton(text)
    set_button_variant(b, variant)
    if busy_text:
        connect_busy(b, action, busy_text)
    else:
        b.clicked.connect(action)
    return b


def amounts(order):
    inv = order.get("invoice")
    if not inv:
        return 0.0, 0.0, 0.0
    paid = inv["advance_paid"] + inv["balance_paid"]
    return float(inv["total"]), paid, max(float(inv["total"]) - paid, 0)


class Chart(QWidget):
    """Orders by status."""
    def __init__(self):
        super().__init__()
        self.setObjectName("customerStatusOverview")
        self.setMinimumHeight(145)
        self.counts = {}
        self.total_orders = 0
        self.tiles = {}
        self.count_labels = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(SPACING["sm"])
        grid.setVerticalSpacing(SPACING["sm"])
        for index, (status, label, tone) in enumerate(ORDER_STATUSES):
            tile = QFrame()
            tile.setObjectName("customerStatusTile")
            tile.setProperty("statusTone", tone)
            tile.setToolTip(f"Orders currently {label.lower()}")
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(SPACING["sm"], SPACING["sm"], SPACING["sm"], SPACING["sm"])
            tile_layout.setSpacing(SPACING["xs"])
            count = QLabel("0")
            count.setObjectName("customerStatusCount")
            title = QLabel(label)
            title.setObjectName("customerStatusLabel")
            tile_layout.addWidget(count)
            tile_layout.addWidget(title)
            grid.addWidget(tile, index // 4, index % 4)
            self.tiles[status] = tile
            self.count_labels[status] = count
        self.empty_state = QLabel("Orders and their current status will appear here.")
        self.empty_state.setObjectName("customerStatusEmpty")
        self.empty_state.setAlignment(Qt.AlignCenter)
        grid.addWidget(self.empty_state, 0, 0, 2, 4)
        self.set_counts({})

    def set_counts(self, counts, total_orders=0):
        self.counts = counts
        self.total_orders = total_orders
        for status, label in self.count_labels.items():
            label.setText(f"{counts.get(status, 0):,}")
        has_orders = total_orders > 0
        self.empty_state.setVisible(not has_orders)
        for tile in self.tiles.values():
            tile.setVisible(has_orders)


class Progress(QWidget):
    """Order milestones with a distinct state for closed orders."""
    def __init__(self):
        super().__init__()
        self.setObjectName("orderProgress")
        self.setMinimumSize(480, 126)
        self.stage = None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        margin = 52
        step = max(1, (self.width() - margin * 2) / 3)
        line_y = 67
        current = (
            STAGES.index(self.stage) if self.stage in STAGES
            else len(STAGES) - 1 if self.stage == "completed"
            else -1
        )
        closed = self.stage in ("rejected", "cancelled")
        if self.stage:
            p.setPen(QColor(COLORS["danger"] if closed else COLORS["secondary_text"]))
            p.setFont(self._font(9, QFont.DemiBold))
            label = self.stage.replace("_", " ").title()
            p.drawText(
                QRectF(margin, 4, self.width() - margin * 2, 22),
                Qt.AlignCenter, f"Current status  ·  {label}",
            )
        for i, s in enumerate(STAGES):
            x = margin + i * step
            if i:
                segment_colour = (
                    COLORS["success"] if i <= current and not closed
                    else COLORS["border"]
                )
                p.setPen(QPen(QColor(segment_colour), 4, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(int(x - step), line_y, int(x), line_y)
            colour = (
                COLORS["danger"] if closed and i == 0
                else COLORS["success"] if i < current or (self.stage == "completed" and i == current)
                else COLORS["orange"] if i == current and not closed
                else COLORS["border"]
            )
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(colour))
            p.drawEllipse(QRectF(x - 9, line_y - 9, 18, 18))
            if i < current and not closed:
                p.setBrush(QColor(COLORS["background"]))
                p.drawEllipse(QRectF(x - 3, line_y - 3, 6, 6))
            p.setPen(QColor(
                COLORS["text"] if i <= current and not closed else COLORS["secondary_text"]
            ))
            p.setFont(self._font(8, QFont.DemiBold if i == current else QFont.Normal))
            p.drawText(
                QRectF(x - 52, line_y + 17, 104, 22),
                Qt.AlignCenter, s.title(),
            )
        if current >= 0 and not closed and self.stage != "completed":
            x = margin + current * step
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLORS["elevated"]))
            p.drawRoundedRect(QRectF(x - 15, 34, 30, 18), 4, 4)
            p.setBrush(QColor(COLORS["steel_blue"]))
            p.drawRoundedRect(QRectF(x + 8, 39, 13, 13), 3, 3)
            p.setBrush(QColor(COLORS["text"]))
            p.drawEllipse(QRectF(x - 10, 49, 8, 8))
            p.drawEllipse(QRectF(x + 8, 49, 8, 8))

    @staticmethod
    def _font(size, weight):
        font = QFont("Segoe UI", size)
        font.setWeight(weight)
        return font


class Dashboard(QWidget):
    """Summary, chart, tracking and reorder."""
    navigate_requested = Signal(str)

    def __init__(self, user_id, user_name="Customer"):
        super().__init__()
        self.user_id, self.user_name = user_id, user_name
        self.rows, self.visible_rows, self.seen = [], [], None
        self.welcome = QLabel(f"Welcome back, {user_name}")
        self.welcome.setObjectName("customerDashboardWelcome")
        self.description = QLabel(
            "A clear view of your orders, balances and delivery progress."
        )
        self.description.setObjectName("mutedText")
        self.summary = QLabel("Waiting for the latest account information.")
        self.summary.setObjectName("dashboardStatus")
        self.summary.setWordWrap(True)
        self.total_orders_value = self._metric("Total orders", "steel")
        self.balance_orders_value = self._metric("Orders with balance", "warning")
        self.outstanding_value = self._metric("Outstanding (PKR)", "orange")
        self.summary_cards = self._metric_cards()
        self.chart, self.progress = Chart(), Progress()
        self.track_label = QLabel("Select an order to see its current stage.")
        self.track_label.setObjectName("dashboardPanelSubtitle")
        self.table = table([
            "Order #", "Products", "Quantity (kg)", "Status",
            "Paid (PKR)", "Outstanding (PKR)",
        ])
        self.table.setMinimumHeight(210)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.itemSelectionChanged.connect(self.track)
        self.refresh_button = button(
            "Refresh", self.refresh, "secondary", "Refreshing..."
        )
        self.refresh_status = QLabel()
        self.refresh_status.setObjectName("dashboardStatus")
        browse_button = button(
            "Browse catalog",
            lambda: self.navigate_requested.emit("Catalog"),
            "tertiary",
        )
        cart_button = button(
            "View cart",
            lambda: self.navigate_requested.emit("Cart"),
            "tertiary",
        )
        self.reorder_button = button(
            "Reorder selected", self.reorder, "primary", "Placing order..."
        )
        self.reorder_button.setEnabled(False)
        actions = QHBoxLayout()
        actions.addWidget(self.refresh_button)
        actions.addWidget(self.refresh_status, 1)
        actions.addWidget(browse_button)
        actions.addWidget(cart_button)
        actions.addWidget(self.reorder_button)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["sm"])
        header = QVBoxLayout()
        header.setSpacing(SPACING["xs"])
        header.addWidget(self.welcome)
        header.addWidget(self.description)
        lay.addLayout(header)
        lay.addWidget(self.summary_cards)
        lay.addWidget(self.summary)
        status_panel = self._panel("Order status", "Current count by actual order state.")
        status_panel.layout().addWidget(self.chart)
        lay.addWidget(status_panel)
        tracking_panel = self._panel("Order tracking", "Progress for the selected recent order.")
        tracking_panel.layout().addWidget(self.track_label)
        tracking_panel.layout().addWidget(self.progress)
        lay.addWidget(tracking_panel)
        orders_panel = self._panel("Recent orders", "Your newest orders appear first.")
        orders_panel.layout().addWidget(self.table)
        lay.addWidget(orders_panel, 1)
        lay.addLayout(actions)
        self.timer = QTimer(self, interval=30000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    @staticmethod
    def _panel(title, subtitle):
        panel = QFrame()
        panel.setObjectName("customerPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["sm"])
        heading = QLabel(title)
        heading.setObjectName("dashboardPanelTitle")
        description = QLabel(subtitle)
        description.setObjectName("dashboardPanelSubtitle")
        layout.addWidget(heading)
        layout.addWidget(description)
        return panel

    @staticmethod
    def _metric(label, tone):
        value = QLabel("—")
        value.setObjectName("customerMetricValue")
        value.setProperty("metricTone", tone)
        value.setMinimumWidth(100)
        return value

    def _metric_cards(self):
        frame = QWidget()
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["sm"])
        for title, value, tone in (
            ("Total orders", self.total_orders_value, "steel"),
            ("Orders with balance", self.balance_orders_value, "warning"),
            ("Outstanding balance", self.outstanding_value, "orange"),
        ):
            card = QFrame()
            card.setObjectName("customerMetricCard")
            card.setProperty("metricTone", tone)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(SPACING["md"], SPACING["sm"], SPACING["md"], SPACING["sm"])
            card_layout.setSpacing(SPACING["xs"])
            label = QLabel(title)
            label.setObjectName("customerMetricLabel")
            if title == "Outstanding balance":
                value.setText("PKR —")
            card_layout.addWidget(label)
            card_layout.addWidget(value)
            layout.addWidget(card, 1)
        return frame

    def refresh(self):
        try:
            self.rows = orders.list_customer_orders(self.user_id)
        except Exception as e:
            self.summary.setProperty("errorState", True)
            self.summary.setText(f"Could not load orders: {e}")
            self.summary.style().unpolish(self.summary)
            self.summary.style().polish(self.summary)
            self.refresh_status.setText("Refresh failed")
            return
        money = [amounts(o) for o in self.rows]
        waiting = sum(1 for m in money if m[2] > 0.009)
        self.total_orders_value.setText(f"{len(self.rows):,}")
        self.balance_orders_value.setText(f"{waiting:,}")
        self.outstanding_value.setText(
            f"PKR {sum(m[2] for m in money):,.2f}"
        )
        self.summary.setProperty("errorState", False)
        self.summary.setText("Account data refreshed from your current order records.")
        self.summary.style().unpolish(self.summary)
        self.summary.style().polish(self.summary)
        self.refresh_status.setText(
            f"Updated {QDateTime.currentDateTime().toString('h:mm AP')}"
        )
        counts = {
            key: sum(order.get("status") == key for order in self.rows)
            for key, _label, _tone in ORDER_STATUSES
        }
        self.chart.set_counts(counts, len(self.rows))
        self.visible_rows = self.rows[:6]
        visible_money = [amounts(order) for order in self.visible_rows]
        self.table.clearSelection()
        self.table.setRowCount(len(self.visible_rows))
        for row, (order, values) in enumerate(zip(self.visible_rows, visible_money)):
            items = order.get("items") or []
            product = (
                ", ".join(item.get("product_name", "Product") for item in items)
                if items else order.get("product_name", "")
            )
            columns = [
                str(order["id"]),
                product,
                f"{float(order.get('quantity_kg') or 0):,.3f}",
                order.get("status", ""),
                f"{values[1]:,.2f}",
                f"{values[2]:,.2f}",
            ]
            for column, value in enumerate(columns):
                if column in (0, 2, 4, 5):
                    item = numeric_item(value, emphasize=column == 5)
                elif column == 3:
                    item = status_item(value)
                else:
                    item = QTableWidgetItem(str(value))
                self.table.setItem(row, column, item)
        self.progress.stage = self.rows[0].get("status") if self.rows else None
        self.track_label.setText(
            f"Tracking order #{self.rows[0]['id']}."
            if self.rows else "Select an order to see its current stage."
        )
        self.reorder_button.setEnabled(False)
        self.progress.update()
        now = {o["id"]: (o["status"], amounts(o)[1]) for o in self.rows}
        if self.seen is not None:
            news = [f"Order {i}: {s}, paid PKR {paid:,.0f}" for i, (s, paid) in now.items()
                    if i in self.seen and self.seen[i] != (s, paid)]
            if news:
                play("notify")
                QMessageBox.information(self.window(), "Notification", "\n".join(news))
        self.seen = now

    def selected(self):
        r = self.table.currentRow()
        return self.visible_rows[r] if 0 <= r < len(self.visible_rows) else None

    def track(self):
        o = self.selected()
        if o:
            self.progress.stage = o.get("status")
            self.track_label.setText(f"Tracking order #{o['id']}.")
            self.progress.update()
        self.reorder_button.setEnabled(o is not None)

    def reorder(self):
        o = self.selected()
        if not o:
            return
        items = o.get("items") or ([{
            "product_id": o.get("product_id"),
            "quantity_kg": o.get("quantity_kg"),
        }] if o.get("product_id") else [])
        if not items:
            QMessageBox.warning(self, "Reorder", "This order has no item details to reorder.")
            return
        description = "\n".join(
            f"{item.get('product_name', 'Product')}: "
            f"{float(item['quantity_kg']):,.3f} kg"
            for item in items
        )
        if QMessageBox.question(
                self, "Reorder", f"Place these items again?\n\n{description}"
        ) != QMessageBox.Yes:
            return
        try:
            orders.place_cart_order(items)
        except Exception as e:
            QMessageBox.warning(self, "Reorder", str(e))
            return
        self.refresh()


class Cart(QWidget):
    def __init__(self):
        super().__init__()
        self.items = []
        self.truck = CargoTruck(interactive=False)
        self.product = QComboBox()
        self.kg = QDoubleSpinBox(minimum=1, maximum=1_000_000, value=1000, suffix=" kg")
        self.product.setMinimumWidth(240)
        self.product.currentIndexChanged.connect(self.update_product_note)
        self.product_note = QLabel("Current product price and available stock.")
        self.product_note.setObjectName("mutedText")
        self.product_note.setWordWrap(True)
        self.item_table = ResizableTableWidget(0, 6)
        self.item_table.setObjectName("cartItemsTable")
        self.item_table.setHorizontalHeaderLabels([
            "Product", "Specification", "Quantity (kg)", "Price / kg (PKR)",
            "Subtotal (PKR)", "Action",
        ])
        self.item_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.item_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.item_table.setAlternatingRowColors(True)
        self.item_table.setSortingEnabled(False)
        self.item_table.verticalHeader().setVisible(False)
        self.item_table.setMinimumHeight(180)
        self.item_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        for column, width in enumerate((115, 120, 90, 105, 110, 72)):
            self.item_table.setColumnWidth(column, width)
        self.item_table.itemSelectionChanged.connect(self.update_remove_button)
        self.item_empty_note = QLabel("Your cart is empty. Add steel products to begin.")
        self.item_empty_note.setObjectName("tableEmptyState")
        self.item_empty_note.setAlignment(Qt.AlignCenter)
        self.total = QLabel("Cart: 0 items | Total: PKR 0")
        self.total.setObjectName("cartTotal")
        self.item_count = QLabel("0 line items")
        self.item_count.setObjectName("dashboardPanelSubtitle")
        self.cart_message = QLabel("Add catalog products or select one here to begin.")
        self.cart_message.setObjectName("dashboardPanelSubtitle")
        self.cart_message.setWordWrap(True)
        self.remove_button = button("Remove selected", self.remove, "danger")
        self.remove_button.setEnabled(False)
        self.place_button = button(
            "Place combined order", self.place, "primary", "Placing order..."
        )
        self.place_button.setEnabled(False)
        self.place_button.setMinimumHeight(42)
        add_button = button("Add selected product", self.add, "secondary")
        top = QHBoxLayout()
        top.addWidget(self.product, 1)
        top.addWidget(self.kg)
        top.addWidget(add_button)

        item_panel = QFrame()
        item_panel.setObjectName("customerPanel")
        item_layout = QVBoxLayout(item_panel)
        item_layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        item_layout.setSpacing(SPACING["sm"])
        item_title = QLabel("Items in your cart")
        item_title.setObjectName("dashboardPanelTitle")
        item_layout.addWidget(item_title)
        item_layout.addWidget(self.item_empty_note)
        item_layout.addWidget(self.item_table, 1)
        item_actions = QHBoxLayout()
        item_actions.addWidget(self.remove_button)
        item_actions.addWidget(self.cart_message, 1)
        item_layout.addLayout(item_actions)

        summary_panel = QFrame()
        summary_panel.setObjectName("cartSummaryPanel")
        summary_layout = QVBoxLayout(summary_panel)
        summary_layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        summary_layout.setSpacing(SPACING["sm"])
        summary_title = QLabel("Order summary")
        summary_title.setObjectName("dashboardPanelTitle")
        note = QLabel("Product rates are refreshed before order placement.")
        note.setObjectName("mutedText")
        note.setWordWrap(True)
        summary_details = QVBoxLayout()
        summary_details.setSpacing(SPACING["xs"])
        summary_details.addWidget(summary_title)
        summary_details.addWidget(self.item_count)
        summary_total = QVBoxLayout()
        summary_total.setSpacing(SPACING["xs"])
        summary_total.addWidget(self.total)
        summary_total.addWidget(note)
        summary_layout.addLayout(summary_details, 1)
        summary_layout.addLayout(summary_total, 2)
        summary_layout.addWidget(self.place_button)

        cart_body = QVBoxLayout()
        cart_body.setSpacing(SPACING["md"])
        cart_body.addWidget(item_panel, 1)
        cart_body.addWidget(summary_panel)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["md"])
        lay.addLayout(top)
        lay.addWidget(self.product_note)
        lay.addLayout(cart_body, 1)
        truck_title = QLabel("Cargo load preview")
        truck_title.setObjectName("dashboardPanelTitle")
        lay.addWidget(truck_title)
        lay.addWidget(self.truck)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_products()

    def refresh_products(self):
        selected = self.product.currentData()
        selected_id = selected.get("id") if selected else None
        try:
            products = stock.list_products()
        except Exception as e:
            QMessageBox.warning(self, "Cart", f"Could not load current products and rates:\n{e}")
            return False

        products_by_id = {product["id"]: product for product in products}
        updated_items = []
        for product, quantity in self.items:
            latest = products_by_id.get(product["id"])
            if latest is None:
                QMessageBox.warning(
                    self, "Cart", f"{product['name']} is no longer available. Remove it to continue."
                )
                return False
            updated_items.append((latest, quantity))

        self.product.clear()
        for product in products:
            self.product.addItem(self._product_label(product), product)
        self.items = updated_items
        if selected_id is not None:
            for index, product in enumerate(products):
                if product["id"] == selected_id:
                    self.product.setCurrentIndex(index)
                    break
        self.sync()
        return True

    @staticmethod
    def _product_label(product):
        details = [
            product.get("size_label"),
            product.get("grade"),
            f"PKR {float(product.get('price_per_kg') or 0):,.2f}/kg",
            f"{float(product.get('stock_kg') or 0):,.3f} kg available",
        ]
        return f"{product['name']}  ·  " + "  |  ".join(
            str(detail) for detail in details if detail
        )

    def update_product_note(self):
        product = self.product.currentData()
        if not product:
            self.product_note.setText("No products are currently available.")
            return
        self.product_note.setText(
            f"Current rate: PKR {float(product.get('price_per_kg') or 0):,.2f} / kg"
            f"    ·    Available: {float(product.get('stock_kg') or 0):,.3f} kg"
        )

    def add(self):
        product = self.product.currentData()
        if not product:
            QMessageBox.information(self, "Cart", "No products are available to add.")
            return
        self._append_item(product, self.kg.value())

    def add_catalog_product(self, product_id, quantity):
        if not self.refresh_products():
            return False
        product = next(
            (
                self.product.itemData(index)
                for index in range(self.product.count())
                if self.product.itemData(index).get("id") == product_id
            ),
            None,
        )
        if product is None:
            QMessageBox.information(
                self, "Cart", "That product is no longer available. Refresh the catalog."
            )
            return False
        if quantity <= 0:
            QMessageBox.information(self, "Cart", "Enter a quantity greater than zero.")
            return False
        self._append_item(product, quantity)
        return True

    def _append_item(self, product, quantity):
        self.items.append((product, quantity))
        self.cart_message.setText(
            f"Added {product['name']} · {quantity:,.3f} kg."
        )
        self.sync()

    def remove(self):
        selected = self.item_table.selectionModel().selectedRows()
        index = selected[0].row() if selected else self.truck.items.currentRow()
        if 0 <= index < len(self.items):
            self._remove_index(index)

    def _remove_index(self, index):
        if not 0 <= index < len(self.items):
            return
        removed, _ = self.items.pop(index)
        self.sync(scrap=removed["name"])
        self.cart_message.setText(f"Removed {removed['name']} from your cart.")

    def update_remove_button(self):
        self.remove_button.setEnabled(
            bool(self.item_table.selectionModel().selectedRows())
        )

    def sync(self, scrap=None):
        rows = [(x["name"], kg, round(kg * float(x["price_per_kg"]), 2)) for x, kg in self.items]
        self.total.setText(
            f"Cart: {len(self.items)} items | Total: PKR {sum(r[2] for r in rows):,.2f}"
        )
        self.item_count.setText(
            f"{len(self.items)} line item{'s' if len(self.items) != 1 else ''}"
        )
        set_action_enabled(self.place_button, bool(self.items))
        self.item_table.clearSelection()
        self.item_table.setRowCount(len(self.items))
        self.item_empty_note.setVisible(not self.items)
        for index, (product, quantity) in enumerate(self.items):
            specification = " · ".join(
                str(value) for value in (
                    product.get("category"), product.get("size_label"), product.get("grade")
                ) if value
            ) or "—"
            values = (
                product["name"],
                specification,
                f"{quantity:,.3f}",
                f"{float(product['price_per_kg']):,.2f}",
                f"{round(quantity * float(product['price_per_kg']), 2):,.2f}",
            )
            for column, value in enumerate(values):
                item = numeric_item(
                    value, emphasize=column in (3, 4)
                ) if column in (2, 3, 4) else QTableWidgetItem(str(value))
                if column == 1:
                    item.setToolTip(str(value))
                self.item_table.setItem(index, column, item)
            remove = button(
                "Remove",
                lambda checked=False, row=index: self._remove_index(row),
                "danger",
            )
            self.item_table.setCellWidget(index, 5, remove)
            self.item_table.setRowHeight(index, 42)
        self.update_remove_button()
        self.truck.load_cart(
            [(x["name"], kg / 1000) for x, kg in self.items], scrap=scrap
        )

    def place(self):
        if not self.items:
            QMessageBox.information(self, "Cart", "Add at least one item first.")
            return
        if not self.refresh_products():
            return
        items = [
            {"product_id": product["id"], "quantity_kg": kg}
            for product, kg in self.items
        ]
        try:
            order_id = orders.place_cart_order(items)
        except Exception as e:
            QMessageBox.warning(self, "Could not place order", str(e))
            return
        self.items.clear()
        self.sync()
        order_reference = f" #{order_id}" if order_id else ""
        QMessageBox.information(
            self, "Order placed",
            f"One combined order{order_reference} was placed "
            "for admin approval.",
        )


class OrderHistory(QWidget):
    def __init__(self, user_id):
        super().__init__()
        self.user_id, self.rows = user_id, []
        self.history = table([
            "Order", "Invoice", "Product", "Quantity (kg)", "Invoice total (PKR)", "Order date",
        ])
        self.history.itemSelectionChanged.connect(self.update_invoice_button)
        self.history.setMinimumHeight(230)
        self.count_label = QLabel("Completed orders")
        self.count_label.setObjectName("dashboardPanelSubtitle")
        self.empty_message = QLabel(
            "Completed, dispatched, fully paid orders will appear here."
        )
        self.empty_message.setObjectName("customerStatusEmpty")
        self.empty_message.setWordWrap(True)
        self.save_invoice_button = QPushButton("Save final invoice PDF")
        set_button_variant(self.save_invoice_button, "primary")
        self.save_invoice_button.setEnabled(False)
        connect_busy(
            self.save_invoice_button, self.save_invoice_pdf, "Preparing invoice..."
        )
        refresh_button = button(
            "Refresh", self.refresh, "tertiary", "Refreshing..."
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["md"])
        title = QLabel("Completed order records")
        title.setObjectName("dashboardPanelTitle")
        description = QLabel(
            "Download the final invoice for delivered orders with fully paid balances."
        )
        description.setObjectName("mutedText")
        lay.addWidget(title)
        lay.addWidget(description)
        lay.addWidget(self.count_label)
        lay.addWidget(self.history, 1)
        lay.addWidget(self.empty_message)
        actions = QHBoxLayout()
        actions.addWidget(self.save_invoice_button)
        actions.addStretch()
        actions.addWidget(refresh_button)
        lay.addLayout(actions)
        self.refresh()

    def refresh(self):
        try:
            self.rows = [
                order for order in orders.list_customer_orders(self.user_id)
                if self.is_final_paid_order(order)
            ]
        except Exception as e:
            QMessageBox.warning(self, "Order History", str(e))
            return
        self.count_label.setText(
            f"{len(self.rows)} completed order{'s' if len(self.rows) != 1 else ''}"
        )
        fill(self.history, [
            (
                order["id"],
                order["invoice"]["id"],
                order.get("product_name", ""),
                f"{float(order['quantity_kg']):,.3f}",
                f"{float(order['invoice']['total']):,.2f}",
                str(order.get("created_at") or "")[:10],
            )
            for order in self.rows
        ])
        self.empty_message.setVisible(not self.rows)
        self.save_invoice_button.setEnabled(False)

    @staticmethod
    def is_final_paid_order(order):
        if order.get("status") != "delivered":
            return False
        invoice = order.get("invoice")
        if not invoice:
            return False
        total = round(float(invoice.get("total") or 0), 2)
        paid = round(
            float(invoice.get("advance_paid") or 0)
            + float(invoice.get("balance_paid") or 0),
            2,
        )
        return total > 0 and paid >= total

    def update_invoice_button(self):
        self.save_invoice_button.setEnabled(
            bool(self.history.selectionModel().selectedRows())
        )

    def save_invoice_pdf(self):
        selected = self.history.selectionModel().selectedRows()
        if not selected:
            return
        order = self.rows[selected[0].row()]
        invoice_id = order["invoice"]["id"]
        path, _ = QFileDialog.getSaveFileName(
            self, "Save final invoice", f"invoice_{invoice_id}.pdf", "PDF (*.pdf)"
        )
        if not path:
            return
        try:
            build_invoice_pdf(invoices.get_invoice(invoice_id), path)
        except Exception as e:
            QMessageBox.warning(self, "Could not save final invoice", str(e))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class Feedback(QWidget):
    """Customer sends messages; admin replies. Needs supabase/feedback.sql."""
    def __init__(self, admin=False):
        super().__init__()
        self.admin, self.rows = admin, []
        self.table = table((["Customer"] if admin else []) + ["Message", "Reply"])
        self.table.setMinimumHeight(220)
        self.empty_note = QLabel("No feedback messages yet.")
        self.empty_note.setObjectName("tableEmptyState")
        self.empty_note.setAlignment(Qt.AlignCenter)
        self.text = QPlainTextEdit(maximumHeight=90)
        self.text.setPlaceholderText("Reply to selected message" if admin else "Write your complaint or feedback")
        self.text.setMinimumHeight(76)
        self.status_note = QLabel(
            "Select a customer message to reply." if admin
            else "Your feedback is visible to the admin team."
        )
        self.status_note.setObjectName("mutedText")
        prompt_group = QGroupBox("Your reply" if admin else "Share feedback")
        prompt_layout = QVBoxLayout(prompt_group)
        prompt_layout.setSpacing(SPACING["sm"])
        prompt_layout.addWidget(self.status_note)
        prompt_layout.addWidget(self.text)
        send_button = button(
            "Send reply" if admin else "Send feedback",
            self.send,
            "primary",
            "Sending...",
        )
        prompt_actions = QHBoxLayout()
        prompt_actions.addStretch()
        prompt_actions.addWidget(send_button)
        prompt_layout.addLayout(prompt_actions)
        self.refresh_button = button("Refresh", self.refresh, "tertiary")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        lay.setSpacing(SPACING["md"])
        title = QLabel("Customer feedback" if admin else "Feedback and support")
        title.setObjectName("dashboardPanelTitle")
        description = QLabel(
            "Review customer messages and respond." if admin
            else "Send a complaint or suggestion to the SS Steel Solutions team."
        )
        description.setObjectName("mutedText")
        lay.addWidget(title)
        lay.addWidget(description)
        lay.addWidget(self.table)
        lay.addWidget(self.empty_note)
        lay.addWidget(prompt_group)
        refresh_actions = QHBoxLayout()
        refresh_actions.addStretch()
        refresh_actions.addWidget(self.refresh_button)
        lay.addLayout(refresh_actions)

    def refresh(self):
        try:
            self.rows = supabase.table("feedback").select("*").order("id", desc=True).execute().data
        except Exception as e:
            self.status_note.setText(
                f"Feedback could not be loaded. Check that feedback is configured: {e}"
            )
            self.empty_note.setText("Feedback could not be loaded.")
            self.empty_note.show()
            return
        values = [[r["message"], r.get("reply") or ""] for r in self.rows]
        if self.admin:
            names = self.customer_names()
            values = [[names.get(r["user_id"], "Unknown customer")] + row
                      for r, row in zip(self.rows, values)]
        fill(self.table, values)
        self.empty_note.setText("No feedback messages yet.")
        self.empty_note.setVisible(not self.rows)
        self.status_note.setText(
            "Select a customer message to reply." if self.admin
            else "Your feedback is visible to the admin team."
        )

    def customer_names(self):
        ids = list({r["user_id"] for r in self.rows})
        if not ids:
            return {}
        try:
            profiles = (supabase.table("profiles").select("id,full_name,email")
                        .in_("id", ids).execute().data)
        except Exception as e:
            QMessageBox.warning(self, "Feedback", f"Could not load customer names:\n{e}")
            return {}
        return {p["id"]: f"{p.get('full_name') or ''} ({p.get('email') or ''})" for p in profiles}

    def send(self):
        text, r = self.text.toPlainText().strip(), self.table.currentRow()
        if not text:
            QMessageBox.information(
                self, "Feedback", "Write a message before sending."
            )
            self.text.setFocus()
            return
        if self.admin and r < 0:
            QMessageBox.information(
                self, "Feedback", "Select a customer message to reply to."
            )
            return
        try:
            query = supabase.table("feedback")
            if self.admin:
                query.update({"reply": text}).eq("id", self.rows[r]["id"]).execute()
            else:
                query.insert({"message": text}).execute()
        except Exception as e:
            QMessageBox.warning(self, "Feedback", str(e))
            return
        self.text.clear()
        self.refresh()
        if not self.admin:
            self.status_note.setText(
                "Feedback sent successfully. The team can now review your message."
            )
