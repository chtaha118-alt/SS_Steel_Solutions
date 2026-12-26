import os
import sys
import types
from unittest.mock import MagicMock

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
fake.SUPABASE_KEY = "test-key"
fake.SUPABASE_URL = "https://example.invalid"
supabase_client = sys.modules.setdefault("core.supabase_client", fake)
if not hasattr(supabase_client, "SUPABASE_KEY"):
    supabase_client.SUPABASE_KEY = fake.SUPABASE_KEY
if not hasattr(supabase_client, "SUPABASE_URL"):
    supabase_client.SUPABASE_URL = fake.SUPABASE_URL

from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.portal import Cart, Dashboard  # noqa: E402
from ui.products_tab import ProductsTab  # noqa: E402
from ui.customer_window import CustomerWindow  # noqa: E402

_APP = QApplication.instance() or QApplication([])


@pytest.fixture(scope="session")
def app():
    return _APP


def test_customer_dashboard_summarizes_actual_order_states(monkeypatch, app):
    rows = [
        {
            "id": 31,
            "status": "pending",
            "product_name": "Rebar",
            "quantity_kg": 5,
            "invoice": {
                "total": 100,
                "advance_paid": 20,
                "balance_paid": 10,
            },
        },
        {
            "id": 30,
            "status": "rejected",
            "product_name": "Sheet",
            "quantity_kg": 2,
            "invoice": None,
        },
        {
            "id": 29,
            "status": "completed",
            "product_name": "Beam",
            "quantity_kg": 3,
            "invoice": None,
        },
    ]
    monkeypatch.setattr("ui.portal.orders.list_customer_orders", lambda _user_id: rows)

    dashboard = Dashboard("customer-1", "Steel Buyer")
    dashboard.timer.stop()

    assert dashboard.welcome.text() == "Welcome back, Steel Buyer"
    assert dashboard.total_orders_value.text() == "3"
    assert dashboard.balance_orders_value.text() == "1"
    assert dashboard.outstanding_value.text() == "PKR 70.00"
    assert dashboard.chart.counts["rejected"] == 1
    assert dashboard.chart.counts["completed"] == 1

    dashboard.table.selectRow(1)
    assert dashboard.selected()["id"] == 30
    assert dashboard.progress.stage == "rejected"
    assert dashboard.reorder_button.isEnabled()
    assert app


def test_catalog_filters_and_emits_selected_product_and_quantity(monkeypatch, app):
    products = [
        {
            "id": 11,
            "name": "Rebar",
            "category": "Rod",
            "size_label": "Diameter: 12 mm",
            "grade": "Grade 60",
            "stock_pieces": 40,
            "stock_kg": 2500,
            "price_per_kg": 125,
        },
        {
            "id": 12,
            "name": "Sheet",
            "category": "Sheet",
            "size_label": "Thickness: 3 mm",
            "grade": "Commercial",
            "stock_pieces": 12,
            "stock_kg": 1800,
            "price_per_kg": 145,
        },
    ]
    monkeypatch.setattr("ui.products_tab.stock.list_products", lambda: products)
    catalog = ProductsTab(can_edit=False)
    requested = []
    catalog.add_to_cart_requested.connect(
        lambda product, quantity: requested.append((product, quantity))
    )

    catalog.search_field.setText("rebar")
    assert not catalog.table.isRowHidden(0)
    assert catalog.table.isRowHidden(1)
    catalog.table.selectRow(0)
    catalog.catalog_quantity.setValue(250)
    catalog.add_to_cart_button.click()

    assert requested == [(products[0], 250)]
    assert "Showing 1 of 2 products" == catalog.product_count.text()
    assert app


def test_catalog_add_uses_latest_product_rate_and_cart_subtotal(monkeypatch, app):
    product = {
        "id": 11,
        "name": "Rebar",
        "category": "Rod",
        "size_label": "Diameter: 12 mm",
        "grade": "Grade 60",
        "stock_pieces": 40,
        "stock_kg": 2500,
        "price_per_kg": 132.5,
    }
    monkeypatch.setattr("ui.portal.stock.list_products", lambda: [product])
    cart = Cart()
    monkeypatch.setattr(cart.truck.view, "play", lambda scrap=None: None)

    assert not cart.place_button.isEnabled()
    assert cart.add_catalog_product(11, 4)
    assert cart.place_button.isEnabled()

    assert cart.items == [(product, 4)]
    assert cart.item_table.item(0, 3).text() == "132.50"
    assert cart.item_table.item(0, 4).text() == "530.00"
    assert cart.total.text() == "Cart: 1 items | Total: PKR 530.00"

    cart.item_table.selectRow(0)
    cart.remove()
    assert cart.items == []
    assert cart.item_table.rowCount() == 0
    assert not cart.place_button.isEnabled()
    cart.close()
    cart.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    assert app


def test_catalog_add_routes_to_customer_cart(monkeypatch, app):
    product = {
        "id": 11,
        "name": "Rebar",
        "category": "Rod",
        "size_label": "Diameter: 12 mm",
        "grade": "Grade 60",
        "stock_pieces": 40,
        "stock_kg": 2500,
        "price_per_kg": 132.5,
    }
    monkeypatch.setattr("core.orders.list_customer_orders", lambda _user_id: [])
    monkeypatch.setattr("core.stock.list_products", lambda: [product])
    monkeypatch.setattr("core.quotations.list_customer_queries", lambda: [])

    window = CustomerWindow({
        "id": "customer-1",
        "full_name": "Steel Buyer",
        "email": "buyer@example.com",
    })
    dashboard = window.pages.widget(0).widget()
    dashboard.timer.stop()
    window.pages.currentChanged.disconnect()
    window.navigate_to_page("Catalog")
    catalog = window.pages.widget(window.page_indices["Catalog"]).widget()
    catalog.table.selectRow(0)
    catalog.catalog_quantity.setValue(250)
    catalog.add_to_cart_button.click()

    assert window.pages.currentIndex() == window.page_indices["Cart"]
    assert window.cart_page.items == [(product, 250)]
    assert window.cart_page.place_button.isEnabled()
    window.cart_page.truck.view.anim.stop()
    window.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    assert app
