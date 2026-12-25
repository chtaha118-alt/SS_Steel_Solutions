from ui.portal import Feedback
from ui.extras import CargoTruck
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QFrame, QTreeWidget, QTreeWidgetItem, QScrollArea,
)
from PySide6.QtCore import Qt, Signal
from ui.products_tab import ProductsTab
from ui.extras import CalculatorLauncher
from ui.orders_tab import OrdersTab, ORDER_FILTERS
from ui.payments_tab import PaymentsTab
from ui.theme import PORTAL_STYLESHEET
from ui.invoices_tab import InvoicesTab
from ui.quotations_tab import QuotationsTab
from ui.scrap_tab import ScrapTab
from ui.dashboard import Dashboard
from ui.planners import TruckPlanner, CuttingOptimizer
from ui.animations import fade_in
from ui.admin_accounts import AdminAccountTab, AdminApplicationsTab
from ui.extra_tabs import InwardTab, LedgerTab, ReportsTab


class AdminWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, user):
        super().__init__()
        self.setWindowTitle("STEEL SOLUTIONS - Admin Panel")
        self.resize(1200, 780)
        self.setMinimumSize(1000, 650)
        self.setStyleSheet(PORTAL_STYLESHEET)

        title = QLabel("STEEL SOLUTIONS")
        title.setObjectName("brandTitle")
        subtitle = QLabel("OPERATIONS CONTROL  /  STEEL MANAGEMENT")
        subtitle.setObjectName("mutedText")
        who = QLabel(f"{user['full_name']}  ({user['role']})")
        who.setObjectName("mutedText")
        out = QPushButton("Logout")
        out.clicked.connect(self.logout_requested.emit)

        brand = QVBoxLayout()
        brand.setSpacing(2)
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header = QHBoxLayout()
        header.setContentsMargins(18, 12, 18, 12)
        header.setSpacing(14)
        header.addLayout(brand)
        header.addStretch()
        status = QLabel("SYSTEM ONLINE")
        status.setObjectName("statusText")
        header.addWidget(status)
        header.addWidget(who)
        header.addWidget(out)
        header_frame = QFrame()
        header_frame.setObjectName("topBar")
        header_frame.setLayout(header)

        tabs = QTabWidget()
        tabs.setMinimumWidth(760)
        dashboard = Dashboard(user)
        tabs.addTab(dashboard, "Dashboard")
        stock_page = ProductsTab(can_edit=True)
        orders_page = OrdersTab(admin=True, can_delete=user["role"] == "admin")
        payments_page = PaymentsTab(user)
        invoices_page = InvoicesTab(user)
        tabs.addTab(stock_page, "Stock")
        tabs.addTab(orders_page, "Orders")
        tabs.addTab(payments_page, "Payments")
        tabs.addTab(invoices_page, "Invoices")
        tabs.addTab(QuotationsTab(), "Query / Quotation Maker")
        tabs.addTab(ScrapTab(user), "Scrap")
        from_feedback = Feedback(admin=True)
        from_feedback.refresh()
        tabs.addTab(from_feedback, "Feedback")
        tabs.addTab(CalculatorLauncher(), "Weight Calculator")
        tabs.addTab(CargoTruck(), "Truck Planner")
        tabs.addTab(CuttingOptimizer(), "Cutting Optimizer")
        inward_page = InwardTab()
        tabs.addTab(inward_page, "INWARD STOCK")
        tabs.addTab(LedgerTab(), "Ledger")
        tabs.addTab(ReportsTab(), "Reports")
        if user["role"] == "admin":
            tabs.addTab(AdminApplicationsTab(), "Admin Applications")
            tabs.addTab(AdminAccountTab(user), "My Admin Account")
        tabs.tabBar().hide()
        menu = QTreeWidget()
        menu.setFixedWidth(210)
        menu.setHeaderHidden(True)
        menu.setIndentation(18)
        menu.setStyleSheet(
            "QTreeWidget{background:#0f1114;border:0;outline:0}"
            "QTreeWidget::item{padding:9px 6px}"
            "QTreeWidget::item:selected{background:#22272e;color:#ff9a4d}"
        )
        stock_tab_index = tabs.indexOf(stock_page)
        inward_tab_index = tabs.indexOf(inward_page)
        invoice_tab_index = next(
            i for i in range(tabs.count()) if tabs.tabText(i) == "Invoices"
        )
        invoice_page = tabs.widget(invoice_tab_index)
        orders_tab_index = tabs.indexOf(orders_page)
        order_items = {}
        for i in range(tabs.count()):
            if i == inward_tab_index:
                continue
            label = tabs.tabText(i)
            item = QTreeWidgetItem([label])
            item.setData(0, Qt.UserRole, i)
            menu.addTopLevelItem(item)
            if i == stock_tab_index:
                child = QTreeWidgetItem(["INWARD STOCK"])
                child.setData(0, Qt.UserRole, inward_tab_index)
                item.addChild(child)
                item.setExpanded(True)
            if i == invoice_tab_index:
                for status in invoice_page.status_order:
                    child = QTreeWidgetItem([status])
                    child.setData(0, Qt.UserRole + 1, status)
                    item.addChild(child)
                item.setExpanded(True)
            if i == orders_tab_index:
                for key, title, _ in ORDER_FILTERS:
                    child = QTreeWidgetItem([title])
                    child.setData(0, Qt.UserRole + 2, key)
                    item.addChild(child)
                    order_items[key] = child
                item.setExpanded(True)

        def navigate_to(item, _column=0):
            order_filter = item.data(0, Qt.UserRole + 2)
            if order_filter:
                tabs.setCurrentIndex(orders_tab_index)
                orders_page.set_filter(order_filter)
                return
            status = item.data(0, Qt.UserRole + 1)
            if status:
                tabs.setCurrentIndex(invoice_tab_index)
                invoice_page.set_status(status)
                return
            index = item.data(0, Qt.UserRole)
            if index is not None:
                tabs.setCurrentIndex(index)

        menu.itemClicked.connect(navigate_to)
        menu.setCurrentItem(menu.topLevelItem(0))

        def navigate_to_label(target):
            for index in range(menu.topLevelItemCount()):
                item = menu.topLevelItem(index)
                if item.text(0) == target:
                    menu.setCurrentItem(item)
                    navigate_to(item)
                    return

        def open_from_dashboard(target):
            navigate_to_label(target)
            if target == "Orders":
                # The dashboard card counts pending orders, so open that section.
                orders_page.set_filter("pending")
                menu.setCurrentItem(order_items["pending"])

        def refresh_linked_pages():
            stock_page.refresh()
            payments_page.refresh()
            invoices_page.refresh_list()

        dashboard.navigate_requested.connect(open_from_dashboard)
        orders_page.filter_changed.connect(
            lambda key: menu.setCurrentItem(order_items[key])
        )
        orders_page.orders_changed.connect(refresh_linked_pages)
        orders_page.payments_requested.connect(lambda: navigate_to_label("Payments"))
        tab_area = QScrollArea()
        tab_area.setWidgetResizable(True)
        tab_area.setFrameShape(QFrame.NoFrame)
        tab_area.setWidget(tabs)
        body = QHBoxLayout()
        body.addWidget(menu)
        body.addWidget(tab_area, 1)
        tabs.currentChanged.connect(lambda i: fade_in(tabs.widget(i)))

        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        lay.addWidget(header_frame)
        lay.addLayout(body)
        self.setCentralWidget(root)
