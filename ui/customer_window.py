
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QButtonGroup, QFrame, QScrollArea, QLineEdit
)
from PySide6.QtCore import Signal, Qt

from ui.products_tab import ProductsTab
from ui.extras import CalculatorLauncher, MaterialQueryTab
from ui.orders_tab import OrdersTab
from ui.customer_account import CustomerAccountTab
from ui.admin_accounts import AdminApplicationTab
from ui.customer_profile import CustomerProfileTab
from ui.portal import Dashboard, Cart, OrderHistory, Feedback
from ui.theme import PORTAL_STYLESHEET


def scrollable(page):
    area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
    area.setWidget(page)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    area.viewport().setStyleSheet("background:transparent")
    page.setAutoFillBackground(False)
    page.setMinimumWidth(max(page.minimumWidth(), 680))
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
        self.setMinimumSize(1000, 650)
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

        page_details = [
            ("Dashboard", "Orders, payments and tracking.", Dashboard(user["id"])),
            ("Customer Profile", "View and update your name and address.", profile_page),
            ("Account & Security", "Change your email and password.", scrollable(CustomerAccountTab(user))),
            ("Catalog", "Browse available steel products and current stock.", ProductsTab(can_edit=False)),
            ("My Orders", "Place orders, track their status, and manage payments.", OrdersTab(user_id=user["id"])),
            ("Weight Calculator", "Calculate steel weights before placing an order.", CalculatorLauncher()),
            ("Cart", "Load products onto the truck and place your order.", Cart()),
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
            (
                "Admin Access",
                "Apply for an admin account and check your application.",
                AdminApplicationTab(user),
            ),
        ]

        # SIDEBAR NAVIGATION
        navigation = QVBoxLayout()
        navigation.setContentsMargins(10, 14, 10, 14)
        navigation.setSpacing(7)

        nav_heading = QLabel("CUSTOMER MENU")
        nav_heading.setObjectName("mutedText")
        nav_heading.setStyleSheet("""
            color: #ff941f;
            font-size: 11px;
            font-weight: bold;
            padding: 8px 10px;
            letter-spacing: 1px;
        """)

        navigation.addWidget(nav_heading)

        button_group = QButtonGroup(self)
        button_group.setExclusive(True)

        self.navigation_buttons = []

        for index, (name, description, page) in enumerate(page_details):

            button = QPushButton(name.replace("&", "&&"))
            button.setObjectName("navigationButton")
            button.setCheckable(True)
            button.setMinimumHeight(43)

            button.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    padding: 0px 13px;
                    border: 1px solid transparent;
                    border-radius: 8px;
                    color: #c4cbd2;
                    background: transparent;
                    font-size: 13px;
                }

                QPushButton:hover {
                    color: #ffffff;
                    background: #292c30;
                    border: 1px solid #8c5724;
                }

                QPushButton:checked {
                    color: #171717;
                    background: qlineargradient(
                        x1: 0, y1: 0, x2: 1, y2: 0,
                        stop: 0 #ff9f24,
                        stop: 1 #e8750a
                    );
                    border: 1px solid #ffad42;
                    font-weight: bold;
                }

                QPushButton:pressed {
                    background: #d66b08;
                }
            """)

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

        navigation.addStretch()

        # SIDEBAR DESIGN
        sidebar = QWidget()
        sidebar.setFixedWidth(215)
        sidebar.setObjectName("sidebar")

        sidebar.setStyleSheet("""
            QWidget#sidebar {
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 #202326,
                    stop: 0.5 #151719,
                    stop: 1 #25282b
                );
                border: 1px solid #45494d;
                border-radius: 12px;
            }
        """)

        sidebar.setLayout(navigation)

        # MAIN CONTENT
        content = QVBoxLayout()
        content.setContentsMargins(20, 16, 16, 16)
        content.setSpacing(10)

        content.addWidget(self.page_title)
        content.addWidget(self.page_description)
        content.addWidget(pages)

        self.pages = pages

        content_widget = QWidget()
        content_widget.setLayout(content)
        content_widget.setMinimumWidth(700)

        sidebar_line = QFrame()
        sidebar_line.setFrameShape(QFrame.VLine)
        sidebar_line.setStyleSheet(
            "color: #34383c;"
        )

        body = QHBoxLayout()
        body.setSpacing(0)

        menu = QScrollArea(
            widgetResizable=True,
            frameShape=QFrame.NoFrame
        )

        menu.setWidget(sidebar)
        menu.setFixedWidth(225)
        menu.viewport().setStyleSheet(
            "background: transparent;"
        )

        body.addWidget(menu)
        body.addWidget(sidebar_line)
        body.addWidget(content_widget, 1)

        # ROOT LAYOUT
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

        if isinstance(page, (Dashboard, OrderHistory, Feedback, MaterialQueryTab)):
            page.refresh()

        if isinstance(page, CustomerProfileTab):
            page.load_profile()

        if isinstance(page, AdminApplicationTab):
            page.refresh_application()

        self.page_title.setText(title)
        self.page_description.setText(description)
