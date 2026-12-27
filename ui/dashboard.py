from PySide6.QtCore import QThread, Signal, Qt, QSize, QTimer, QMargins
from PySide6.QtGui import QCursor, QColor, QPainter, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QToolTip, QStyle,
)
from PySide6.QtCharts import (
    QChart, QChartView, QBarSet, QStackedBarSeries, QLineSeries,
    QCategoryAxis,
)

from core.dashboard import get_admin_dashboard_metrics, get_sales_vs_received
from ui.animations import animate
from ui.theme import COLORS, SPACING, set_button_variant
from ui.app_header import navigation_icon, tinted_standard_icon


CHART_COLOURS = (
    "#F28C28", "#3B82F6", "#22C55E", "#A855F7", "#EC4899", "#14B8A6", "#EAB308",
)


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

    def __init__(self, title, target, icon_name, metric_type, unit):
        super().__init__()
        self.target = target
        self.metric_type = metric_type
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setObjectName("dashboardCard")
        self.setProperty("metricType", metric_type)
        self.setAccessibleName(f"{title}: open {target}")
        self.setToolTip(f"Open {target}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["sm"])

        heading_row = QHBoxLayout()
        heading_row.setSpacing(SPACING["sm"])
        icon_label = QLabel()
        icon_label.setObjectName("dashboardCardIcon")
        icon_label.setFixedSize(20, 20)
        icon_label.setPixmap(navigation_icon(self.style(), icon_name).pixmap(QSize(18, 18)))
        heading_row.addWidget(icon_label)
        heading = QLabel(title)
        heading.setObjectName("dashboardCardLabel")
        heading_row.addWidget(heading, 1)
        layout.addLayout(heading_row)

        self.value = QLabel("--")
        self.value.setObjectName("dashboardCardValue")
        layout.addWidget(self.value, 1)

        footer_row = QHBoxLayout()
        footer_row.setSpacing(SPACING["sm"])
        unit_label = QLabel(unit)
        unit_label.setObjectName("dashboardCardUnit")
        footer_row.addWidget(unit_label)
        footer_row.addStretch()
        footer = QLabel(f"View {target.lower()}")
        footer.setObjectName("dashboardCardAction")
        footer.setAlignment(Qt.AlignRight)
        footer_row.addWidget(footer)
        layout.addLayout(footer_row)

        self.setMinimumWidth(145)
        self.setFixedHeight(140)

    def _set_pressed(self, pressed):
        self.setProperty("pressed", pressed)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._set_pressed(True)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        was_pressed = self.property("pressed")
        self._set_pressed(False)
        if (
            was_pressed and event.button() == Qt.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            if not event.isAutoRepeat():
                self._set_pressed(True)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            was_pressed = self.property("pressed")
            self._set_pressed(False)
            if was_pressed and not event.isAutoRepeat():
                self.clicked.emit()
            event.accept()
            return
        super().keyReleaseEvent(event)


class Dashboard(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, user):
        super().__init__()
        self.user = user
        root = QVBoxLayout(self)
        root.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        root.setSpacing(SPACING["md"])

        name = (user.get("full_name") or "").strip()
        if not name:
            name = (user.get("email") or "").strip()
        if not name:
            name = "there"

        header = QHBoxLayout()
        header.setSpacing(SPACING["md"])
        heading_block = QVBoxLayout()
        heading_block.setSpacing(SPACING["xs"])
        heading = QLabel("Operations dashboard")
        heading.setObjectName("sectionTitle")
        greeting = QLabel(f"Welcome back, {name}")
        greeting.setObjectName("dashboardWelcome")
        subheading = QLabel("A clear view of sales, orders, payments and stock.")
        subheading.setObjectName("mutedText")
        heading_block.addWidget(heading)
        heading_block.addWidget(greeting)
        heading_block.addWidget(subheading)
        header.addLayout(heading_block, 1)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("dashboardRefreshButton")
        self.refresh_button.setIcon(
            tinted_standard_icon(self.style(), QStyle.SP_BrowserReload)
        )
        self.refresh_button.setIconSize(QSize(16, 16))
        self.refresh_button.setMinimumWidth(112)
        set_button_variant(self.refresh_button, "secondary")
        self.refresh_button.clicked.connect(self.load_metrics)
        header.addWidget(self.refresh_button, 0, Qt.AlignTop)
        root.addLayout(header)

        cards = QHBoxLayout()
        cards.setSpacing(SPACING["md"])
        self.cards = {
            "today_sales": DashboardCard(
                "Today's sales", "Invoices", "Invoices", "sales", "PKR"
            ),
            "pending_orders": DashboardCard(
                "Pending orders", "Orders", "Orders", "orders", "OPEN"
            ),
            "pending_payments": DashboardCard(
                "Pending payments", "Payments", "Payments", "payments", "OPEN"
            ),
            "low_stock": DashboardCard(
                "Low stock", "Stock", "Stock", "stock", "ITEMS"
            ),
        }
        for card in self.cards.values():
            card.clicked.connect(lambda card=card: self.navigate_requested.emit(card.target))
            cards.addWidget(card)
        root.addLayout(cards)

        chart_section = QFrame()
        chart_section.setObjectName("dashboardChartPanel")
        chart_layout = QVBoxLayout(chart_section)
        chart_layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        chart_layout.setSpacing(SPACING["sm"])

        chart_header = QHBoxLayout()
        chart_heading = QVBoxLayout()
        chart_heading.setSpacing(SPACING["xs"])
        chart_title = QLabel("Sales vs money received")
        chart_title.setObjectName("dashboardPanelTitle")
        chart_subtitle = QLabel("Coloured bars: daily billed sales. White line: money received.")
        chart_subtitle.setObjectName("dashboardPanelSubtitle")
        chart_heading.addWidget(chart_title)
        chart_heading.addWidget(chart_subtitle)
        chart_header.addLayout(chart_heading)
        chart_header.addStretch()
        self.period_buttons = {}
        for days in (7, 30):
            button = QPushButton(f"{days} days")
            button.setObjectName("dashboardPeriodButton")
            button.setCheckable(True)
            button.setFixedSize(78, 34)
            set_button_variant(button, "tertiary")
            button.clicked.connect(lambda checked=False, d=days: self.set_period(d))
            self.period_buttons[days] = button
            chart_header.addWidget(button)
        self.period_buttons[7].setChecked(True)
        chart_layout.addLayout(chart_header)

        totals = QHBoxLayout()
        totals.setSpacing(SPACING["sm"])
        self.total_labels = {}
        for key, title in (
            ("billed", "Billed"),
            ("received", "Received"),
            ("difference", "Difference"),
        ):
            box = QFrame()
            box.setObjectName("dashboardMetric")
            box.setProperty("metricType", key)
            box_layout = QVBoxLayout(box)
            box_layout.setContentsMargins(SPACING["md"], SPACING["sm"], SPACING["md"], SPACING["sm"])
            name = QLabel(title)
            name.setObjectName("mutedText")
            value = QLabel("PKR 0")
            value.setObjectName("dashboardTotalValue")
            box_layout.addWidget(name)
            box_layout.addWidget(value)
            totals.addWidget(box)
            self.total_labels[key] = value
        chart_layout.addLayout(totals)

        self.chart = QChart()
        self.chart.setBackgroundVisible(False)
        self.chart.setMargins(QMargins(8, 4, 8, 4))
        self.chart.setAnimationOptions(QChart.SeriesAnimations)
        self.chart.legend().setVisible(False)
        self.chart.legend().setLabelColor(QColor(COLORS["text"]))
        self.chart.legend().setAlignment(Qt.AlignBottom)

        self.chart_view = QChartView(self.chart)
        self.chart_view.setRenderHint(QPainter.Antialiasing)
        self.chart_view.setMinimumHeight(300)
        self.chart_view.setStyleSheet("border:0;background:transparent")
        chart_layout.addWidget(self.chart_view)

        self.empty_chart = QLabel("Loading sales and payment activity...")
        self.empty_chart.setObjectName("chartEmptyState")
        self.empty_chart.setAlignment(Qt.AlignCenter)
        self.empty_chart.setWordWrap(True)
        self.empty_chart.setMinimumHeight(300)
        self.chart_view.hide()
        chart_layout.addWidget(self.empty_chart)

        root.addWidget(chart_section)

        self.status = QLabel("")
        self.status.setObjectName("dashboardStatus")
        root.addWidget(self.status)
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._clear_status)

        root.addStretch(1)
        self.selected_days = 7
        self._worker = None
        self._refresh_pending = False
        self._chart_reload_pending = False
        self._last_chart_days = None
        self._metrics_error = None
        self._chart_error = None
        self._last_operation = "Dashboard updated."

    def showEvent(self, event):
        super().showEvent(event)
        self.load_metrics()

    def load_metrics(self):
        if self._worker is not None:
            self._refresh_pending = True
            self.status.setText("Refresh queued; finishing the current update...")
            self._set_refresh_busy(True)
            return
        self._set_refresh_busy(True)
        self._start_worker(load_metrics=True)

    def _set_refresh_busy(self, busy):
        self.refresh_button.setEnabled(not busy)
        self.refresh_button.setText("Refreshing..." if busy else "Refresh")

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
            self._last_operation = "Dashboard updated."
            self._status_timer.stop()
            self.status.setText("Refreshing dashboard data...")
        else:
            self._chart_error = None
            self._last_operation = "Chart updated."
            self._status_timer.stop()
            self.status.setText(f"Loading {self.selected_days}-day chart...")
        worker = _DashboardWorker(self.selected_days, load_metrics, self)
        worker.metrics_loaded.connect(self._display_metrics)
        worker.chart_loaded.connect(self._display_chart)
        worker.error.connect(self._display_error)
        worker.finished.connect(lambda: self._worker_finished(worker))
        self._worker = worker
        worker.start()

    def _display_metrics(self, metrics):
        animate(
            self,
            float(metrics["today_sales"]),
            lambda value: self.cards["today_sales"].value.setText(f"{value:,.2f}"),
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

        billed = [float(data["billed"][day]) for day in data["dates"]]
        received = [float(data["received"][day]) for day in data["dates"]]
        labels = [
            day.strftime("%d %b")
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
            self.empty_chart.setText(
                "Sales chart unavailable. Use Refresh to try again."
            )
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
            self._set_refresh_busy(False)
            self.status.setText(
                self._metrics_error or self._chart_error or self._last_operation
            )
            if not self._metrics_error and not self._chart_error:
                self._status_timer.start(3000)

    def _clear_status(self):
        if self._worker is None and self.status.text() in (
            "Dashboard updated.",
            "Chart updated.",
        ):
            self.status.clear()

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

        bar_series = QStackedBarSeries()
        for offset, colour in enumerate(CHART_COLOURS):
            day_set = QBarSet("Billed")
            day_set.setColor(QColor(colour))
            day_set.setBorderColor(QColor(colour))
            day_set.append([
                value if index % len(CHART_COLOURS) == offset else 0.0
                for index, value in enumerate(billed)
            ])
            day_set.hovered.connect(
                lambda status, index: self.show_bar_hover(
                    status, index, labels, billed, "Billed"
                )
            )
            bar_series.append(day_set)
        bar_series.setBarWidth(0.65)
        self.chart.addSeries(bar_series)

        received_series = QLineSeries()
        received_series.setName("Received")
        received_series.setColor(QColor("#F8FAFC"))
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
        x_axis.setLabelsColor(QColor(COLORS["secondary_text"]))
        x_axis.setLabelsFont(QFont("Segoe UI", 8))
        x_axis.setLinePenColor(QColor(COLORS["border"]))
        x_axis.setGridLineVisible(False)
        if len(labels) > 7:
            label_indices = sorted({
                round(step * (len(labels) - 1) / 6)
                for step in range(7)
            })
        else:
            label_indices = range(len(labels))
        x_axis.setStartValue(-0.5)
        for index in label_indices:
            x_axis.append(labels[index], index)
        x_axis.setRange(-0.5, len(labels) - 0.5)
        self.chart.addAxis(x_axis, Qt.AlignBottom)
        bar_series.attachAxis(x_axis)
        received_series.attachAxis(x_axis)

        maximum = max(billed + received, default=0)
        y_max = max(maximum * 1.15, 100)
        y_axis = QCategoryAxis()
        y_axis.setLabelsPosition(QCategoryAxis.AxisLabelsPositionOnValue)
        y_axis.setLabelsColor(QColor(COLORS["secondary_text"]))
        y_axis.setLabelsFont(QFont("Segoe UI", 8))
        y_axis.setLinePenColor(QColor(COLORS["border"]))
        y_axis.setTitleText("PKR")
        y_axis.setTitleFont(QFont("Segoe UI", 8))
        y_axis.setGridLineColor(QColor(COLORS["border"]))
        y_axis.setRange(0, y_max)
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
            y_axis.append(self.compact_amount(y_max * fraction), y_max * fraction)
        self.chart.addAxis(y_axis, Qt.AlignLeft)
        bar_series.attachAxis(y_axis)
        received_series.attachAxis(y_axis)

        self.chart.legend().setVisible(False)
        self.chart.legend().setLabelColor(QColor(COLORS["text"]))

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
