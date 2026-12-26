from types import SimpleNamespace
from datetime import datetime

from core import invoices, ledger


class Query:
    def __init__(self, rows):
        self.rows = list(rows)

    def select(self, *_args, **_kwargs):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def in_(self, column, values):
        self.rows = [row for row in self.rows if row.get(column) in values]
        return self

    def execute(self):
        return SimpleNamespace(data=self.rows)


class InvoiceClient:
    def __init__(self):
        self.data = {
            "invoices": [
                {"id": 1, "order_id": 30, "total": 100, "created_at": "today"},
                {"id": 2, "order_id": 31, "total": 200, "created_at": "today"},
            ],
            "payments": [
                {"invoice_id": 1, "payment_stage": "advance", "amount": 50,
                 "status": "refunded"},
                {"invoice_id": 2, "payment_stage": "advance", "amount": 100,
                 "status": "confirmed"},
            ],
            "orders": [
                {"id": 30, "status": "cancelled"},
                {"id": 31, "status": "approved"},
            ],
        }

    def table(self, name):
        return Query(self.data[name])


def test_cancelled_order_invoice_has_no_balance_and_shows_refund(monkeypatch):
    monkeypatch.setattr(invoices, "supabase", InvoiceClient())

    rows = invoices.list_invoices()

    cancelled = rows[0]
    assert cancelled["status"] == "Refunded"
    assert cancelled["paid"] == 0
    assert cancelled["remaining"] == 0
    assert cancelled["refunded"] == 50

    active = rows[1]
    assert active["status"] == "Advance-paid"
    assert active["remaining"] == 100
    assert active["refunded"] == 0


def test_cancelled_invoice_is_excluded_from_admin_ledger_and_sales(monkeypatch):
    now = datetime.now().astimezone().isoformat()
    data = {
        "invoices": [
            {"id": 1, "customer_id": 5, "order_id": 30, "total": 100,
             "created_at": now},
            {"id": 2, "customer_id": 5, "order_id": 31, "total": 100,
             "created_at": now},
            {"id": 3, "customer_id": 5, "order_id": None, "total": 50,
             "created_at": now},
        ],
        "orders": [
            {"id": 30, "status": "cancelled"},
            {"id": 31, "status": "approved"},
        ],
        "payments": [
            {"invoice_id": 1, "amount": 50, "status": "refunded"},
            {"invoice_id": 2, "amount": 20, "status": "confirmed"},
        ],
        "customers": [{"id": 5, "name": "Customer"}],
    }

    class Client:
        def table(self, name):
            return Query(data[name])

    monkeypatch.setattr(ledger, "supabase", Client())

    assert ledger.ledger() == [("Customer", 150, 20, 130)]
    assert sum(value for _day, value in ledger.week_sales()) == 150
