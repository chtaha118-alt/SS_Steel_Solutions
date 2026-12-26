from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMenu, QStyle, QToolButton, QVBoxLayout,
)

from ui.theme import COLORS, SPACING


NAVIGATION_ICONS = {
    "Dashboard": QStyle.SP_ComputerIcon,
    "Stock": QStyle.SP_DriveHDIcon,
    "Orders": QStyle.SP_FileDialogListView,
    "Payments": QStyle.SP_DialogApplyButton,
    "Invoices": QStyle.SP_FileIcon,
    "Query / Quotation Maker": QStyle.SP_FileDialogContentsView,
    "Scrap": QStyle.SP_TrashIcon,
    "Feedback": QStyle.SP_MessageBoxInformation,
    "Weight Calculator": QStyle.SP_ComputerIcon,
    "INWARD STOCK": QStyle.SP_DirOpenIcon,
    "Ledger": QStyle.SP_FileDialogDetailedView,
    "Reports": QStyle.SP_FileDialogInfoView,
    "Customer Profile": QStyle.SP_FileDialogInfoView,
    "Account & Security": QStyle.SP_DialogApplyButton,
    "Catalog": QStyle.SP_DriveHDIcon,
    "My Orders": QStyle.SP_FileDialogListView,
    "Cart": QStyle.SP_DialogApplyButton,
    "Order History": QStyle.SP_FileDialogDetailedView,
    "Material Query": QStyle.SP_FileDialogContentsView,
}


def tinted_standard_icon(style, standard_icon, size=18):
    source = style.standardIcon(standard_icon).pixmap(size, size)
    tinted = QPixmap(source.size())
    tinted.fill(Qt.transparent)
    painter = QPainter(tinted)
    painter.drawPixmap(0, 0, source)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(tinted.rect(), QColor(COLORS["steel_blue"]))
    painter.end()
    return QIcon(tinted)


def navigation_icon(style, label):
    standard_icon = NAVIGATION_ICONS.get(label)
    if standard_icon is None:
        return QIcon()
    return tinted_standard_icon(style, standard_icon)


def _avatar_icon(name):
    words = [word for word in name.strip().split() if word]
    initials = "".join(word[0] for word in words[:2]).upper() or "SS"
    pixmap = QPixmap(28, 28)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#344B5C"))
    painter.drawEllipse(0, 0, 28, 28)
    painter.setPen(QColor(COLORS["text"]))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, initials)
    painter.end()
    return QIcon(pixmap)


class AppHeader(QFrame):
    logout_requested = Signal()

    def __init__(self, portal, user_name, parent=None):
        super().__init__(parent)
        self.portal = portal.upper()
        self.setObjectName("topBar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(
            SPACING["md"], SPACING["sm"], SPACING["md"], SPACING["sm"]
        )
        layout.setSpacing(SPACING["md"])

        mark = QLabel("SS")
        mark.setObjectName("brandMark")
        mark.setAlignment(Qt.AlignCenter)
        mark.setFixedSize(40, 40)

        brand = QVBoxLayout()
        brand.setSpacing(SPACING["xs"])
        name = QLabel("STEEL SOLUTIONS")
        name.setObjectName("shellBrandTitle")
        descriptor = QLabel(f"{self.portal} PORTAL")
        descriptor.setObjectName("shellBrandTagline")
        brand.addWidget(name)
        brand.addWidget(descriptor)

        layout.addWidget(mark)
        layout.addLayout(brand)

        divider = QFrame()
        divider.setObjectName("headerDivider")
        divider.setFrameShape(QFrame.VLine)
        layout.addWidget(divider)

        self.context = QLabel()
        self.context.setObjectName("headerContext")
        layout.addWidget(self.context, 1)

        status = QHBoxLayout()
        status.setSpacing(SPACING["sm"])
        status_dot = QFrame()
        status_dot.setObjectName("statusDot")
        status_dot.setFixedSize(8, 8)
        status_label = QLabel("SESSION ACTIVE")
        status_label.setObjectName("statusText")
        status.addWidget(status_dot)
        status.addWidget(status_label)
        layout.addLayout(status)

        self.user_menu = QToolButton()
        self.user_menu.setObjectName("userMenuButton")
        self.user_menu.setPopupMode(QToolButton.InstantPopup)
        self.user_menu.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.user_menu.setIconSize(QSize(28, 28))
        self.user_menu.setToolTip("User options")
        menu = QMenu(self.user_menu)
        logout = QAction("Log out", menu)
        logout.triggered.connect(self.logout_requested.emit)
        menu.addAction(logout)
        self.user_menu.setMenu(menu)
        layout.addWidget(self.user_menu)

        self.set_user_name(user_name)
        self.set_context("Dashboard")

    def set_context(self, context):
        self.context.setText(f"{self.portal}  /  {context}")

    def set_user_name(self, user_name):
        name = (user_name or "").strip() or "Account"
        self.user_menu.setText(name)
        self.user_menu.setIcon(_avatar_icon(name))
