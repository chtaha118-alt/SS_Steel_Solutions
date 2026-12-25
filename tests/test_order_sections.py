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

from PySide6.QtWidgets import QApplication  # noqa: E402

from core import orders  # noqa: E402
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

    tab.approve_selected()

    assert tab.current_filter == "approved"
    assert tab.selected_order()["id"] == 1
    assert tab.filter_bar.tabText(0) == "Pending (0)"
    assert tab.filter_bar.tabText(1) == "Approved (2)"
    assert changes == [1]
    assert app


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
