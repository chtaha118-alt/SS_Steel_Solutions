"""Customer dashboard, tracking, cart, ledger, feedback and notifications."""
from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QPainter, QColor, QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
                               QDoubleSpinBox, QTableWidgetItem, QFileDialog,
                               QMessageBox, QPlainTextEdit, QAbstractItemView)
from core import invoices, orders, stock
from core.supabase_client import supabase
from ui.extras import CargoTruck
from ui.sounds import play
from ui.resizable_table import ResizableTableWidget
from reports.invoice_pdf import build_invoice_pdf

STAGES = ["pending", "approved", "prepared", "delivered"]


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


def button(text, action):
    b = QPushButton(text)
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
        super().__init__(minimumHeight=150)
        self.counts = {}

    def paintEvent(self, _):
        p = QPainter(self)
        top = max(self.counts.values(), default=1) or 1
        w = self.width() / len(STAGES)
        for i, s in enumerate(STAGES):
            n = self.counts.get(s, 0)
            h = (self.height() - 40) * n / top
            p.fillRect(QRectF(i * w + 20, self.height() - 20 - h, w - 40, h), QColor("#ff7a1a"))
            p.setPen(QColor("#e4edf7"))
            p.drawText(QRectF(i * w, self.height() - 18, w, 18), Qt.AlignCenter, f"{s.title()}: {n}")


class Progress(QWidget):
    """Status line with a truck on the current stage."""
    def __init__(self):
        super().__init__(minimumHeight=110)
        self.stage = None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        step = (self.width() - 120) / 3
        current = STAGES.index(self.stage) if self.stage in STAGES else -1
        for i, s in enumerate(STAGES):
            x = 60 + i * step
            colour = QColor("#ff7a1a" if i <= current else "#3a414b")
            if i:
                p.fillRect(QRectF(x - step, 67, step, 5), colour)
            p.setPen(Qt.NoPen)
            p.setBrush(colour)
            p.drawEllipse(QRectF(x - 10, 60, 20, 20))
            p.setPen(QColor("#e4edf7"))
            p.drawText(QRectF(x - 55, 85, 110, 20), Qt.AlignCenter, s.title())
        if current >= 0:
            p.setFont(self.font())
            x = 60 + current * step
            p.fillRect(QRectF(x - 30, 20, 40, 22), QColor("#c9d1da"))
            p.fillRect(QRectF(x + 12, 26, 18, 16), QColor("#8ec9ee"))
            p.setBrush(QColor("#e4edf7"))
            for dx in (-20, 20):
                p.drawEllipse(QRectF(x + dx - 6, 38, 12, 12))


class Dashboard(QWidget):
    """Summary, chart, tracking and reorder."""
    def __init__(self, user_id):
        super().__init__()
        self.user_id, self.rows, self.seen = user_id, [], None
        self.summary = QLabel(styleSheet="font-size:18px;font-weight:bold;color:#ff9a4d", wordWrap=True)
        self.chart, self.progress = Chart(), Progress()
        self.table = table(["Order", "Product", "Kg", "Status", "Paid", "Remaining"])
        self.table.itemSelectionChanged.connect(self.track)
        row = QHBoxLayout()
        row.addWidget(button("Refresh", self.refresh))
        row.addWidget(button("Reorder selected", self.reorder))
        row.addStretch()
        lay = QVBoxLayout(self)
        for w in (self.summary, self.chart, self.progress, self.table):
            lay.addWidget(w)
        lay.addLayout(row)
        self.timer = QTimer(self, interval=30000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def refresh(self):
        try:
            self.rows = orders.list_customer_orders(self.user_id)
        except Exception as e:
            self.summary.setText(f"Could not load orders: {e}")
            return
        money = [amounts(o) for o in self.rows]
        waiting = sum(1 for m in money if m[2] > 0.009)
        self.summary.setText(f"Total orders: {len(self.rows)}    |    Pending payments: {waiting}"
                             f"    |    Remaining: PKR {sum(m[2] for m in money):,.0f}")
        self.chart.counts = {s: sum(o["status"] == s for o in self.rows) for s in STAGES}
        self.chart.update()
        fill(self.table, [(o["id"], o.get("product_name", ""), o["quantity_kg"], o["status"],
                           f"{m[1]:,.0f}", f"{m[2]:,.0f}") for o, m in zip(self.rows, money)])
        self.progress.stage = self.rows[0]["status"] if self.rows else None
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
        return self.rows[r] if 0 <= r < len(self.rows) else None

    def track(self):
        o = self.selected()
        if o:
            self.progress.stage = o["status"]
            self.progress.update()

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
        self.total = QLabel("Cart: 0 items | Total: PKR 0")
        top, bottom = QHBoxLayout(), QHBoxLayout()
        top.addWidget(self.product, 1)
        top.addWidget(self.kg)
        top.addWidget(button("Add selected product", self.add))
        bottom.addWidget(button("Remove selected", self.remove))
        bottom.addStretch()
        bottom.addWidget(self.total)
        bottom.addWidget(button("Place combined order", self.place))
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.truck, 1)
        lay.addLayout(bottom)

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
            self.product.addItem(product["name"], product)
        self.items = updated_items
        if selected_id is not None:
            for index, product in enumerate(products):
                if product["id"] == selected_id:
                    self.product.setCurrentIndex(index)
                    break
        self.sync()
        return True

    def add(self):
        product = self.product.currentData()
        if not product:
            QMessageBox.information(self, "Cart", "No products are available to add.")
            return
        quantity = self.kg.value()
        self.items.append((product, quantity))
        self.sync()
        self.total.setText(
            f"Added {product['name']} ({quantity:,.3f} kg). {self.total.text()}"
        )

    def remove(self):
        index = self.truck.items.currentRow()
        if 0 <= index < len(self.items):
            removed, _ = self.items.pop(index)
            self.sync(scrap=removed["name"])

    def sync(self, scrap=None):
        rows = [(x["name"], kg, round(kg * float(x["price_per_kg"]), 2)) for x, kg in self.items]
        self.total.setText(
            f"Cart: {len(self.items)} items | Total: PKR {sum(r[2] for r in rows):,.2f}"
        )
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
        self.empty_message = QLabel(
            "Completed, dispatched, fully paid orders will appear here."
        )
        self.empty_message.setWordWrap(True)
        self.save_invoice_button = QPushButton("Save final invoice PDF")
        self.save_invoice_button.setEnabled(False)
        self.save_invoice_button.clicked.connect(self.save_invoice_pdf)
        refresh_button = button("Refresh", self.refresh)
        lay = QVBoxLayout(self)
        lay.addWidget(self.history)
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
        self.text = QPlainTextEdit(maximumHeight=90)
        self.text.setPlaceholderText("Reply to selected message" if admin else "Write your complaint or feedback")
        lay = QVBoxLayout(self)
        lay.addWidget(self.table)
        lay.addWidget(self.text)
        lay.addWidget(button("Send", self.send))
        lay.addWidget(button("Refresh", self.refresh))

    def refresh(self):
        try:
            self.rows = supabase.table("feedback").select("*").order("id", desc=True).execute().data
        except Exception as e:
            self.text.setPlaceholderText(f"Feedback is not set up (run supabase/feedback.sql): {e}")
            return
        values = [[r["message"], r.get("reply") or ""] for r in self.rows]
        if self.admin:
            names = self.customer_names()
            values = [[names.get(r["user_id"], "Unknown customer")] + row
                      for r, row in zip(self.rows, values)]
        fill(self.table, values)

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
        if not text or (self.admin and r < 0):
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
