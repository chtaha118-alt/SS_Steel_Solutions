import os
import sys
import types
from unittest.mock import MagicMock

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# The UI imports the Supabase client, which needs a real .env.
fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
sys.modules.setdefault("core.supabase_client", fake)

from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from core import orders  # noqa: E402
from ui.portal import Cart  # noqa: E402
from ui.orders_tab import OrdersTab, filter_orders  # noqa: E402

STATUSES = ("pending", "approved", "prepared", "delivered",
            "completed", "rejected", "cancelled")


def make_rows():
    return [
        {"id": i, "status": status, "customer_id": 1, "quantity_kg": 1,
         "unit_price": 10, "invoice": None}
        for i, status in enumerate(STATUSES, 1)
    ]


def test_each_section_shows_only_its_statuses():
    rows = make_rows()
    shown = {
        key: [row["status"] for row in filter_orders(rows, key)]
        for key in ("pending", "approved", "prepared", "delivered", "closed")
    }
    assert shown == {
        "pending": ["pending"], "approved": ["approved"], "prepared": ["prepared"],
        "delivered": ["delivered", "completed"], "closed": ["rejected", "cancelled"],
    }
    assert len(filter_orders(rows, "all")) == len(rows)


def test_approved_order_moves_to_approved_section(monkeypatch):
    app = QApplication.instance() or QApplication([])
    rows = make_rows()
    monkeypatch.setattr(orders, "list_admin_orders", lambda: [dict(r) for r in rows])
    monkeypatch.setattr(orders, "approve_order",
                        lambda order_id: rows[0].update(status="approved"))
    tab = OrdersTab(admin=True, can_delete=True)
    changes = []
    tab.orders_changed.connect(lambda: changes.append(1))

    tab.table.selectRow(0)
    enabled = [button.isEnabled() for button, _ in tab.status_buttons]
    assert enabled == [True, True, False, False]

    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr("ui.orders_tab.QMessageBox.question",
                        lambda *args: QMessageBox.Yes)
    tab.approve_selected()

    assert tab.current_filter == "approved"
    assert tab.selected_order()["id"] == 1
    assert tab.filter_bar.tabText(0) == "Pending (0)"
    assert tab.filter_bar.tabText(1) == "Approved (2)"
    assert changes == [1]
    assert app


def test_admin_can_reject_or_cancel_approved_and_prepared_orders(monkeypatch):
    app = QApplication.instance() or QApplication([])
    rows = make_rows()
    monkeypatch.setattr(orders, "list_admin_orders", lambda: [dict(r) for r in rows])
    tab = OrdersTab(admin=True, can_delete=True)
    tab.set_filter("all")

    tab.table.selectRow(1)
    tab.update_admin_buttons()
    buttons = {button.text(): button for button, _status in tab.status_buttons}
    assert buttons["Reject"].isEnabled()
    assert tab.cancel_button.isEnabled()

    tab.table.selectRow(2)
    tab.update_admin_buttons()
    assert buttons["Reject"].isEnabled()
    assert tab.cancel_button.isEnabled()
    assert app


@pytest.mark.parametrize("status", ["approved", "prepared"])
def test_customer_can_cancel_active_order(monkeypatch, status):
    app = QApplication.instance() or QApplication([])
    rows = [{
        "id": 42, "status": status, "customer_id": 1, "quantity_kg": 1,
        "unit_price": 10, "invoice": None,
    }]
    monkeypatch.setattr(orders, "list_customer_orders", lambda user_id: [dict(r) for r in rows])
    cancelled = []
    monkeypatch.setattr(orders, "cancel_order",
                        lambda order_id: cancelled.append(order_id))
    monkeypatch.setattr("ui.orders_tab.QMessageBox.question",
                        lambda *args: QMessageBox.Yes)

    tab = OrdersTab(user_id="u", admin=False)
    tab.table.selectRow(0)
    tab.cancel_selected()

    assert cancelled == [42]
    assert app


def test_closed_order_payment_summary_shows_refund_amount():
    invoice = {"advance_refunded": 125, "balance_refunded": 0}

    assert OrdersTab.payment_progress(invoice, "cancelled") == "Refunded PKR 125.00"


@pytest.mark.parametrize("admin", [True, False])
def test_refresh_keeps_the_same_order_selected(monkeypatch, admin):
    app = QApplication.instance() or QApplication([])
    rows = make_rows()[:2]
    for row in rows:
        row["status"] = "pending"
    monkeypatch.setattr(orders, "list_admin_orders", lambda: list(rows))
    monkeypatch.setattr(orders, "list_customer_orders", lambda user_id: list(rows))
    monkeypatch.setattr("core.stock.list_products", lambda: [])
    tab = OrdersTab(user_id="u", admin=admin)
    tab.table.selectRow(0)

    rows.insert(0, {**rows[0], "id": 99})  # a newer order arrives at the top
    tab.refresh()

    assert tab.selected_order()["id"] == 1
    assert app


def test_cart_places_all_items_in_one_combined_order(monkeypatch):
    app = QApplication.instance() or QApplication([])
    products = [
        {"id": 11, "name": "Rebar", "price_per_kg": 100},
        {"id": 12, "name": "Sheet", "price_per_kg": 200},
    ]
    placed = []
    monkeypatch.setattr("core.stock.list_products", lambda: products)
    monkeypatch.setattr(
        orders, "place_cart_order", lambda items: placed.append(items) or 42
    )
    monkeypatch.setattr("ui.portal.QMessageBox.information", lambda *args: None)
    cart = Cart()
    assert cart.refresh_products()
    cart.product.setCurrentIndex(0)
    cart.kg.setValue(5)
    cart.add()
    cart.product.setCurrentIndex(1)
    cart.kg.setValue(2)
    cart.add()
    assert cart.truck.items.count() == 2

    cart.place()

    assert placed == [[
        {"product_id": 11, "quantity_kg": 5},
        {"product_id": 12, "quantity_kg": 2},
    ]]
    assert cart.items == []
    assert cart.total.text() == "Cart: 0 items | Total: PKR 0.00"
    cart.truck.view.anim.stop()
    cart.close()
    cart.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    assert app


def test_place_cart_order_sends_all_lines_in_one_rpc(monkeypatch):
    client = MagicMock()
    client.rpc.return_value.execute.return_value.data = 42
    monkeypatch.setattr(orders, "supabase", client)

    result = orders.place_cart_order([
        {"product_id": 11, "quantity_kg": 5},
        {"product_id": 12, "quantity_kg": 2},
    ])

    assert result == 42
    client.rpc.assert_called_once_with("place_cart_order", {
        "p_items": [
            {"product_id": 11, "quantity_kg": 5.0},
            {"product_id": 12, "quantity_kg": 2.0},
        ],
    })


def test_order_summary_keeps_multiple_products_under_one_order(monkeypatch):
    order_items = MagicMock()
    order_items.select.return_value = order_items
    order_items.in_.return_value = order_items
    order_items.order.return_value = order_items
    order_items.execute.return_value.data = [
        {"order_id": 42, "product_id": 11, "quantity_kg": 5, "unit_price": 100},
        {"order_id": 42, "product_id": 12, "quantity_kg": 2, "unit_price": 200},
    ]
    products = MagicMock()
    products.select.return_value = products
    products.in_.return_value = products
    products.execute.return_value.data = [
        {"id": 11, "name": "Rebar"},
        {"id": 12, "name": "Sheet"},
    ]
    client = MagicMock()
    client.table.side_effect = [order_items, products]
    monkeypatch.setattr(orders, "supabase", client)

    summary = orders._with_order_items([{
        "id": 42, "product_id": None, "quantity_kg": 7, "unit_price": 128.57,
    }])[0]

    assert summary["product_name"] == "Rebar (5.000 kg), Sheet (2.000 kg)"
    assert summary["quantity_kg"] == 7
    assert summary["order_total"] == 900
    assert len(summary["items"]) == 2
