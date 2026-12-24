from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
)

from core.dashboard import get_admin_dashboard_metrics
from ui.animations import animate


class DashboardCard(QFrame):
    clicked = Signal()

    def __init__(self, title, accent, target):
        super().__init__()
        self.target = target
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setObjectName("dashboardCard")
        self.setStyleSheet(
            "QFrame#dashboardCard {"
            "background:#1c2023;border:1px solid #454b50;border-radius:12px;"
            "}"
            "QFrame#dashboardCard:hover {border-color:#ff7a1a;}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        heading = QLabel(title)
        heading.setStyleSheet("color:#aeb8c2;font-size:10pt;font-weight:600;")
        layout.addWidget(heading)

        self.value = QLabel("--")
        self.value.setStyleSheet(
            f"color:{accent};font-size:30px;font-weight:800;border:0;"
        )
        layout.addWidget(self.value)

        footer = QLabel("View details  ->")
        footer.setAlignment(Qt.AlignRight)
        footer.setStyleSheet("color:#818b94;font-size:9pt;border:0")
        layout.addWidget(footer)

        self.setFixedHeight(150)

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
            "today_sales": DashboardCard("Today's sales", "#ff9a4d", "Invoices"),
            "pending_orders": DashboardCard("Pending orders", "#e8edf2", "Orders"),
            "pending_payments": DashboardCard("Pending payments", "#f4b740", "Payments"),
            "low_stock": DashboardCard("Low stock", "#ff8a8a", "Stock"),
        }
        for card in self.cards.values():
            card.clicked.connect(lambda card=card: self.navigate_requested.emit(card.target))
            cards.addWidget(card)
        root.addLayout(cards)

        self.status = QLabel("")
        self.status.setObjectName("mutedText")
        root.addWidget(self.status)

        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.load_metrics)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(refresh)
        root.addLayout(actions)
        root.addStretch()

    def showEvent(self, event):
        super().showEvent(event)
        self.load_metrics()

    def load_metrics(self):
        try:
            metrics = get_admin_dashboard_metrics()
        except Exception as error:
            self.status.setText(f"Could not load dashboard: {error}")
            return

        self.status.setText("")
        animate(
            self,
            float(metrics["today_sales"]),
            lambda value: self.cards["today_sales"].value.setText(
                f"PKR {value:,.2f}"
            ),
        )
        animate(
            self,
            float(metrics["pending_orders"]),
            lambda value: self.cards["pending_orders"].value.setText(f"{value:.0f}"),
        )
        animate(
            self,
            float(metrics["pending_payments"]),
            lambda value: self.cards["pending_payments"].value.setText(f"{value:.0f}"),
        )
        animate(
            self,
            float(metrics["low_stock"]),
            lambda value: self.cards["low_stock"].value.setText(f"{value:.0f}"),
        )
