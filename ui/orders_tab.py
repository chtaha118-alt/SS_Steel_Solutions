from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
                               QPushButton, QMessageBox, QAbstractItemView,
                               QComboBox, QDoubleSpinBox, QLabel, QLineEdit, QFileDialog,
                               QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QFormLayout,
                               QTabBar, QGridLayout)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QTextDocument
from PySide6.QtPrintSupport import QPrinter
from html import escape
from core import orders, payments, stock
from ui.customer_profile import CustomerProfileDialog
from ui.animations import connect_busy, set_action_enabled
from ui.resizable_table import ResizableTableWidget
from ui.theme import SPACING, set_button_variant
from ui.table_helpers import format_timestamp, numeric_item, status_item

from ui.steel_art import tooltip


def payment_stage_for_order(status):
    if status == "approved":
        return "advance"
    if status == "prepared":
        return "balance"
    return None


# Admin order sections: (key, title, statuses shown; None means every order).
ORDER_FILTERS = (
    ("pending", "Pending", ("pending",)),
    ("approved", "Approved", ("approved",)),
    ("prepared", "Prepared", ("prepared",)),
    ("delivered", "Delivered", ("delivered", "completed")),
    ("closed", "Rejected / Cancelled", ("rejected", "cancelled")),
    ("all", "All orders", None),
)


def filter_orders(rows, key):
    statuses = next(item[2] for item in ORDER_FILTERS if item[0] == key)
    if statuses is None:
        return list(rows)
    return [row for row in rows if row["status"] in statuses]


def filter_for_status(status):
    return next(
        (key for key, _, statuses in ORDER_FILTERS if statuses and status in statuses),
        "all",
    )


class OrdersTab(QWidget):
    filter_changed = Signal(str)
    orders_changed = Signal()
    payments_requested = Signal()

    def __init__(self, user_id=None, admin=False, can_delete=False):
        super().__init__()
        self.user_id = user_id
        self.admin = admin
        self.can_delete = can_delete
        self.rows = []
        self.all_rows = []
        self.current_filter = "pending" if admin else "all"

        self.table = ResizableTableWidget(0, 9)
        headings = [
            "Order #", "Customer", "Products", "Quantity (kg)",
            "Price / kg (PKR)", "Order total (PKR)", "Status",
            "Payment progress", "Created",
        ]
        self.table.setHorizontalHeaderLabels(headings)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        for column, width in enumerate((60, 110, 145, 82, 95, 110, 88, 145, 120)):
            self.table.setColumnWidth(column, width)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["md"])
        heading = QLabel("Order management" if admin else "My orders")
        heading.setObjectName("sectionTitle")
        description = QLabel(
            "Review customers, order progress and payment status."
            if admin else
            "Track order progress, payment status and invoices."
        )
        description.setObjectName("mutedText")
        layout.addWidget(heading)
        layout.addWidget(description)
        if not admin:
            order_group = QGroupBox("Place an order")
            order_form = QFormLayout(order_group)
            order_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.product = QComboBox()
            self.quantity = QDoubleSpinBox()
            self.quantity.setRange(0.001, 999_999_999.999)
            self.quantity.setDecimals(3)
            self.quantity.setValue(1)
            self.stock_note = QLabel()
            place = QPushButton("Place order")
            set_button_variant(place, "primary")
            connect_busy(place, self.place_order, "Placing order...")
            order_form.addRow("Product *", self.product)
            quantity_controls = QHBoxLayout()
            quantity_controls.addWidget(self.quantity)
            quantity_controls.addWidget(self.stock_note, 1)
            quantity_controls.addStretch()
            quantity_controls.addWidget(place)
            order_form.addRow("Quantity (kg) *", quantity_controls)
            layout.addWidget(order_group)
            self.product.currentIndexChanged.connect(self.update_stock_note)
            self.load_products()

            payment_group = QGroupBox("Payment")
            payment_layout = QVBoxLayout(payment_group)
            self.payment_status = QLabel("Select an approved order to view payment options.")
            self.payment_status.setWordWrap(True)
            self.payment_method = QComboBox()
            self.payment_method.addItem("Bank transfer", "bank_transfer")
            self.payment_method.addItem("Cash", "cash")
            self.payment_method_label = QLabel("Method")
            self.transaction_reference = QLineEdit()
            self.transaction_reference.setPlaceholderText("Optional bank reference")
            self.receipt_button = QPushButton("Choose receipt (JPG, PNG, PDF)")
            set_button_variant(self.receipt_button, "tertiary")
            self.receipt_button.clicked.connect(self.choose_receipt)
            self.payment_button = QPushButton("Submit payment")
            set_button_variant(self.payment_button, "primary")
            connect_busy(
                self.payment_button, self.submit_payment, "Submitting payment..."
            )
            self.invoice_button = QPushButton("Save invoice PDF")
            set_button_variant(self.invoice_button, "secondary")
            self.invoice_button.clicked.connect(self.save_invoice_pdf)
            payment_fields = QHBoxLayout()
            payment_fields.addWidget(self.payment_method_label)
            payment_fields.addWidget(self.payment_method)
            payment_fields.addWidget(self.transaction_reference, 1)
            payment_actions = QHBoxLayout()
            payment_actions.addWidget(self.receipt_button)
            payment_actions.addWidget(self.payment_button)
            payment_actions.addWidget(self.invoice_button)
            payment_layout.addWidget(self.payment_status)
            payment_layout.addLayout(payment_fields)
            payment_layout.addLayout(payment_actions)
            layout.addWidget(payment_group)
            self.selected_receipt_path = None
            self.payment_method.currentIndexChanged.connect(self.update_payment_method_ui)
            self.table.itemSelectionChanged.connect(self.customer_order_selection_changed)
            self.update_payment_method_ui()

        action_bar = QGridLayout()
        action_bar.setHorizontalSpacing(SPACING["sm"])
        action_bar.setVerticalSpacing(SPACING["sm"])
        action_index = 0
        action_columns = 4 if admin else 3

        def add_action(button):
            nonlocal action_index
            action_bar.addWidget(
                button, action_index // action_columns, action_index % action_columns
            )
            action_index += 1

        refresh = QPushButton("Refresh")
        set_button_variant(refresh, "tertiary")
        connect_busy(refresh, self.refresh, "Refreshing...")
        add_action(refresh)
        if admin:
            self.view_customer_profile_button = QPushButton("View customer profile")
            set_button_variant(self.view_customer_profile_button, "tertiary")
            self.view_customer_profile_button.setEnabled(False)
            self.view_customer_profile_button.clicked.connect(
                self.view_selected_customer_profile
            )
            add_action(self.view_customer_profile_button)
            open_payments = QPushButton("Open payments")
            set_button_variant(open_payments, "tertiary")
            open_payments.clicked.connect(self.payments_requested.emit)
            add_action(open_payments)
            self.status_buttons = []
            for label, action, status in [
                ("Approve", self.approve_selected, "pending"),
                ("Reject", self.reject_selected, "pending"),
                ("Mark prepared", self.mark_prepared_selected, "approved"),
                ("Mark delivered", self.mark_delivered_selected, "prepared"),
            ]:
                button = QPushButton(label)
                set_button_variant(
                    button, "danger" if label == "Reject" else "primary"
                )
                connect_busy(button, action, "Updating order...")
                add_action(button)
                self.status_buttons.append((button, status))
            cancel = QPushButton("Cancel order")
            set_button_variant(cancel, "danger")
            connect_busy(cancel, self.cancel_selected, "Cancelling...")
            add_action(cancel)
            self.cancel_button = cancel
            self.delete_button = None
            if can_delete:
                self.delete_button = QPushButton("Delete order")
                set_button_variant(self.delete_button, "danger")
                connect_busy(
                    self.delete_button, self.delete_selected_order, "Deleting..."
                )
                add_action(self.delete_button)
            self.table.itemSelectionChanged.connect(self.update_admin_buttons)
        else:
            cancel = QPushButton("Cancel order")
            set_button_variant(cancel, "danger")
            connect_busy(cancel, self.cancel_selected, "Cancelling...")
            add_action(cancel)
        for column in range(action_columns):
            action_bar.setColumnStretch(column, 1)
        if admin:
            self.filter_bar = QTabBar()
            self.filter_bar.setObjectName("orderFilterBar")
            self.filter_bar.setExpanding(False)
            self.filter_bar.setUsesScrollButtons(True)
            self.filter_bar.setMinimumHeight(38)
            for _, title, _ in ORDER_FILTERS:
                self.filter_bar.addTab(title)
            self.filter_bar.currentChanged.connect(
                lambda index: self.set_filter(ORDER_FILTERS[index][0])
            )
            layout.addWidget(self.filter_bar)
        layout.addLayout(action_bar)
        layout.addWidget(self.table, 1)
        self.empty_note = QLabel()
        self.empty_note.setObjectName("tableEmptyState")
        self.empty_note.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty_note)
        self.refresh()

    def load_products(self):
        try:
            products = stock.list_products()
        except Exception as e:
            QMessageBox.warning(self, "Products", f"Could not load products:\n{e}")
            return
        self.product.clear()
        for item in products:
            label = (f"{item['name']} — {item.get('size_label') or ''} | "
                     f"{item['price_per_kg']} / kg")
            self.product.addItem(label, item)
        self.update_stock_note()

    def update_stock_note(self):
        item = self.product.currentData()
        if item:
            self.stock_note.setText(f"Available: {item['stock_kg']} kg")
        else:
            self.stock_note.setText("No products")

    def refresh(self):
        try:
            if self.admin:
                rows = orders.list_admin_orders()
            else:
                rows = orders.list_customer_orders(self.user_id)
        except Exception as e:
            QMessageBox.warning(self, "Orders", f"Could not load orders:\n{e}")
            return
        # self.rows still matches the table here, so the selection is read correctly.
        self.all_rows = rows
        self.render_rows()

    def set_filter(self, key):
        keys = [item[0] for item in ORDER_FILTERS]
        if not self.admin or key not in keys:
            return
        changed = key != self.current_filter
        self.current_filter = key
        self.filter_bar.setCurrentIndex(keys.index(key))
        if changed:
            self.table.clearSelection()
            self.render_rows()
            self.filter_changed.emit(key)

    def render_rows(self, select_id=None):
        if select_id is None:
            current = self.selected_order(silent=True)
            select_id = current["id"] if current else None
        # Clear first so a selection never jumps to a different order.
        self.table.clearSelection()
        if self.admin:
            for index, (key, title, _) in enumerate(ORDER_FILTERS):
                count = len(filter_orders(self.all_rows, key))
                self.filter_bar.setTabText(index, f"{title} ({count})")
            self.rows = filter_orders(self.all_rows, self.current_filter)
            self.empty_note.setText("" if self.rows else "No orders in this section.")
        else:
            self.rows = self.all_rows
            self.empty_note.setText(
                "Place your first order to see it here." if not self.rows else ""
            )
        self.table.setRowCount(len(self.rows))
        self.empty_note.setVisible(not self.rows)
        for row_index, order in enumerate(self.rows):
            quantity = float(order.get("quantity_kg") or 0)
            price = float(order.get("unit_price") or 0)
            total = float(order.get("order_total", quantity * price))
            invoice = order.get("invoice")
            payment_text = (
                self.payment_progress(invoice, order.get("status"))
                if invoice else "Not invoiced"
            )
            line_items = order.get("items") or []
            product_display = (
                "\n".join(
                    f"{item['product_name']} ({float(item['quantity_kg']):,.3f} kg)"
                    for item in line_items
                )
                if line_items else order.get("product_name", "")
            )
            values = [
                order["id"], order.get("customer_name", ""), product_display,
                f"{quantity:,.3f}", f"{price:,.2f}", f"{total:,.2f}",
                order["status"], payment_text,
                format_timestamp(order.get("created_at"), include_time=True),
            ]
            for column, value in enumerate(values):
                if column in (0, 3, 4, 5):
                    item = numeric_item(value, emphasize=column == 5)
                elif column in (6, 7):
                    item = status_item(value)
                else:
                    item = QTableWidgetItem(str(value))
                if column == 2:
                    item.setToolTip(tooltip(str(value)))
                elif column == 7:
                    item.setToolTip(str(value))
                elif column == 8:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column, item)
            if line_items:
                self.table.setRowHeight(row_index, min(160, max(30, 22 * len(line_items))))
        for row_index, order in enumerate(self.rows):
            if order["id"] == select_id:
                self.table.selectRow(row_index)
                break
        if self.admin:
            self.update_admin_buttons()
        else:
            self.update_customer_payment_controls()

    def showEvent(self, event):
        super().showEvent(event)
        # Pick up new customer orders and payments confirmed on other pages.
        if self.admin:
            self.refresh()

    def update_admin_buttons(self):
        order = self.selected_order(silent=True)
        status = order["status"] if order else None
        for button, required in self.status_buttons:
            if button.text() == "Reject":
                set_action_enabled(
                    button, status in ("pending", "approved", "prepared")
                )
            else:
                set_action_enabled(button, status == required)
        if hasattr(self, "cancel_button"):
            set_action_enabled(
                self.cancel_button, status in ("pending", "approved", "prepared")
            )
        if self.delete_button:
            set_action_enabled(
                self.delete_button,
                bool(order) and status not in ("delivered", "completed")
            )
        set_action_enabled(
            self.view_customer_profile_button,
            bool(order and order.get("customer_id"))
        )

    def follow_order(self, order_id):
        """Reload, then open the section the order moved to and select it."""
        self.refresh()
        order = next((row for row in self.all_rows if row["id"] == order_id), None)
        if order:
            if self.current_filter != "all":
                self.set_filter(filter_for_status(order["status"]))
            self.render_rows(select_id=order_id)
        self.orders_changed.emit()

    @staticmethod
    def payment_progress(invoice, order_status=None):
        if not invoice:
            return "Not invoiced"
        if order_status in ("cancelled", "rejected"):
            refunded = float(invoice.get("advance_refunded") or 0) + float(
                invoice.get("balance_refunded") or 0
            )
            return f"Refunded PKR {refunded:,.2f}" if refunded else "Cancelled"
        total = float(invoice["total"])
        advance_due = float(invoice["advance_due"])
        advance_paid = invoice["advance_paid"]
        balance_paid = invoice["balance_paid"]
        if advance_paid + balance_paid >= total - 0.01:
            return "Paid"
        if invoice["advance_pending"]:
            return "Advance awaiting confirmation"
        if invoice["balance_pending"]:
            return "Balance awaiting confirmation"
        if advance_paid >= advance_due:
            return "Advance paid"
        return "Advance due"

    def selected_order(self, silent=False):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            if not silent:
                QMessageBox.information(self, "Orders", "Select an order first.")
            return None
        return self.rows[selected[0].row()]

    def view_selected_customer_profile(self):
        order = self.selected_order()
        if not order:
            return
        try:
            profile = orders.get_customer_profile_for_order(order["customer_id"])
        except Exception as error:
            QMessageBox.warning(
                self, "Customer profile", f"Could not load customer details:\n{error}"
            )
            return
        if not profile:
            QMessageBox.information(
                self, "Customer profile", "No customer profile is linked to this order."
            )
            return
        CustomerProfileDialog(profile, self).exec()

    def place_order(self):
        product = self.product.currentData()
        if not product:
            QMessageBox.information(self, "Place order", "There are no products to order.")
            return
        try:
            orders.place_order(product["id"], self.quantity.value())
        except Exception as e:
            QMessageBox.warning(self, "Could not place order", str(e))
            return
        QMessageBox.information(
            self, "Order placed",
            "Your order is pending admin approval. Stock is deducted only when approved.",
        )
        self.refresh()

    def cancel_selected(self):
        order = self.selected_order()
        if not order:
            return
        if order["status"] not in ("pending", "approved", "prepared"):
            QMessageBox.information(
                self, "Cancel order",
                "Only pending, approved, or prepared orders can be cancelled.",
            )
            return
        invoice = order.get("invoice") or {}
        refund_amount = float(invoice.get("advance_paid") or 0) + float(
            invoice.get("balance_paid") or 0
        )
        try:
            if QMessageBox.question(
                self, "Cancel order",
                f"Cancel order #{order['id']}, return any reserved stock, and mark "
                f"PKR {refund_amount:,.2f} as refunded?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            ) != QMessageBox.Yes:
                return
            orders.cancel_order(order["id"])
        except Exception as e:
            QMessageBox.warning(self, "Could not cancel order", str(e))
            return
        self.follow_order(order["id"])

    def approve_selected(self):
        order = self.selected_order()
        if not order:
            return
        if QMessageBox.question(
            self, "Approve order", f"Are you sure you want to approve order #{order['id']}?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            orders.approve_order(order["id"])
        except Exception as e:
            QMessageBox.warning(self, "Could not approve order", str(e))
            return
        self.follow_order(order["id"])

    def reject_selected(self):
        order = self.selected_order()
        if not order:
            return
        invoice = order.get("invoice") or {}
        refund_amount = float(invoice.get("advance_paid") or 0) + float(
            invoice.get("balance_paid") or 0
        )
        if QMessageBox.question(
            self, "Reject order",
            f"Reject order #{order['id']} and mark PKR {refund_amount:,.2f} as refunded?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            orders.reject_order(order["id"])
        except Exception as e:
            QMessageBox.warning(self, "Could not reject order", str(e))
            return
        self.follow_order(order["id"])

    def mark_prepared_selected(self):
        order = self.selected_order()
        if not order:
            return
        try:
            orders.mark_order_prepared(order["id"])
        except Exception as e:
            QMessageBox.warning(self, "Could not mark order prepared", str(e))
            return
        self.follow_order(order["id"])

    def mark_delivered_selected(self):
        order = self.selected_order()
        if not order:
            return
        try:
            orders.mark_order_delivered(order["id"])
        except Exception as e:
            QMessageBox.warning(self, "Could not record delivery", str(e))
            return
        self.follow_order(order["id"])

    def delete_selected_order(self):
        order = self.selected_order()
        if not order:
            return
        if order["status"] in ("delivered", "completed"):
            QMessageBox.information(
                self, "Cannot delete order",
                "Delivered and completed orders are protected from deletion.",
            )
            return
        if not self.confirm_order_deletion(order["id"]):
            return
        try:
            orders.delete_order(order["id"])
        except orders.OrderReceiptCleanupError as error:
            QMessageBox.warning(self, "Order deleted; receipt cleanup failed", str(error))
            self.refresh()
            self.orders_changed.emit()
            return
        except Exception as error:
            QMessageBox.warning(self, "Could not delete order", str(error))
            return
        QMessageBox.information(self, "Order deleted", f"Order #{order['id']} was deleted.")
        self.refresh()
        self.orders_changed.emit()

    def confirm_order_deletion(self, order_id):
        dialog = QDialog(self)
        dialog.setWindowTitle("Confirm order deletion")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(
            f"Permanently delete order #{order_id}, its invoice, payment submissions, "
            "and uploaded receipts? Orders with confirmed payments cannot be deleted."
        ))
        confirmation = QCheckBox("I understand this deletion cannot be undone.")
        layout.addWidget(confirmation)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        delete_button = buttons.button(QDialogButtonBox.Ok)
        delete_button.setText("Delete order")
        delete_button.setEnabled(False)
        confirmation.toggled.connect(delete_button.setEnabled)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        return dialog.exec() == QDialog.Accepted

    def update_payment_method_ui(self):
        if not hasattr(self, "receipt_button"):
            return
        self.selected_receipt_path = None
        self.receipt_button.setText("Choose receipt (JPG, PNG, PDF)")
        is_bank = self.payment_method.currentData() == "bank_transfer"
        order = self.selected_order(silent=True)
        can_pay = bool(
            order and order.get("invoice")
            and order["status"] in ("approved", "prepared")
        )
        self.payment_method_label.setVisible(can_pay)
        self.payment_method.setVisible(can_pay)
        self.receipt_button.setVisible(can_pay and is_bank)
        self.transaction_reference.setVisible(can_pay and is_bank)
        self.update_customer_payment_controls()

    def customer_order_selection_changed(self):
        self.selected_receipt_path = None
        self.receipt_button.setText("Choose receipt (JPG, PNG, PDF)")
        self.update_payment_method_ui()

    def choose_receipt(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select bank transfer receipt", "",
            "Payment receipts (*.jpg *.jpeg *.png *.pdf)",
        )
        if file_path:
            self.selected_receipt_path = file_path
            self.receipt_button.setText(file_path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1])
            self.update_customer_payment_controls()

    def update_customer_payment_controls(self):
        if self.admin:
            return
        order = self.selected_order(silent=True)
        self.invoice_button.setEnabled(bool(order and order.get("invoice")))
        stage = payment_stage_for_order(order["status"]) if order else None
        can_pay = bool(
            order and order.get("invoice") and stage
        )
        self.payment_button.setVisible(can_pay)
        if not can_pay:
            set_action_enabled(self.payment_button, False)
            self.payment_method_label.setVisible(False)
            self.payment_method.setVisible(False)
            self.receipt_button.setVisible(False)
            self.transaction_reference.setVisible(False)
        if not order or not order.get("invoice"):
            if order and order["status"] in ("cancelled", "rejected"):
                self.payment_status.setText(
                    f"Order {order['status']}. No remaining balance is due."
                )
            elif order and order["status"] == "approved":
                self.payment_status.setText(
                    "This approved order has no invoice. Apply the order-payments migration, "
                    "then refresh orders."
                )
            else:
                self.payment_status.setText(
                    "Payment options appear after admin approval and invoice creation."
                )
            set_action_enabled(self.payment_button, False)
            return

        invoice = order["invoice"]
        if not stage:
            status_text = (
                "Waiting for admin approval."
                if order["status"] == "pending" else
                "Your order is approved. Pay the 50% advance to start preparation."
                if order["status"] == "approved" else
                f"Invoice #{invoice['id']} — {order['status']}."
            )
            if order["status"] in ("cancelled", "rejected"):
                refunded = float(invoice.get("advance_refunded") or 0) + float(
                    invoice.get("balance_refunded") or 0
                )
                status_text = (
                    f"Order {order['status']}. Refund recorded: "
                    f"PKR {refunded:,.2f}. Remaining balance: PKR 0.00."
                )
            elif order["status"] == "prepared":
                status_text = (
                    f"Your order is prepared. Pay the remaining balance "
                    f"(PKR {float(invoice['total']) - float(invoice['advance_due']):,.2f}); "
                    "the admin will deliver it after payment confirmation."
                )
            elif order["status"] == "delivered":
                status_text = (
                    f"Order delivered. Invoice #{invoice['id']} — "
                    f"{self.payment_progress(invoice)}."
                )
            elif order["status"] == "completed":
                status_text = (
                    f"Order completed. Invoice #{invoice['id']} — "
                    f"{self.payment_progress(invoice)}."
                )
            self.payment_status.setText(status_text)
            set_action_enabled(self.payment_button, False)
            return

        due = float(invoice["advance_due"] if stage == "advance"
                    else invoice["total"] - invoice["advance_due"])
        paid = invoice[f"{stage}_paid"]
        pending = invoice[f"{stage}_pending"]
        if paid >= due:
            if stage == "balance" and order["status"] == "prepared":
                self.payment_status.setText(
                    "Remaining balance confirmed. Waiting for the admin to mark the order delivered."
                )
            else:
                self.payment_status.setText(f"Invoice #{invoice['id']} — {stage.title()} paid.")
            set_action_enabled(self.payment_button, False)
        elif pending:
            pending_message = (
                "Your order is prepared. Balance payment is awaiting admin confirmation; "
                "the admin will deliver it after confirmation."
                if stage == "balance" else
                f"{stage.title()} payment awaiting admin confirmation."
            )
            self.payment_status.setText(
                f"Invoice #{invoice['id']} — {pending_message}"
            )
            set_action_enabled(self.payment_button, False)
        else:
            if stage == "balance" and order["status"] == "prepared":
                self.payment_status.setText(
                    f"Your order is prepared. Pay the remaining balance "
                    f"(PKR {due:,.2f}); the admin will deliver it after payment confirmation. "
                    "Bank transfers require a receipt; cash is confirmed by an admin."
                )
            else:
                self.payment_status.setText(
                    f"Invoice #{invoice['id']} — {stage.title()} due: PKR {due:,.2f}. "
                    "Bank transfers require receipt; cash is confirmed by an admin."
                )
            set_action_enabled(self.payment_button, True)
        if self.payment_method.currentData() == "bank_transfer":
            try:
                details = payments.get_bank_details()
            except Exception as e:
                self.payment_status.setText(
                    f"{self.payment_status.text()} Could not load bank details: {e}"
                )
                return
            if details:
                self.payment_status.setText(
                    f"{self.payment_status.text()} | {details['bank_name']}: "
                    f"{details['account_name']} {details.get('account_number') or details.get('iban')}"
                )
            else:
                self.payment_status.setText(
                    f"{self.payment_status.text()} Bank transfer details are not configured yet."
                )
            if not self.selected_receipt_path:
                self.payment_status.setText(
                    f"{self.payment_status.text()} Choose the receipt before submitting."
                )

    def submit_payment(self):
        order = self.selected_order()
        if not order or not order.get("invoice"):
            return
        stage = payment_stage_for_order(order["status"])
        if not stage:
            return
        method = self.payment_method.currentData()
        if method == "bank_transfer":
            try:
                bank_details = payments.get_bank_details()
            except Exception as e:
                QMessageBox.warning(self, "Bank details", f"Could not load bank details:\n{e}")
                return
            if not bank_details:
                QMessageBox.information(
                    self, "Bank details",
                    "An admin must configure the bank details in the Payments tab first.",
                )
                return
            if not self.selected_receipt_path:
                QMessageBox.information(self, "Payment", "Choose the bank transfer receipt first.")
                return
        try:
            payments.submit_payment(
                order["invoice"]["id"],
                stage,
                method,
                self.user_id,
                self.selected_receipt_path,
                self.transaction_reference.text(),
            )
        except Exception as e:
            QMessageBox.warning(self, "Could not submit payment", str(e))
            return
        QMessageBox.information(
            self, "Payment submitted",
            "Payment submitted for admin confirmation. Cash payments are confirmed after an admin receives them.",
        )
        self.selected_receipt_path = None
        self.refresh()

    def save_invoice_pdf(self):
        order = self.selected_order()
        if not order or not order.get("invoice"):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save invoice", f"invoice-{order['invoice']['id']}.pdf", "PDF files (*.pdf)"
        )
        if not path:
            return
        try:
            invoice = orders._with_payment_summary([order])[0]["invoice"]
        except Exception as e:
            QMessageBox.warning(self, "Invoice", f"Could not load latest payments:\n{e}")
            return
        total = float(invoice["total"])
        paid = invoice["advance_paid"] + invoice["balance_paid"]
        refunded = float(invoice.get("advance_refunded") or 0) + float(
            invoice.get("balance_refunded") or 0
        )
        closed = order.get("status") in ("cancelled", "rejected")
        left = 0 if closed else max(total - paid, 0)
        advance_due = float(invoice.get("advance_due") or 0)
        advance_paid = float(invoice["advance_paid"])
        balance_paid = float(invoice["balance_paid"])
        if closed:
            state = "REFUNDED" if refunded > 0 else "CANCELLED"
        elif left < 0.01:
            state = "PAID IN FULL"
        elif paid < 0.01:
            state = "UNPAID"
        elif advance_due > 0 and advance_paid >= advance_due - 0.01 and balance_paid <= 0.01:
            state = "ADVANCE-PAID"
        else:
            state = "PARTIALLY PAID"
        customer_name = escape(str(order.get("customer_name") or "Valued Customer"))
        items = order.get("items") or [{
            "product_name": order.get("product_name") or "",
            "quantity_kg": order.get("quantity_kg") or 0,
            "unit_price": order.get("unit_price") or 0,
            "total": order.get("order_total") or 0,
        }]
        item_rows = "".join(
            "<tr>"
            f"<td>{escape(str(item.get('product_name') or ''))}</td>"
            f"<td>{float(item['quantity_kg']):,.3f} kg</td>"
            f"<td>PKR {float(item['unit_price']):,.2f}</td>"
            f"<td>PKR {float(item.get('total') or 0):,.2f}</td>"
            "</tr>"
            for item in items
        )
        html = (
            "<html><body><h1>STEEL SOLUTIONS</h1>"
            f"<h2>Invoice #{int(invoice['id'])}</h2>"
            f"<p>Dear {customer_name},</p>"
            f"<p>Order: {int(order['id'])}<br>Customer: "
            f"{customer_name}<br>"
            f"Combined weight: {float(order['quantity_kg']):,.3f} kg</p>"
            "<table width='100%' cellspacing='0' cellpadding='6' border='1'>"
            "<tr><th>Product</th><th>Quantity</th><th>Rate</th><th>Line total</th></tr>"
            f"{item_rows}</table><br>"
            "<table width='100%' cellspacing='0' cellpadding='6' border='1'>"
            f"<tr><td>Invoice total</td><td>PKR {total:,.2f}</td></tr>"
            f"<tr><td>Paid (confirmed)</td><td>PKR {paid:,.2f}</td></tr>"
            f"<tr><td>Refunded</td><td>PKR {refunded:,.2f}</td></tr>"
            f"<tr><td>Remaining</td><td>PKR {left:,.2f}</td></tr>"
            f"<tr><td>Status</td><td><b>{state}</b></td></tr>"
            "</table><p>Thank you for choosing Steel Solutions. We appreciate your business.</p>"
            "<p>Bank transfer payments require admin confirmation. "
            "Cash payments are confirmed by an admin.</p></body></html>"
        )
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        document = QTextDocument()
        document.setHtml(html)
        document.print_(printer)
