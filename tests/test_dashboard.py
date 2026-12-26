from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
import os
import sys
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
sys.modules.setdefault("core.supabase_client", fake)

from core import dashboard  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QSignalSpy, QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from ui import dashboard as dashboard_ui  # noqa: E402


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


def _dashboard_chart_data(days):
    from datetime import timedelta

    today = datetime.now().astimezone().date()
    dates = [
        today - timedelta(days=offset)
        for offset in range(days - 1, -1, -1)
    ]
    billed = {day: float(index * 1000) for index, day in enumerate(dates)}
    received = {day: float(index * 700) for index, day in enumerate(dates)}
    return {
        "dates": dates,
        "billed": billed,
        "received": received,
        "billed_total": sum(billed.values()),
        "received_total": sum(received.values()),
        "difference": sum(billed.values()) - sum(received.values()),
    }


def _wait_for_dashboard_worker(widget):
    for _ in range(100):
        QTest.qWait(10)
        if widget._worker is None:
            return
    raise AssertionError("Dashboard worker did not finish.")


def test_admin_dashboard_loading_refresh_chart_periods_errors_and_navigation(
        monkeypatch):
    app = QApplication.instance() or QApplication([])
    chart_requests = []
    chart_state = {"fails": False, "empty": False}

    def load_chart(days):
        chart_requests.append(days)
        if chart_state["fails"]:
            raise RuntimeError("test chart failure")
        data = _dashboard_chart_data(days)
        if chart_state["empty"]:
            data["billed"] = {day: 0.0 for day in data["dates"]}
            data["received"] = {day: 0.0 for day in data["dates"]}
            data["billed_total"] = 0.0
            data["received_total"] = 0.0
            data["difference"] = 0.0
        return data

    monkeypatch.setattr(dashboard_ui, "get_admin_dashboard_metrics", lambda: {
        "today_sales": 1234567.89,
        "pending_orders": 4,
        "pending_payments": 3,
        "low_stock": 2,
    })
    monkeypatch.setattr(dashboard_ui, "get_sales_vs_received", load_chart)

    widget = dashboard_ui.Dashboard({"full_name": "Test Operator"})
    widget.resize(1050, 720)
    widget.show()
    try:
        assert not widget.refresh_button.isEnabled()
        assert widget.refresh_button.text() == "Refreshing..."
        _wait_for_dashboard_worker(widget)
        QTest.qWait(300)
        assert chart_requests == [7]
        assert widget.cards["today_sales"].value.text() == "1,234,567.89"
        assert widget.chart.series()
        assert widget.refresh_button.isEnabled()

        navigation = QSignalSpy(widget.navigate_requested)
        for key, target in (
            ("today_sales", "Invoices"),
            ("pending_orders", "Orders"),
            ("pending_payments", "Payments"),
            ("low_stock", "Stock"),
        ):
            QTest.mouseClick(widget.cards[key].value, Qt.LeftButton)
            assert navigation.at(navigation.count() - 1)[0] == target
        assert navigation.count() == 4

        widget.set_period(30)
        _wait_for_dashboard_worker(widget)
        assert chart_requests[-1] == 30
        assert widget.period_buttons[30].isChecked()

        chart_state["fails"] = True
        widget.set_period(7)
        _wait_for_dashboard_worker(widget)
        assert "test chart failure" in widget.status.text()
        assert widget.chart_view.isHidden()
        assert not widget.empty_chart.isHidden()

        chart_state["fails"] = False
        widget.refresh_button.click()
        assert not widget.refresh_button.isEnabled()
        _wait_for_dashboard_worker(widget)
        assert widget.refresh_button.isEnabled()
        assert not widget.chart_view.isHidden()
        assert widget.status.text() == "Dashboard updated."

        chart_state["empty"] = True
        widget.set_period(30)
        _wait_for_dashboard_worker(widget)
        assert widget.chart_view.isHidden()
        assert "No sales or payments" in widget.empty_chart.text()
    finally:
        widget.close()
        app.processEvents()
