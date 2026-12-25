import math
import os
import sys
import types
from unittest.mock import MagicMock

import pytest

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
sys.modules.setdefault("core.supabase_client", fake)

from core import inward, stock  # noqa: E402


def test_record_receipt_saves_purchase_rate_without_changing_stock(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(inward, "supabase", client)

    inward.record_receipt(7, " Steel Mill ", " heat-3 ", 4, 1250.5, 42.75)

    client.table.assert_called_once_with("inward_stock")
    client.table.return_value.insert.assert_called_once_with({
        "product_id": 7,
        "supplier": "Steel Mill",
        "heat_number": "heat-3",
        "pieces": 4,
        "weight_kg": 1250.5,
        "purchase_rate": 42.75,
    })


@pytest.mark.parametrize("rate", [-1, math.inf, -math.inf, math.nan])
def test_record_receipt_rejects_invalid_purchase_rate(monkeypatch, rate):
    client = MagicMock()
    monkeypatch.setattr(inward, "supabase", client)

    with pytest.raises(ValueError, match="Purchase rate"):
        inward.record_receipt(7, "Supplier", "heat-3", 4, 1250.5, rate)

    client.table.assert_not_called()


def test_new_product_creates_inward_record_through_atomic_rpc(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(stock, "supabase", client)

    stock.add_product(
        "Rebar 12mm", "rebar", "12 mm", "Grade 60", 260,
        100, 1065.6, "Steel Mill", "heat-3", 42.75,
    )

    client.rpc.assert_called_once_with("create_product_with_inward", {
        "p_name": "Rebar 12mm",
        "p_category": "rebar",
        "p_size_label": "12 mm",
        "p_grade": "Grade 60",
        "p_price_per_kg": 260,
        "p_stock_pieces": 100,
        "p_stock_kg": 1065.6,
        "p_supplier": "Steel Mill",
        "p_heat_number": "heat-3",
        "p_purchase_rate": 42.75,
    })
    client.table.assert_not_called()


def test_new_product_requires_inward_details_for_opening_stock(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(stock, "supabase", client)

    with pytest.raises(ValueError, match="Supplier is required"):
        stock.add_product(
            "Rebar 12mm", "rebar", "12 mm", "Grade 60", 260,
            100, 1065.6, "", "heat-3", 42.75,
        )

    client.rpc.assert_not_called()


def test_editing_stock_does_not_create_an_inward_receipt(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(stock, "supabase", client)

    stock.update_product(7, "Rebar 12mm", "rebar", "12 mm", "Grade 60",
                         260, 90, 900)

    client.table.assert_called_once_with("products")
    client.rpc.assert_not_called()


def test_editing_inward_record_does_not_update_stock(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(inward, "supabase", client)

    inward.update_receipt(11, 7, "Steel Mill", "heat-3", 4, 1250.5, 42.75)

    client.table.assert_called_once_with("inward_stock")
    client.table.return_value.update.assert_called_once_with({
        "product_id": 7,
        "pieces": 4,
        "weight_kg": 1250.5,
        "supplier": "Steel Mill",
        "heat_number": "heat-3",
        "purchase_rate": 42.75,
    })
    client.table.return_value.update.return_value.eq.assert_called_once_with("id", 11)


def test_inward_editor_loads_and_returns_receipt_fields():
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from ui.extra_tabs import InwardEditorDialog

    app = QApplication.instance() or QApplication([])
    dialog = InwardEditorDialog({
        "product_id": 7,
        "supplier": "Steel Mill",
        "heat_number": "heat-3",
        "pieces": 4,
        "weight_kg": 1250.5,
        "purchase_rate": 42.75,
    }, [{"id": 7, "name": "Rebar 12mm"}])

    assert dialog.values() == (7, "Steel Mill", "heat-3", 4, 1250.5, 42.75)
    assert app


def test_stock_products_are_loaded_newest_first(monkeypatch):
    products = [{"id": 3}, {"id": 2}]
    query = MagicMock()
    query.execute.return_value.data = products
    client = MagicMock()
    client.table.return_value.select.return_value.order.return_value = query
    monkeypatch.setattr(stock, "supabase", client)

    assert stock.list_products() == products

    client.table.return_value.select.return_value.order.assert_called_once_with(
        "id", desc=True
    )
