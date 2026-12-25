import math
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
        inward.record_receipt(7, "Supplier", "", 4, 1250.5, rate)

    client.table.assert_not_called()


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
