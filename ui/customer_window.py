from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QButtonGroup, QFrame,
)
from PySide6.QtCore import Signal
from ui.products_tab import ProductsTab
from ui.calculator_widget import CalculatorWidget
from ui.orders_tab import OrdersTab
from ui.customer_account import CustomerAccountTab
from ui.customer_profile import CustomerProfileTab
from ui.theme import PORTAL_STYLESHEET


class CustomerWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, user):
        super().__init__()
        self.setWindowTitle("SS STEEL SOLUTIONS - Customer Portal")
        self.resize(1100, 720)
        self.setStyleSheet(PORTAL_STYLESHEET)

        title = QLabel("SS STEEL SOLUTIONS")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #17324d;")
        subtitle = QLabel("Customer portal")
        subtitle.setStyleSheet("color: #6b7785;")
        who = QLabel(user["full_name"])
        who.setStyleSheet("font-weight: 600; color: #334155;")
        out = QPushButton("Logout")
        out.clicked.connect(self.logout_requested.emit)

        header = QHBoxLayout()
        header.setSpacing(12)
        title_block = QVBoxLayout()
        title_block.setSpacing(2)
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block)
        header.addStretch()
        header.addWidget(who)
        header.addWidget(out)

        self.page_title = QLabel()
        self.page_title.setStyleSheet("font-size: 22px; font-weight: bold; color: #17324d;")
        self.page_description = QLabel()
        self.page_description.setStyleSheet("color: #6b7785;")

        pages = QStackedWidget()
        profile_page = CustomerProfileTab(user)
        profile_page.profile_saved.connect(who.setText)
        page_details = [
            (
                "Customer Profile",
                "View and update your name and address.",
                profile_page,
            ),
            (
                "Account & Security",
                "Change your email and password.",
                CustomerAccountTab(user),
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
                CalculatorWidget(),
            ),
        ]
        navigation = QVBoxLayout()
        navigation.setSpacing(8)
        nav_heading = QLabel("CUSTOMER MENU")
        nav_heading.setStyleSheet(
            "font-size: 11px; font-weight: bold; color: #8290a0; padding: 8px;"
        )
        navigation.addWidget(nav_heading)
        button_group = QButtonGroup(self)
        button_group.setExclusive(True)
        self.navigation_buttons = []
        for index, (name, description, page) in enumerate(page_details):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setMinimumHeight(44)
            button.setStyleSheet(
                "QPushButton { text-align: left; padding: 0 14px; border: 0; "
                "border-radius: 6px; color: #334155; background: transparent; }"
                "QPushButton:hover { background: #eaf0f6; }"
                "QPushButton:checked { color: #ffffff; background: #24577a; "
                "font-weight: bold; }"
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
            pages.addWidget(page)
        navigation.addStretch()

        sidebar = QWidget()
        sidebar.setFixedWidth(205)
        sidebar.setStyleSheet("background: #f3f6f9;")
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
        sidebar_line.setStyleSheet("color: #e1e7ed;")

        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(sidebar)
        body.addWidget(sidebar_line)
        body.addWidget(content_widget, 1)

        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(20, 14, 20, 20)
        lay.setSpacing(14)
        lay.addLayout(header)
        lay.addLayout(body, 1)
        self.setCentralWidget(root)
        self.navigation_buttons[0].click()

    def show_page(self, index, title, description):
        self.pages.setCurrentIndex(index)
        page = self.pages.widget(index)
        if isinstance(page, CustomerProfileTab):
            page.load_profile()
        self.page_title.setText(title)
        self.page_description.setText(description)
