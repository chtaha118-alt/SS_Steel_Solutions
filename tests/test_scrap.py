import os
import sys
import types
from unittest.mock import MagicMock

import pytest

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
sys.modules.setdefault("core.supabase_client", fake)

from core import scrap  # noqa: E402


def test_add_scrap_requires_product_and_inserts_product_id(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(scrap, "supabase", client)

    with pytest.raises(ValueError, match="Choose a product"):
        scrap.add_scrap(None, 12)
    client.table.assert_not_called()

    scrap.add_scrap(7, 12.5, 4, "  offcuts  ")

    client.table.assert_called_once_with("scrap")
    client.table.return_value.insert.assert_called_once_with({
        "product_id": 7,
        "weight_kg": 12.5,
        "value": 4,
        "note": "offcuts",
    })


def test_list_scrap_shows_aggregated_product_balance(monkeypatch):
    grouped = [{
        "product_id": 7,
        "product_name": "Rebar",
        "collected_kg": 12,
        "available_kg": 8.5,
        "value": 5,
        "last_added_at": "2026-12-26T10:00:00+00:00",
    }]
    query = MagicMock()
    query.execute.return_value.data = []
    client = MagicMock()
    client.rpc.return_value.execute.return_value.data = grouped
    (client.table.return_value.select.return_value.is_.return_value
     .order.return_value.limit.return_value) = query
    monkeypatch.setattr(scrap, "supabase", client)

    result = scrap.list_scrap()

    assert len(result) == 1
    assert result[0]["products"]["name"] == "Rebar"
    assert result[0]["weight_kg"] == 12
    assert result[0]["available_kg"] == 8.5
    assert result[0]["created_at"] == "2026-12-26T10:00:00+00:00"


def test_sell_scrap_requires_and_sends_selected_product(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(scrap, "supabase", client)

    with pytest.raises(ValueError, match="Select a scrap entry"):
        scrap.sell_scrap(None, "Buyer", 2, 10)
    client.rpc.assert_not_called()

    scrap.sell_scrap(7, "Buyer", 2, 10, "cash")

    client.rpc.assert_called_once_with("sell_scrap_product", {
        "p_product_id": 7,
        "p_party": "Buyer",
        "p_weight_kg": 2,
        "p_rate": 10,
        "p_note": "cash",
    })


def test_scrap_tab_disables_sale_until_entry_selected(monkeypatch):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from ui import scrap_tab

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(scrap_tab.scrap, "stock", lambda: {
        "collected": 5, "sold": 0, "available": 5,
    })
    monkeypatch.setattr(scrap_tab.scrap, "list_scrap", lambda: [{
        "id": 2,
        "products": {"name": "Rebar"},
        "weight_kg": 5,
        "available_kg": 5,
        "value": 0,
        "note": None,
        "created_at": "2026-12-26T10:00:00+00:00",
    }])
    monkeypatch.setattr(scrap_tab.scrap, "list_sales", lambda: [])
    monkeypatch.setattr(scrap_tab.stock, "list_products", lambda: [{
        "id": 9, "name": "Rebar", "stock_kg": 20,
    }, {
        "id": 10, "name": "New stock item", "stock_kg": 0,
    }])

    tab = scrap_tab.ScrapTab({})

    assert not tab.sell_btn.isEnabled()
    tab.entries.setCurrentCell(0, 0)
    assert tab.sell_btn.isEnabled()
    assert "Rebar" in tab.selected_entry_label.text()
    assert "5.000 kg" in tab.selected_entry_label.text()
    assert tab.entries.item(0, 1).text() == "Rebar"
    assert tab.add_product.findData(10) >= 0
    assert app
