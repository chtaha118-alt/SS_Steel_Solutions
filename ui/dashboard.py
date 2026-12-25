from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QCursor, QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QGraphicsDropShadowEffect, QToolTip,
)
from PySide6.QtCharts import (
    QChart, QChartView, QBarSet, QBarSeries, QLineSeries,
    QCategoryAxis,
)

from core.dashboard import get_admin_dashboard_metrics, get_sales_vs_received
from ui.animations import animate


class _DashboardWorker(QThread):
    metrics_loaded = Signal(object)
    chart_loaded = Signal(int, object)
    error = Signal(str, int, str)

    def __init__(self, days, load_metrics, parent=None):
        super().__init__(parent)
        self.days = days
        self.load_metrics = load_metrics

    def run(self):
        if self.load_metrics:
            try:
                self.metrics_loaded.emit(get_admin_dashboard_metrics())
            except Exception as error:
                self.error.emit("metrics", self.days, str(error))
        try:
            self.chart_loaded.emit(self.days, get_sales_vs_received(self.days))
        except Exception as error:
            self.error.emit("chart", self.days, str(error))


class DashboardCard(QFrame):
    clicked = Signal()

    def __init__(self, title, target, gradient_start, gradient_end, text_colour,
                 icon):
        super().__init__()
        self.target = target
        self.base_y = 0
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setObjectName("dashboardCard")
        self.setStyleSheet(
            "QFrame#dashboardCard {"
            f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            f"stop:0 {gradient_start}, stop:1 {gradient_end});"
            "border:0;border-radius:12px;"
            "}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        icon_label = QLabel(icon)
        icon_label.setAlignment(Qt.AlignRight)
        icon_label.setStyleSheet(
            f"color:{text_colour};font-size:22px;font-weight:800;border:0;"
        )
        layout.addWidget(icon_label)

        heading = QLabel(title)
        heading.setStyleSheet(
            f"color:{text_colour};font-size:10pt;font-weight:700;border:0;"
        )
        layout.addWidget(heading)

        self.value = QLabel("--")
        self.value.setStyleSheet(
            f"color:{text_colour};font-size:30px;font-weight:800;border:0;"
        )
        layout.addWidget(self.value)

        footer = QLabel("View details  ->")
        footer.setAlignment(Qt.AlignRight)
        footer.setStyleSheet(
            f"color:{text_colour};font-size:9pt;font-weight:600;opacity:0.8;border:0"
        )
        layout.addWidget(footer)

        self.setFixedHeight(150)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(22)
        shadow.setOffset(0, 7)
        shadow.setColor(QColor(0, 0, 0, 110))
        self.setGraphicsEffect(shadow)
        self.shadow = shadow

    def enterEvent(self, event):
        self.shadow.setOffset(0, 11)
        self.shadow.setBlurRadius(28)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.shadow.setOffset(0, 7)
        self.shadow.setBlurRadius(22)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class Dashboard(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, user):
        super().__init__()
        self.user = user
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(14)

        name = (user.get("full_name") or "").strip()
        if not name:
            name = (user.get("email") or "").strip()
        if not name:
            name = "there"

        greeting = QLabel(f"Good to see you, {name}")
        greeting.setObjectName("sectionTitle")
        greeting.setStyleSheet("font-size:22px;font-weight:800;")
        root.addWidget(greeting)

        subheading = QLabel("Here is today's operations overview.")
        subheading.setObjectName("mutedText")
        root.addWidget(subheading)

        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.cards = {
            "today_sales": DashboardCard(
                "Today's sales", "Invoices", "#2414a6", "#5b21d6", "#ffffff", "PKR"
            ),
            "pending_orders": DashboardCard(
                "Pending orders", "Orders", "#007c91", "#00b8d4", "#ffffff", "!"
            ),
            "pending_payments": DashboardCard(
                "Pending payments", "Payments", "#ffb800", "#ffd60a", "#071e3d", "Rs"
            ),
            "low_stock": DashboardCard(
                "Low stock", "Stock", "#d6105c", "#ff2e7e", "#ffffff", "!"
            ),
        }
        for card in self.cards.values():
            card.clicked.connect(lambda card=card: self.navigate_requested.emit(card.target))
            cards.addWidget(card)
        root.addLayout(cards)

        chart_section = QFrame()
        chart_section.setStyleSheet(
            "QFrame{background:#15191c;border:1px solid #343b40;border-radius:12px}"
        )
        chart_layout = QVBoxLayout(chart_section)
        chart_layout.setContentsMargins(14, 12, 14, 12)
        chart_layout.setSpacing(8)

        chart_header = QHBoxLayout()
        chart_title = QLabel("Sales vs money received")
        chart_title.setStyleSheet("font-size:16px;font-weight:800;border:0")
        chart_header.addWidget(chart_title)
        chart_header.addStretch()
        self.period_buttons = {}
        for days in (7, 30):
            button = QPushButton(f"{days} days")
            button.setCheckable(True)
            button.setFixedHeight(32)
            button.clicked.connect(lambda checked=False, d=days: self.set_period(d))
            self.period_buttons[days] = button
            chart_header.addWidget(button)
        self.period_buttons[7].setChecked(True)
        chart_layout.addLayout(chart_header)

        totals = QHBoxLayout()
        totals.setSpacing(10)
        self.total_labels = {}
        for key, title, colour in (
            ("billed", "Billed", "#5b7cfa"),
            ("received", "Received", "#00b8d4"),
            ("difference", "Difference", "#f4b740"),
        ):
            box = QFrame()
            box.setStyleSheet(
                f"QFrame{{background:#1c2023;border:1px solid #454b50;"
                f"border-left:3px solid {colour};border-radius:8px}}"
            )
            box_layout = QVBoxLayout(box)
            box_layout.setContentsMargins(12, 8, 12, 8)
            name = QLabel(title)
            name.setStyleSheet("color:#aeb8c2;font-size:9pt;border:0")
            value = QLabel("PKR 0")
            value.setStyleSheet("font-size:15px;font-weight:800;border:0")
            box_layout.addWidget(name)
            box_layout.addWidget(value)
            totals.addWidget(box)
            self.total_labels[key] = value
        chart_layout.addLayout(totals)

        self.chart = QChart()
        self.chart.setBackgroundVisible(False)
        self.chart.setAnimationOptions(QChart.SeriesAnimations)
        self.chart.legend().setVisible(True)
        self.chart.legend().setLabelColor(QColor("#e8edf2"))

        self.chart_view = QChartView(self.chart)
        self.chart_view.setRenderHint(QPainter.Antialiasing)
        self.chart_view.setMinimumHeight(280)
        self.chart_view.setStyleSheet("border:0;background:transparent")
        chart_layout.addWidget(self.chart_view)

        self.empty_chart = QLabel("No sales or payments have been recorded for this period.")
        self.empty_chart.setAlignment(Qt.AlignCenter)
        self.empty_chart.setMinimumHeight(280)
        self.empty_chart.setStyleSheet(
            "color:#aeb8c2;font-size:12pt;border:1px dashed #454b50;border-radius:8px"
        )
        self.empty_chart.hide()
        chart_layout.addWidget(self.empty_chart)

        root.addWidget(chart_section)

        self.status = QLabel("")
        self.status.setObjectName("mutedText")
        root.addWidget(self.status)

        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.load_metrics)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(refresh)
        root.addLayout(actions)
        root.addStretch(1)
        self.selected_days = 7
        self._worker = None
        self._refresh_pending = False
        self._chart_reload_pending = False
        self._last_chart_days = None
        self._metrics_error = None
        self._chart_error = None

    def showEvent(self, event):
        super().showEvent(event)
        self.load_metrics()

    def load_metrics(self):
        if self._worker is not None:
            self._refresh_pending = True
            return
        self._start_worker(load_metrics=True)

    def _start_worker(self, load_metrics):
        if self._worker is not None:
            if load_metrics:
                self._refresh_pending = True
            else:
                self._chart_reload_pending = True
            return
        if load_metrics:
            self._metrics_error = None
            self._chart_error = None
        else:
            self._chart_error = None
        self.status.setText("Loading dashboard...")
        worker = _DashboardWorker(self.selected_days, load_metrics, self)
        worker.metrics_loaded.connect(self._display_metrics)
        worker.chart_loaded.connect(self._display_chart)
        worker.error.connect(self._display_error)
        worker.finished.connect(lambda: self._worker_finished(worker))
        self._worker = worker
        worker.start()

    def _display_metrics(self, metrics):
        self.status.setText("")
        animate(
            self,
            float(metrics["today_sales"]),
            lambda value: self.cards["today_sales"].value.setText(
                f"PKR {value:,.2f}"
            ),
            ms=250,
        )
        animate(
            self,
            float(metrics["pending_orders"]),
            lambda value: self.cards["pending_orders"].value.setText(f"{value:.0f}"),
            ms=250,
        )
        animate(
            self,
            float(metrics["pending_payments"]),
            lambda value: self.cards["pending_payments"].value.setText(f"{value:.0f}"),
            ms=250,
        )
        animate(
            self,
            float(metrics["low_stock"]),
            lambda value: self.cards["low_stock"].value.setText(f"{value:.0f}"),
            ms=250,
        )

    def set_period(self, days):
        self.selected_days = days
        for period, button in self.period_buttons.items():
            button.setChecked(period == days)
        self.load_chart()

    def load_chart(self):
        if self._worker is not None:
            self._chart_reload_pending = True
            return
        self._start_worker(load_metrics=False)

    def _display_chart(self, days, data):
        if days != self.selected_days:
            return
        self._last_chart_days = days
        self._chart_error = None
        self.status.setText(self._metrics_error or "")

        billed = [float(data["billed"][day]) for day in data["dates"]]
        received = [float(data["received"][day]) for day in data["dates"]]
        labels = [
            day.strftime("%d %b") if days == 7 else day.strftime("%d")
            for day in data["dates"]
        ]

        self._render_chart(data, billed, received, labels)

    def _display_error(self, kind, days, error):
        if kind == "metrics":
            self._metrics_error = f"Could not load dashboard: {error}"
        elif days == self.selected_days:
            self._last_chart_days = days
            self._chart_error = f"Could not load sales chart: {error}"
            self.chart_view.hide()
            self.empty_chart.setText("Could not load sales chart. Use Refresh to try again.")
            self.empty_chart.show()
        self.status.setText(self._metrics_error or self._chart_error or "")

    def _worker_finished(self, worker):
        if worker is not self._worker:
            return
        self._worker = None
        worker.deleteLater()
        if self._refresh_pending:
            self._refresh_pending = False
            self._chart_reload_pending = False
            self.load_metrics()
        elif (self._chart_reload_pending
              or self._last_chart_days != self.selected_days):
            self._chart_reload_pending = False
            self.load_chart()
        else:
            self.status.setText(self._metrics_error or self._chart_error or "")

    def _render_chart(self, data, billed, received, labels):
        self.total_labels["billed"].setText(
            f"PKR {float(data['billed_total']):,.2f}"
        )
        self.total_labels["received"].setText(
            f"PKR {float(data['received_total']):,.2f}"
        )
        self.total_labels["difference"].setText(
            f"PKR {float(data['difference']):,.2f}"
        )

        if not any(billed) and not any(received):
            self.chart_view.hide()
            self.empty_chart.setText(
                "No sales or payments have been recorded for this period."
            )
            self.empty_chart.show()
            return

        self.empty_chart.hide()
        self.chart_view.show()

        while self.chart.series():
            self.chart.removeSeries(self.chart.series()[0])
        for axis in list(self.chart.axes()):
            self.chart.removeAxis(axis)

        billed_set = QBarSet("Billed")
        billed_set.setColor(QColor("#5b7cfa"))
        billed_set.setBorderColor(QColor("#7f98ff"))
        billed_set.append(billed)
        billed_set.hovered.connect(
            lambda status, index: self.show_bar_hover(
                status, index, labels, billed, "Billed"
            )
        )

        bar_series = QBarSeries()
        bar_series.append(billed_set)
        bar_series.setBarWidth(0.65)
        self.chart.addSeries(bar_series)

        received_series = QLineSeries()
        received_series.setName("Received")
        received_series.setColor(QColor("#00d4ff"))
        pen = received_series.pen()
        pen.setWidth(3)
        received_series.setPen(pen)
        received_series.setPointsVisible(True)
        for index, amount in enumerate(received):
            received_series.append(index, amount)
        received_series.hovered.connect(
            lambda point, status: self.show_line_hover(
                status, int(round(point.x())), labels, received
            )
        )
        self.chart.addSeries(received_series)

        x_axis = QCategoryAxis()
        x_axis.setLabelsPosition(QCategoryAxis.AxisLabelsPositionOnValue)
        x_axis.setLabelsColor(QColor("#aeb8c2"))
        x_axis.setGridLineVisible(False)
        for index, label in enumerate(labels):
            x_axis.append(label, index)
        x_axis.setRange(0, max(len(labels) - 1, 1))
        self.chart.addAxis(x_axis, Qt.AlignBottom)
        bar_series.attachAxis(x_axis)
        received_series.attachAxis(x_axis)

        maximum = max(billed + received, default=0)
        y_max = max(maximum * 1.15, 100)
        y_axis = QCategoryAxis()
        y_axis.setLabelsPosition(QCategoryAxis.AxisLabelsPositionOnValue)
        y_axis.setLabelsColor(QColor("#aeb8c2"))
        y_axis.setGridLineColor(QColor("#343b40"))
        y_axis.setRange(0, y_max)
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
            y_axis.append(self.compact_amount(y_max * fraction), y_max * fraction)
        self.chart.addAxis(y_axis, Qt.AlignLeft)
        bar_series.attachAxis(y_axis)
        received_series.attachAxis(y_axis)

        self.chart.legend().setVisible(True)
        self.chart.legend().setLabelColor(QColor("#e8edf2"))

    @staticmethod
    def compact_amount(amount):
        amount = float(amount)
        if amount >= 10_000_000:
            value = amount / 10_000_000
            return f"{value:.1f}".rstrip("0").rstrip(".") + "Cr"
        if amount >= 100_000:
            value = amount / 100_000
            return f"{value:.1f}".rstrip("0").rstrip(".") + "L"
        if amount >= 1_000:
            value = amount / 1_000
            return f"{value:.1f}".rstrip("0").rstrip(".") + "K"
        return f"{amount:.0f}"

    def show_bar_hover(self, status, index, labels, values, name):
        if not status or index < 0 or index >= len(labels):
            QToolTip.hideText()
            return
        QToolTip.showText(
            QCursor.pos(),
            f"{name}\n{labels[index]}\nPKR {float(values[index]):,.2f}",
        )

    def show_line_hover(self, status, index, labels, values):
        if not status or index < 0 or index >= len(labels):
            QToolTip.hideText()
            return
        QToolTip.showText(
            QCursor.pos(),
            f"Received\n{labels[index]}\nPKR {float(values[index]):,.2f}",
        )
