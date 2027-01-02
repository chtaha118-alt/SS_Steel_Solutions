from ui.portal import Feedback
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QFrame, QTreeWidget, QTreeWidgetItem, QScrollArea, QLabel,
)
from PySide6.QtCore import Qt, Signal, QSize
from ui.products_tab import ProductsTab
from ui.extras import CalculatorLauncher
from ui.orders_tab import OrdersTab, ORDER_FILTERS
from ui.payments_tab import PaymentsTab
from ui.theme import PORTAL_STYLESHEET, SHELL_SIDEBAR_WIDTH, SPACING
from ui.invoices_tab import InvoicesTab
from ui.quotations_tab import QuotationsTab
from ui.scrap_tab import ScrapTab
from ui.dashboard import Dashboard
from ui.animations import fade_in
from ui.extra_tabs import InwardTab, LedgerTab, ReportsTab
from ui.app_header import AppHeader, navigation_icon
from ui.registered_users_tab import RegisteredUsersTab


class AdminWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, user):
        super().__init__()
        self.setWindowTitle("STEEL SOLUTIONS - Admin Panel")
        self.resize(1200, 780)
        self.setMinimumSize(900, 560)
        self.setStyleSheet(PORTAL_STYLESHEET)

        header = AppHeader(
            "Admin",
            user.get("full_name") or user.get("email") or "Admin",
        )
        for label in header.findChildren(QLabel):
            if label.text() == "ST":
                label.hide()
        header.logout_requested.connect(self.logout_requested.emit)

        tabs = QTabWidget()
        tabs.setMinimumWidth(600)
        dashboard = Dashboard(user)
        tabs.addTab(dashboard, "Dashboard")
        registered_users_page = RegisteredUsersTab()
        tabs.addTab(registered_users_page, "Registered Users")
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
        inward_page = InwardTab()
        tabs.addTab(inward_page, "INWARD STOCK")
        tabs.addTab(LedgerTab(), "Ledger")
        tabs.addTab(ReportsTab(), "Reports")
        tabs.tabBar().hide()
        menu = QTreeWidget()
        menu.setFixedWidth(SHELL_SIDEBAR_WIDTH)
        menu.setObjectName("adminNavigation")
        menu.setCursor(Qt.PointingHandCursor)
        menu.setHeaderHidden(True)
        menu.setIndentation(18)
        menu.setIconSize(QSize(18, 18))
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
            item.setIcon(0, navigation_icon(self.style(), label))
            item.setData(0, Qt.UserRole, i)
            menu.addTopLevelItem(item)
            if i == stock_tab_index:
                child = QTreeWidgetItem(["INWARD STOCK"])
                child.setIcon(0, navigation_icon(self.style(), "INWARD STOCK"))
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

        order_titles = {key: title for key, title, _ in ORDER_FILTERS}

        def refresh_page(page):
            if page in (stock_page, payments_page, from_feedback):
                page.refresh()
            elif page is invoices_page:
                page.refresh_list()

        def navigate_to(item, _column=0):
            order_filter = item.data(0, Qt.UserRole + 2)
            if order_filter:
                tabs.setCurrentIndex(orders_tab_index)
                orders_page.set_filter(order_filter)
                header.set_context(f"Orders / {order_titles[order_filter]}")
                return
            status = item.data(0, Qt.UserRole + 1)
            if status:
                tabs.setCurrentIndex(invoice_tab_index)
                invoice_page.set_status(status)
                invoice_page.refresh_list()
                header.set_context(f"Invoices / {status}")
                return
            index = item.data(0, Qt.UserRole)
            if index is not None:
                tabs.setCurrentIndex(index)
                header.set_context(tabs.tabText(index))
                page = tabs.widget(index)
                refresh_page(page)
                if isinstance(page, CalculatorLauncher):
                    page.open()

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
                orders_page.set_filter("pending")
                menu.setCurrentItem(order_items["pending"])
                header.set_context(f"Orders / {order_titles['pending']}")

        def refresh_linked_pages():
            stock_page.refresh()
            payments_page.refresh()
            invoices_page.refresh_list()

        dashboard.navigate_requested.connect(open_from_dashboard)

        def sync_order_filter(key):
            if key in order_items:
                menu.setCurrentItem(order_items[key])
                header.set_context(f"Orders / {order_titles[key]}")

        orders_page.filter_changed.connect(sync_order_filter)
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
        lay.setContentsMargins(
            SPACING["lg"], SPACING["md"], SPACING["lg"], SPACING["lg"]
        )
        lay.setSpacing(SPACING["md"])
        lay.addWidget(header)
        lay.addLayout(body)
        self.setCentralWidget(root)