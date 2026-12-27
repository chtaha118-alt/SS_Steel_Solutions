from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QButtonGroup, QFrame, QScrollArea, QLineEdit
)
from PySide6.QtCore import Signal, Qt, QSize
from ui.products_tab import ProductsTab
from ui.extras import MaterialQueryTab, CalculatorLauncher
from ui.orders_tab import OrdersTab
from ui.customer_account import CustomerAccountTab
from ui.customer_profile import CustomerProfileTab
from ui.portal import Dashboard, Cart, OrderHistory, Feedback
from ui.theme import PORTAL_STYLESHEET, SHELL_SIDEBAR_WIDTH, SPACING
from ui.animations import fade_in
from ui.app_header import AppHeader, navigation_icon


def _clear_background(area):
    # Scoped by name so the rule does not cascade to buttons inside the area.
    area.viewport().setObjectName("clearViewport")
    area.viewport().setStyleSheet(
        "QWidget#clearViewport { background: transparent; }"
    )


def scrollable(page):
    area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
    area.setWidget(page)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    _clear_background(area)
    page.setAutoFillBackground(False)
    page.setMinimumWidth(max(page.minimumWidth(), 560))
    page.setMinimumHeight(page.sizeHint().height())

    for field in page.findChildren(QLineEdit):
        field.setMinimumHeight(34)

    for button in page.findChildren(QPushButton):
        button.setMinimumHeight(36)

    return area


class CustomerWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, user):
        super().__init__()

        self.setWindowTitle("STEEL SOLUTIONS - Customer Portal")
        self.resize(1200, 780)
        self.setMinimumSize(900, 560)
        self.setStyleSheet(PORTAL_STYLESHEET)

        header = AppHeader(
            "Customer",
            user.get("full_name") or user.get("email") or "Customer",
        )
        self.header = header
        for label in header.findChildren(QLabel):
            if label.text() == "ST":
                label.hide()
        header.logout_requested.connect(self.logout_requested.emit)

        self.page_title = QLabel()
        self.page_title.setObjectName("sectionTitle")

        self.page_description = QLabel()
        self.page_description.setObjectName("mutedText")

        pages = QStackedWidget()
        pages.currentChanged.connect(lambda index: fade_in(pages.widget(index)))

        profile_page = CustomerProfileTab(user)
        profile_page.profile_saved.connect(header.set_user_name)
        customer_name = user.get("full_name") or user.get("email") or "Customer"
        dashboard_page = Dashboard(user["id"], customer_name)
        catalog_page = ProductsTab(can_edit=False)
        orders_page = OrdersTab(user_id=user["id"])
        calculator_page = CalculatorLauncher()
        cart_page = Cart()
        self.cart_page = cart_page

        page_details = [
            ("Dashboard", "Orders, payments and tracking.", dashboard_page),
            ("Customer Profile", "View and update your name and address.", profile_page),
            ("Account & Security", "Change your email and password.", scrollable(CustomerAccountTab(user))),
            ("Catalog", "Browse available steel products and current stock.", catalog_page),
            ("My Orders", "Place orders, track their status, and manage payments.", orders_page),
            ("Weight Calculator", "Calculate steel weights before placing an order.", calculator_page),
            ("Cart", "Review products, quantities, current rates and your order total.", cart_page),
            (
                "Order History",
                "View completed, dispatched, fully paid orders and invoices.",
                OrderHistory(user["id"]),
            ),
            ("Feedback", "Send a complaint or suggestion.", Feedback()),
            (
                "Material Query",
                "Describe your project and request an admin quotation.",
                MaterialQueryTab(user),
            ),
        ]

        # SIDEBAR NAVIGATION
        navigation = QVBoxLayout()
        navigation.setContentsMargins(SPACING["sm"], SPACING["md"], SPACING["sm"], SPACING["md"])
        navigation.setSpacing(SPACING["sm"])

        nav_heading = QLabel("CUSTOMER MENU")
        nav_heading.setObjectName("navigationHeading")

        navigation.addWidget(nav_heading)
        self.page_indices = {
            name: index for index, (name, _description, _page) in enumerate(page_details)
        }
        navigation_sections = {
            1: "ACCOUNT",
            3: "SHOP & ORDERS",
            8: "SUPPORT",
        }

        button_group = QButtonGroup(self)
        button_group.setExclusive(True)

        self.navigation_buttons = []

        for index, (name, description, page) in enumerate(page_details):
            if index in navigation_sections:
                section = QLabel(navigation_sections[index])
                section.setObjectName("navigationHeading")
                navigation.addWidget(section)

            button = QPushButton(name.replace("&", "&&"))
            button.setObjectName("navigationButton")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(43)
            button.setIcon(navigation_icon(self.style(), name))
            button.setIconSize(QSize(18, 18))

            button_group.addButton(button, index)

            button.clicked.connect(
                lambda checked=False, page_index=index,
                title_text=name, description_text=description:
                self.show_page(
                    page_index, title_text, description_text
                )
            )

            navigation.addWidget(button)
            self.navigation_buttons.append(button)

            pages.addWidget(
                page if isinstance(
                    page, (QScrollArea, CustomerProfileTab)
                ) else scrollable(page)
            )

        catalog_page.add_to_cart_requested.connect(self.add_catalog_to_cart)
        dashboard_page.navigate_requested.connect(self.navigate_to_page)
        navigation.addStretch()

        # SIDEBAR DESIGN
        sidebar = QWidget()
        sidebar.setFixedWidth(SHELL_SIDEBAR_WIDTH)
        sidebar.setObjectName("sidebar")

        sidebar.setLayout(navigation)

        # MAIN CONTENT
        content = QVBoxLayout()
        content.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        content.setSpacing(SPACING["sm"])

        content.addWidget(self.page_title)
        content.addWidget(self.page_description)
        content.addWidget(pages)

        self.pages = pages

        content_widget = QWidget()
        content_widget.setLayout(content)
        content_widget.setMinimumWidth(600)

        sidebar_line = QFrame()
        sidebar_line.setObjectName("sidebarDivider")
        sidebar_line.setFrameShape(QFrame.VLine)

        body = QHBoxLayout()
        body.setSpacing(SPACING["sm"])

        menu = QScrollArea(
            widgetResizable=True,
            frameShape=QFrame.NoFrame
        )

        menu.setWidget(sidebar)
        menu.setFixedWidth(SHELL_SIDEBAR_WIDTH)
        _clear_background(menu)

        body.addWidget(menu)
        body.addWidget(sidebar_line)
        body.addWidget(content_widget, 1)

        # ROOT LAYOUT
        root = QWidget()

        lay = QVBoxLayout(root)
        lay.setContentsMargins(
            SPACING["lg"], SPACING["md"], SPACING["lg"], SPACING["lg"]
        )
        lay.setSpacing(SPACING["md"])

        lay.addWidget(header)
        lay.addLayout(body, 1)

        self.setCentralWidget(root)

        self.navigation_buttons[0].click()

    def show_page(self, index, title, description):

        self.pages.setCurrentIndex(index)
        self.header.set_context(title)

        page = self.pages.widget(index)

        if isinstance(page, QScrollArea):
            page = page.widget()

        if isinstance(
            page,
            (Dashboard, ProductsTab, OrdersTab, OrderHistory, Feedback, MaterialQueryTab),
        ):
            page.refresh()

        if isinstance(page, CustomerProfileTab):
            page.load_profile()

        if isinstance(page, CalculatorLauncher):
            page.open()

        self.page_title.setText(title)
        self.page_description.setText(description)

    def navigate_to_page(self, name):
        index = self.page_indices.get(name)
        if index is not None:
            self.navigation_buttons[index].click()

    def add_catalog_to_cart(self, product, quantity):
        if self.cart_page.add_catalog_product(product["id"], quantity):
            self.navigate_to_page("Cart")