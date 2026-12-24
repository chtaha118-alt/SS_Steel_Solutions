from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QButtonGroup, QFrame,
)
from PySide6.QtCore import Signal
from ui.products_tab import ProductsTab
from ui.extras import CalculatorLauncher, CargoTruck, MaterialAdvisor
from PySide6.QtWidgets import QScrollArea, QLineEdit
from ui.orders_tab import OrdersTab
from ui.customer_account import CustomerAccountTab
from ui.customer_profile import CustomerProfileTab
from ui.portal import Dashboard, Cart, Ledger, Feedback
from ui.theme import PORTAL_STYLESHEET


def scrollable(page):
    """Scroll instead of squeezing the fields when the window is short."""
    area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
    area.setWidget(page)
    area.viewport().setStyleSheet("background:transparent")
    page.setAutoFillBackground(False)
    page.setMinimumHeight(page.sizeHint().height())
    for field in page.findChildren(QLineEdit):
        field.setMinimumHeight(34)
    for button in page.findChildren(QPushButton):
        button.setMinimumHeight(36)
    page.setMinimumHeight(page.sizeHint().height())
    return area


class CustomerWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, user):
        super().__init__()
        self.setWindowTitle("STEEL SOLUTIONS - Customer Portal")
        self.resize(1200, 780)
        self.setStyleSheet(PORTAL_STYLESHEET)

        title = QLabel("STEEL SOLUTIONS")
        title.setObjectName("brandTitle")
        subtitle = QLabel("Customer portal")
        subtitle.setObjectName("mutedText")
        who = QLabel(user["full_name"])
        who.setObjectName("mutedText")
        out = QPushButton("Logout")
        out.clicked.connect(self.logout_requested.emit)

        title_block = QVBoxLayout()
        title_block.setSpacing(2)
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header = QHBoxLayout()
        header.setContentsMargins(18, 12, 18, 12)
        header.setSpacing(12)
        header.addLayout(title_block)
        header.addStretch()
        status = QLabel("CUSTOMER ACCESS")
        status.setObjectName("statusText")
        header.addWidget(status)
        header.addWidget(who)
        header.addWidget(out)
        header_frame = QFrame()
        header_frame.setObjectName("topBar")
        header_frame.setLayout(header)

        self.page_title = QLabel()
        self.page_title.setObjectName("sectionTitle")
        self.page_description = QLabel()
        self.page_description.setObjectName("mutedText")

        pages = QStackedWidget()
        profile_page = CustomerProfileTab(user)
        profile_page.profile_saved.connect(who.setText)
        truck = CargoTruck()
        page_details = [
            ("Dashboard", "Orders, payments and tracking.", Dashboard(user["id"])),
            (
                "Customer Profile",
                "View and update your name and address.",
                profile_page,
            ),
            (
                "Account & Security",
                "Change your email and password.",
                scrollable(CustomerAccountTab(user)),
            ),
            (
                "Catalog",
                "Browse available steel products and current stock.",
                ProductsTab(can_edit=False),
            ),
            (
                "My Orders",
                "Place orders, track their status, and manage payments.",
                OrdersTab(user_id=user["id"]),
            ),
            (
                "Weight Calculator",
                "Calculate steel weights before placing an order.",
                CalculatorLauncher(),
            ),
            ("Truck Loading", "Load products and see them on the truck.", truck),
            ("Cart", "Order several products together.", Cart(truck)),
            ("Ledger", "Payments and receipts.", Ledger(user["id"])),
            ("Feedback", "Send a complaint or suggestion.", Feedback()),
            ("Material Advisor", "Find the steel you need for your project.", MaterialAdvisor()),
        ]
        navigation = QVBoxLayout()
        navigation.setSpacing(8)
        nav_heading = QLabel("CUSTOMER MENU")
        nav_heading.setObjectName("mutedText")
        nav_heading.setStyleSheet("font-size: 10px; font-weight: bold; padding: 8px;")
        navigation.addWidget(nav_heading)
        button_group = QButtonGroup(self)
        button_group.setExclusive(True)
        self.navigation_buttons = []
        for index, (name, description, page) in enumerate(page_details):
            button = QPushButton(name.replace("&", "&&"))
            button.setObjectName("navigationButton")
            button.setCheckable(True)
            button.setMinimumHeight(36)
            button.setStyleSheet(
                "QPushButton { text-align: left; padding: 0 14px; border: 1px solid transparent; "
                "border-radius: 7px; color: #91a7be; background: transparent; }"
                "QPushButton:hover { color: #e4edf7; background: #22272e; "
                "border-color: #2c323a; }"
                "QPushButton:checked { color: #ff9a4d; background: #22272e; "
                "border: 1px solid #3a414b; font-weight: bold; }"
            )
            button_group.addButton(button, index)
            button.clicked.connect(
                lambda checked=False, page_index=index, title_text=name,
                description_text=description: self.show_page(
                    page_index, title_text, description_text
                )
            )
            navigation.addWidget(button)
            self.navigation_buttons.append(button)
            pages.addWidget(page if isinstance(page, (QScrollArea, CustomerProfileTab)) else scrollable(page))
        navigation.addStretch()

        sidebar = QWidget()
        sidebar.setFixedWidth(205)
        sidebar.setObjectName("sidebar")
        sidebar.setStyleSheet(
            "QWidget#sidebar { background: #0c1625; border: 1px solid #2c323a; "
            "border-radius: 10px; }"
        )
        sidebar.setLayout(navigation)

        content = QVBoxLayout()
        content.setContentsMargins(18, 16, 16, 16)
        content.setSpacing(10)
        content.addWidget(self.page_title)
        content.addWidget(self.page_description)
        content.addWidget(pages)
        self.pages = pages

        content_widget = QWidget()
        content_widget.setLayout(content)
        sidebar_line = QFrame()
        sidebar_line.setFrameShape(QFrame.VLine)
        sidebar_line.setStyleSheet("color: #2c323a;")

        body = QHBoxLayout()
        body.setSpacing(0)
        menu = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        menu.setWidget(sidebar)
        menu.setFixedWidth(215)
        menu.viewport().setStyleSheet("background:transparent")
        body.addWidget(menu)
        body.addWidget(sidebar_line)
        body.addWidget(content_widget, 1)

        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        lay.addWidget(header_frame)
        lay.addLayout(body, 1)
        self.setCentralWidget(root)
        self.navigation_buttons[0].click()

    def show_page(self, index, title, description):
        self.pages.setCurrentIndex(index)
        page = self.pages.widget(index)
        if isinstance(page, QScrollArea):
            page = page.widget()
        if isinstance(page, (Dashboard, Ledger, Feedback)):
            page.refresh()
        if isinstance(page, CustomerProfileTab):
            page.load_profile()
        self.page_title.setText(title)
        self.page_description.setText(description)
