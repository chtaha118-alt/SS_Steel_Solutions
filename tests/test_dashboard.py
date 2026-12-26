from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
import sys
import types

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
sys.modules.setdefault("core.supabase_client", fake)

from core import dashboard  # noqa: E402


class Query:
    def __init__(self, rows):
        self.rows = list(rows)

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, column, value):
        self.rows = [row for row in self.rows if row.get(column) == value]
        return self

    def in_(self, column, values):
        self.rows = [row for row in self.rows if row.get(column) in values]
        return self

    def gte(self, column, value):
        self.rows = [row for row in self.rows if row.get(column) >= value]
        return self

    def lt(self, column, value):
        self.rows = [row for row in self.rows if row.get(column) < value]
        return self

    def execute(self):
        return SimpleNamespace(data=self.rows, count=len(self.rows))


class DashboardClient:
    def __init__(self, data):
        self.data = data

    def table(self, name):
        return Query(self.data.get(name, []))


def test_dashboard_bills_only_approved_orders_and_subtracts_confirmed_advance(
        monkeypatch):
    now = datetime.now().astimezone()
    timestamp = now.isoformat()
    monkeypatch.setattr(dashboard, "supabase", DashboardClient({
        "invoices": [
            {"id": 100, "order_id": 10, "total": 100, "created_at": timestamp},
            {"id": 110, "order_id": 11, "total": 200, "created_at": timestamp},
            {"id": 120, "order_id": 12, "total": 300, "created_at": timestamp},
            {"id": 130, "order_id": 13, "total": 400, "created_at": timestamp},
            {"id": 140, "order_id": None, "total": 50, "created_at": timestamp},
        ],
        "orders": [
            {"id": 10, "status": "approved"},
            {"id": 11, "status": "pending"},
            {"id": 12, "status": "rejected"},
            {"id": 13, "status": "cancelled"},
        ],
        "payments": [
            {"amount": 20, "status": "confirmed", "reviewed_at": timestamp,
             "invoice_id": 100},
            {"amount": 40, "status": "confirmed", "reviewed_at": timestamp,
             "invoice_id": 130},
            {"amount": 30, "status": "pending", "reviewed_at": timestamp,
             "invoice_id": 100},
        ],
        "products": [],
    }))

    chart = dashboard.get_sales_vs_received()
    today = now.date()

    assert chart["billed_total"] == 150
    assert chart["received_total"] == 20
    assert chart["difference"] == 130
    assert chart["billed"][today] == 150

    metrics = dashboard.get_admin_dashboard_metrics()
    assert metrics["today_sales"] == 150
