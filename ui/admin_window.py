from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTabWidget
from PySide6.QtCore import Signal
from ui.products_tab import ProductsTab
from ui.calculator_widget import CalculatorWidget
from ui.orders_tab import OrdersTab
from ui.payments_tab import PaymentsTab
from ui.theme import PORTAL_STYLESHEET
from ui.invoices_tab import InvoicesTab
from ui.scrap_tab import ScrapTab


class AdminWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, user):
        super().__init__()
        self.setWindowTitle("SS STEEL SOLUTIONS - Admin Panel")
        self.resize(1000, 700)
        self.setStyleSheet(PORTAL_STYLESHEET)

        title = QLabel("SS STEEL SOLUTIONS")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        who = QLabel(f"{user['full_name']}  ({user['role']})")
        out = QPushButton("Logout")
        out.clicked.connect(self.logout_requested.emit)

        header = QHBoxLayout()
        header.setSpacing(12)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(who)
        header.addWidget(out)

        tabs = QTabWidget()
        tabs.addTab(ProductsTab(can_edit=True), "Stock")
        tabs.addTab(OrdersTab(admin=True, can_delete=user["role"] == "admin"), "Orders")
        tabs.addTab(PaymentsTab(user), "Payments")
        tabs.addTab(InvoicesTab(user), "Invoices")
        tabs.addTab(ScrapTab(user), "Scrap")
        tabs.addTab(CalculatorWidget(), "Weight Calculator")
        # Next steps: Inward, Cutting, Ledger, Reports

        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(14)
        lay.addLayout(header)
        lay.addWidget(tabs)
        self.setCentralWidget(root)
