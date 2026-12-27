COLORS = {
    "background": "#0E141A",
    "surface": "#151E26",
    "elevated": "#1D2832",
    "border": "#2B3945",
    "text": "#EDF2F5",
    "secondary_text": "#98A7B3",
    "orange": "#F28C28",
    "orange_hover": "#FFA94F",
    "steel_blue": "#6E9FBF",
    "success": "#37B37E",
    "warning": "#E5B34C",
    "danger": "#DB6464",
}

SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 16,
    "lg": 24,
    "xl": 32,
}

SHELL_SIDEBAR_WIDTH = 240

RADIUS = {
    "small": 6,
    "medium": 10,
    "large": 14,
}

BUTTON_VARIANTS = frozenset({"primary", "secondary", "tertiary", "danger"})


def set_button_variant(button, variant):
    if variant not in BUTTON_VARIANTS:
        raise ValueError(f"Unknown button variant: {variant}")
    button.setProperty("buttonVariant", variant)
    button.style().unpolish(button)
    button.style().polish(button)
    button.update()
    return button


PORTAL_STYLESHEET = f"""
QMainWindow, QDialog {{
    background: {COLORS["background"]};
}}

QWidget {{
    color: {COLORS["text"]};
    font-family: "Segoe UI";
    font-size: 10pt;
}}

QWidget#LoginWindow {{
    background: {COLORS["background"]};
}}

QLabel {{
    color: {COLORS["text"]};
    background: transparent;
}}

QLabel#brandTitle {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 25pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#brandEyebrow {{
    color: {COLORS["steel_blue"]};
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#brandTagline {{
    color: {COLORS["orange_hover"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 17pt;
    font-weight: 600;
}}

QLabel#brandDescription {{
    color: {COLORS["secondary_text"]};
    font-size: 10pt;
}}

QWidget#loginFormPanel {{
    background: {COLORS["background"]};
}}

QLabel#loginHeading {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 23pt;
    font-weight: 700;
}}

QLabel#fieldLabel {{
    color: {COLORS["text"]};
    font-size: 9pt;
    font-weight: 600;
}}

QLabel#authDialogTitle {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 20pt;
    font-weight: 700;
}}

QLabel#authStep {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    padding: 7px 4px;
    font-size: 8pt;
    font-weight: 600;
}}

QLabel#authStep[active="true"] {{
    color: {COLORS["text"]};
    background: #253744;
    border-color: {COLORS["orange"]};
}}

QLabel#authStep[complete="true"] {{
    color: {COLORS["success"]};
    border-color: #315243;
}}

QLabel#authStatus {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["elevated"]};
    border-radius: {RADIUS["small"]}px;
    padding: 10px 12px;
}}

QLabel#authStatus[errorState="true"] {{
    color: {COLORS["danger"]};
    border: 1px solid #5C3638;
}}

QLabel#authStatus[successState="true"] {{
    color: {COLORS["success"]};
    border: 1px solid #315243;
}}

QLabel#authConfirmation {{
    color: {COLORS["success"]};
    background: {COLORS["elevated"]};
    border: 1px solid #315243;
    border-radius: {RADIUS["medium"]}px;
    padding: 18px;
    font-size: 11pt;
    font-weight: 600;
}}

QFrame#loginDivider, QFrame#welcomeDivider {{
    border: 0;
    border-top: 1px solid {COLORS["border"]};
    max-height: 1px;
}}

QFrame#welcomePanel {{
    background: rgba(14, 20, 26, 232);
    border: 1px solid #405260;
    border-radius: {RADIUS["large"]}px;
}}

QLabel#welcomeBrand {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 23pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#welcomeTagline {{
    color: {COLORS["orange"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 11pt;
    font-weight: 600;
}}

QLabel#welcomeHeading {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 19pt;
    font-weight: 700;
}}

QLabel#welcomeDescription {{
    color: {COLORS["secondary_text"]};
    font-size: 10pt;
}}

QLabel#welcomeRole {{
    color: {COLORS["steel_blue"]};
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QPushButton#loginSubmitButton {{
    font-size: 11pt;
    font-weight: 700;
}}

QPushButton#loginSignupButton {{
    padding-left: 14px;
    padding-right: 14px;
}}

QPushButton#welcomeContinueButton {{
    font-size: 10pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#sectionTitle {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 17pt;
    font-weight: 700;
}}

QLabel#mutedText, QLabel#helperText {{
    color: {COLORS["secondary_text"]};
}}

QLabel#helperText {{
    font-size: 9pt;
}}

QLabel#statusText {{
    color: {COLORS["steel_blue"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#loginError, QLabel#dangerText {{
    color: {COLORS["danger"]};
}}

QLabel#moneyText {{
    color: {COLORS["orange"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-weight: 700;
}}

QLabel#navigationHeading {{
    color: {COLORS["steel_blue"]};
    padding: 8px;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#dashboardCardLabel, QLabel#dashboardCardAction {{
    color: {COLORS["secondary_text"]};
}}

QLabel#dashboardCardLabel {{
    font-size: 9pt;
    font-weight: 600;
}}

QLabel#dashboardCardUnit {{
    color: {COLORS["steel_blue"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#dashboardCardAction {{
    color: {COLORS["steel_blue"]};
    font-size: 8pt;
    font-weight: 600;
}}

QLabel#dashboardWelcome {{
    color: {COLORS["steel_blue"]};
    font-size: 11pt;
    font-weight: 600;
}}

QLabel#customerDashboardWelcome {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 21pt;
    font-weight: 700;
}}

QLabel#dashboardPanelTitle {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 13pt;
    font-weight: 700;
}}

QLabel#dashboardPanelSubtitle, QLabel#dashboardStatus {{
    color: {COLORS["secondary_text"]};
    font-size: 9pt;
}}

QLabel#dashboardCardValue {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 17pt;
    font-weight: 700;
}}

QLabel#dashboardTotalValue {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 12pt;
    font-weight: 700;
}}

QLabel#dashboardSummary {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border-left: 3px solid {COLORS["orange"]};
    border-radius: {RADIUS["small"]}px;
    padding: 12px;
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 13pt;
    font-weight: 700;
}}

QLabel#dashboardStatus {{
    color: {COLORS["secondary_text"]};
    font-size: 9pt;
}}

QLabel#dashboardStatus[errorState="true"] {{
    color: {COLORS["danger"]};
}}

QFrame#customerPanel, QFrame#customerMetricCard,
QFrame#customerStatusTile, QFrame#cartSummaryPanel {{
    background: {COLORS["surface"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["medium"]}px;
}}

QFrame#customerMetricCard {{
    border-left: 3px solid {COLORS["steel_blue"]};
}}

QFrame#customerMetricCard[metricTone="warning"] {{
    border-left-color: {COLORS["warning"]};
}}

QFrame#customerMetricCard[metricTone="orange"] {{
    border-left-color: {COLORS["orange"]};
}}

QFrame#customerMetricCard[metricTone="steel"] {{
    border-left-color: {COLORS["steel_blue"]};
}}

QFrame#customerMetricCard:hover {{
    background: {COLORS["elevated"]};
    border-color: #405260;
}}

QLabel#customerMetricLabel, QLabel#customerStatusLabel {{
    color: {COLORS["secondary_text"]};
    font-size: 9pt;
    font-weight: 600;
}}

QLabel#customerMetricValue {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 17pt;
    font-weight: 700;
}}

QLabel#customerMetricValue[metricTone="warning"] {{
    color: {COLORS["warning"]};
}}

QLabel#customerMetricValue[metricTone="orange"] {{
    color: {COLORS["orange"]};
}}

QLabel#customerMetricValue[metricTone="steel"] {{
    color: {COLORS["steel_blue"]};
}}

QFrame#customerStatusTile {{
    border-left: 3px solid {COLORS["steel_blue"]};
}}

QFrame#customerStatusTile[statusTone="warning"] {{
    border-left-color: {COLORS["warning"]};
}}

QFrame#customerStatusTile[statusTone="success"] {{
    border-left-color: {COLORS["success"]};
}}

QFrame#customerStatusTile[statusTone="steel"] {{
    border-left-color: {COLORS["steel_blue"]};
}}

QFrame#customerStatusTile[statusTone="danger"] {{
    border-left-color: {COLORS["danger"]};
}}

QLabel#customerStatusCount {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 15pt;
    font-weight: 700;
}}

QLabel#customerStatusEmpty {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["elevated"]};
    border: 1px dashed {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    padding: 14px;
}}

QLabel#tableEmptyState {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["elevated"]};
    border: 1px dashed {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    padding: 10px 12px;
}}

QLabel#interactionStatus {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    padding: 8px 10px;
}}

QLabel#interactionStatus[errorState="true"] {{
    color: {COLORS["danger"]};
    border-color: #5C3638;
}}

QLabel#interactionStatus[successState="true"] {{
    color: {COLORS["success"]};
    border-color: #315243;
}}

QWidget#orderProgress {{
    background: transparent;
}}

QLabel#cartTotal {{
    color: {COLORS["orange"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 15pt;
    font-weight: 700;
    padding: 8px 0;
}}

QTableWidget#cartItemsTable {{
    border-radius: {RADIUS["small"]}px;
}}

QLabel#chartEmptyState {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["medium"]}px;
    padding: 16px;
}}

QLabel#calculatorResult {{
    color: {COLORS["steel_blue"]};
    background: {COLORS["elevated"]};
    border-radius: {RADIUS["medium"]}px;
    padding: 16px;
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 15pt;
    font-weight: 700;
}}

QLabel#calculatorResult[errorState="true"] {{
    color: {COLORS["danger"]};
}}

QFrame#topBar, QFrame#loginCard, QWidget#sidebar,
QFrame#dashboardChartPanel {{
    background: {COLORS["surface"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["large"]}px;
}}

QLabel#brandMark {{
    color: {COLORS["orange"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 15pt;
    font-weight: 700;
}}

QLabel#shellBrandTitle {{
    color: {COLORS["text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 12pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#shellBrandTagline {{
    color: {COLORS["steel_blue"]};
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QLabel#headerContext {{
    color: {COLORS["secondary_text"]};
    font-family: "Bahnschrift", "Segoe UI";
    font-size: 10pt;
    font-weight: 700;
    letter-spacing: 1px;
}}

QFrame#headerDivider {{
    border-left: 1px solid {COLORS["border"]};
}}

QFrame#statusDot {{
    background: {COLORS["success"]};
    border: 0;
    border-radius: 4px;
}}

QToolButton#userMenuButton {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    padding: 4px 12px 4px 6px;
    font-weight: 600;
}}

QToolButton#userMenuButton:hover, QToolButton#userMenuButton::menu-button:hover {{
    background: #263541;
    border-color: {COLORS["steel_blue"]};
}}

QToolButton#userMenuButton:pressed {{
    background: {COLORS["surface"]};
}}

QToolButton#userMenuButton:focus {{
    border-color: {COLORS["orange"]};
}}

QFrame#dashboardCard, QFrame#dashboardMetric {{
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    border-left: 3px solid {COLORS["steel_blue"]};
    border-radius: {RADIUS["medium"]}px;
}}

QFrame#dashboardCard:hover {{
    background: #202E38;
    border-color: #405664;
    border-left-color: {COLORS["orange"]};
}}

QFrame#dashboardCard[pressed="true"] {{
    background: {COLORS["surface"]};
    border-color: {COLORS["orange"]};
}}

QFrame#dashboardCard[metricType="sales"] {{
    border-left-color: {COLORS["orange"]};
}}

QFrame#dashboardMetric[metricType="received"] {{
    border-left-color: {COLORS["success"]};
}}

QFrame#dashboardMetric[metricType="difference"] {{
    border-left-color: {COLORS["warning"]};
}}

QFrame#sidebarDivider {{
    border-left: 1px solid {COLORS["border"]};
}}

QFrame#sidebar {{
    border-radius: {RADIUS["medium"]}px;
}}

QFrame#accentLine {{
    background: {COLORS["orange"]};
    border: 0;
    max-height: 2px;
}}

QPushButton {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    padding: 8px 16px;
    min-height: 24px;
    font-family: "Segoe UI";
    font-weight: 600;
}}

QPushButton:hover {{
    background: #263541;
    border-color: {COLORS["steel_blue"]};
}}

QPushButton:pressed {{
    background: {COLORS["surface"]};
}}

QPushButton:focus {{
    border-color: {COLORS["steel_blue"]};
}}

QPushButton:checked {{
    color: {COLORS["text"]};
    background: #253744;
    border-color: {COLORS["steel_blue"]};
}}

QPushButton:disabled {{
    color: #788793;
    background: {COLORS["surface"]};
    border-color: #26343E;
}}

QPushButton[buttonVariant="primary"] {{
    color: {COLORS["background"]};
    background: {COLORS["orange"]};
    border-color: {COLORS["orange"]};
}}

QPushButton[buttonVariant="primary"]:hover {{
    background: {COLORS["orange_hover"]};
    border-color: {COLORS["orange_hover"]};
}}

QPushButton[buttonVariant="primary"]:pressed {{
    background: #D97617;
}}

QPushButton[buttonVariant="secondary"] {{
    background: {COLORS["elevated"]};
    border-color: {COLORS["border"]};
}}

QPushButton[buttonVariant="secondary"]:pressed {{
    background: {COLORS["surface"]};
    border-color: {COLORS["steel_blue"]};
}}

QPushButton[buttonVariant="tertiary"] {{
    background: transparent;
    border-color: transparent;
}}

QPushButton[buttonVariant="tertiary"]:hover {{
    background: {COLORS["elevated"]};
    border-color: {COLORS["border"]};
}}

QPushButton[buttonVariant="danger"] {{
    color: #1B1111;
    background: {COLORS["danger"]};
    border-color: {COLORS["danger"]};
}}

QPushButton[buttonVariant="danger"]:hover {{
    background: #E77D7D;
    border-color: #E77D7D;
}}

QPushButton[buttonVariant="danger"]:pressed {{
    background: #B94F50;
    border-color: #B94F50;
}}

QPushButton[buttonVariant]:focus {{
    border-color: {COLORS["steel_blue"]};
}}

QPushButton[buttonVariant="danger"]:disabled,
QPushButton[buttonVariant="primary"]:disabled {{
    color: #788793;
    background: {COLORS["surface"]};
    border-color: #26343E;
}}

QPushButton#navigationButton {{
    color: {COLORS["secondary_text"]};
    text-align: left;
    padding: 8px 12px;
    background: transparent;
    border: 1px solid transparent;
    border-radius: {RADIUS["small"]}px;
    font-weight: 500;
    icon-size: 18px;
}}

QPushButton#navigationButton:hover {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border-color: {COLORS["border"]};
}}

QPushButton#navigationButton:checked {{
    color: {COLORS["text"]};
    background: #253744;
    border-color: {COLORS["steel_blue"]};
    border-left: 3px solid {COLORS["orange"]};
    font-weight: 700;
}}

QPushButton#dashboardPeriodButton {{
    color: {COLORS["secondary_text"]};
    background: transparent;
    border: 1px solid transparent;
    padding: 6px 12px;
    font-size: 9pt;
    font-weight: 600;
}}

QPushButton#dashboardPeriodButton:hover {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border-color: {COLORS["border"]};
}}

QPushButton#dashboardPeriodButton:checked {{
    color: {COLORS["text"]};
    background: #25333D;
    border-color: {COLORS["steel_blue"]};
    border-bottom: 2px solid {COLORS["orange"]};
}}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox,
QDateEdit, QPlainTextEdit, QTextEdit {{
    color: {COLORS["text"]};
    background: {COLORS["background"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
    padding: 8px;
    selection-color: {COLORS["text"]};
    selection-background-color: #365268;
}}

QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover,
QDateEdit:hover, QPlainTextEdit:hover, QTextEdit:hover {{
    border-color: #465A69;
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus,
QPlainTextEdit:focus, QTextEdit:focus {{
    border: 2px solid {COLORS["steel_blue"]};
    padding: 7px;
}}

QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled,
QDoubleSpinBox:disabled, QDateEdit:disabled,
QPlainTextEdit:disabled, QTextEdit:disabled {{
    color: #84929C;
    background: {COLORS["surface"]};
    border-color: #26343E;
}}

QComboBox::drop-down, QDateEdit::drop-down {{
    width: 24px;
    border: 0;
}}

QComboBox QAbstractItemView {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    selection-color: {COLORS["text"]};
    selection-background-color: #365268;
    border: 1px solid {COLORS["border"]};
    outline: 0;
}}

QTableWidget, QTableView {{
    color: {COLORS["text"]};
    background: {COLORS["background"]};
    alternate-background-color: {COLORS["surface"]};
    gridline-color: #26343E;
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["medium"]}px;
    selection-color: {COLORS["text"]};
    selection-background-color: #2B4659;
    outline: 0;
}}

QTableWidget::item, QTableView::item {{
    padding: 7px 10px;
}}

QTableWidget::item:hover, QTableView::item:hover {{
    background: #22313C;
}}

QTableWidget::item:selected, QTableView::item:selected {{
    color: {COLORS["text"]};
    background: #345064;
}}

QTableWidget::item:selected:hover, QTableView::item:selected:hover {{
    background: #3A586D;
}}

QTableWidget:focus, QTableView:focus {{
    border-color: {COLORS["steel_blue"]};
}}

QHeaderView::section {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["elevated"]};
    border: 0;
    border-bottom: 2px solid {COLORS["steel_blue"]};
    padding: 8px;
    font-family: "Segoe UI";
    font-weight: 700;
}}

QHeaderView::section:hover {{
    color: {COLORS["text"]};
    background: #25333D;
}}

QHeaderView::section:checked {{
    color: {COLORS["text"]};
    background: #25333D;
    border-bottom-color: {COLORS["orange"]};
}}

QHeaderView::up-arrow, QHeaderView::down-arrow {{
    width: 10px;
    height: 10px;
}}

QTabBar#orderFilterBar::tab {{
    padding: 8px 12px;
    font-size: 9pt;
    font-weight: 600;
}}

QTableCornerButton::section {{
    background: {COLORS["elevated"]};
    border: 0;
}}

QListWidget#truckItemList {{
    color: {COLORS["text"]};
    background: {COLORS["background"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["small"]}px;
}}

QGroupBox {{
    color: {COLORS["steel_blue"]};
    background: {COLORS["surface"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["medium"]}px;
    margin-top: 16px;
    padding: 16px 8px 8px;
    font-weight: 600;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background: {COLORS["surface"]};
}}

QTabWidget::pane {{
    background: {COLORS["background"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["medium"]}px;
    top: -1px;
}}

QTabBar::tab {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["surface"]};
    border: 1px solid transparent;
    border-bottom: 2px solid transparent;
    padding: 8px 16px;
    margin-right: 4px;
}}

QTabBar::tab:selected {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border-bottom-color: {COLORS["orange"]};
}}

QTabBar::tab:hover:!selected {{
    color: {COLORS["text"]};
    background: #1A2630;
}}

QTreeWidget#adminNavigation {{
    color: {COLORS["secondary_text"]};
    background: {COLORS["surface"]};
    border: 1px solid {COLORS["border"]};
    border-radius: {RADIUS["medium"]}px;
    outline: 0;
}}

QTreeWidget#adminNavigation::item {{
    padding: 8px;
    border-radius: {RADIUS["small"]}px;
}}

QTreeWidget#adminNavigation::item:hover {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
}}

QTreeWidget#adminNavigation::item:selected {{
    color: {COLORS["text"]};
    background: #253744;
    border-left: 3px solid {COLORS["orange"]};
}}

QScrollBar:vertical {{
    background: {COLORS["surface"]};
    width: 10px;
    margin: 2px;
    border: 0;
}}

QScrollBar::handle:vertical {{
    background: #405260;
    border-radius: 4px;
    min-height: 32px;
}}

QScrollBar::handle:vertical:hover {{
    background: {COLORS["steel_blue"]};
}}

QScrollBar:horizontal {{
    background: {COLORS["surface"]};
    height: 10px;
    margin: 2px;
    border: 0;
}}

QScrollBar::handle:horizontal {{
    background: #405260;
    border-radius: 4px;
    min-width: 32px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {COLORS["steel_blue"]};
}}

QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
    border: 0;
}}

QCheckBox {{
    color: {COLORS["text"]};
    spacing: 8px;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid #526573;
    border-radius: 3px;
    background: {COLORS["background"]};
}}

QCheckBox::indicator:hover {{
    border-color: {COLORS["steel_blue"]};
}}

QCheckBox::indicator:checked {{
    background: {COLORS["orange"]};
    border-color: {COLORS["orange"]};
}}

QCheckBox::indicator:disabled {{
    background: {COLORS["surface"]};
    border-color: #34434E;
}}

QRadioButton {{
    color: {COLORS["text"]};
    spacing: 8px;
}}

QRadioButton::indicator {{
    width: 16px;
    height: 16px;
}}

QMenu {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["border"]};
    padding: 4px;
}}

QMenu::item {{
    padding: 8px 24px 8px 8px;
    border-radius: 4px;
}}

QMenu::item:selected {{
    color: {COLORS["text"]};
    background: #2B4659;
}}

QToolTip {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border: 1px solid {COLORS["steel_blue"]};
    padding: 8px;
}}

QCalendarWidget QWidget {{
    color: {COLORS["text"]};
    background: {COLORS["surface"]};
}}

QCalendarWidget QToolButton {{
    color: {COLORS["text"]};
    background: {COLORS["elevated"]};
    border: 0;
}}

QCalendarWidget QAbstractItemView:enabled {{
    color: {COLORS["text"]};
    background: {COLORS["background"]};
    selection-color: {COLORS["text"]};
    selection-background-color: #365268;
}}
"""

# Colour and hover overrides (later rules win)
PORTAL_STYLESHEET += """
QFrame#dashboardCard[metricType="sales"] { background: #2E2620; border: 1px solid #F28C28; border-left: 5px solid #F28C28; }
QFrame#dashboardCard[metricType="sales"] QLabel#dashboardCardValue,
QFrame#dashboardCard[metricType="sales"] QLabel#dashboardCardUnit,
QFrame#dashboardCard[metricType="sales"] QLabel#dashboardCardAction { color: #F28C28; }
QFrame#dashboardCard[metricType="sales"]:hover { border: 2px solid #F28C28; border-left: 5px solid #F28C28; }
QFrame#dashboardCard[metricType="orders"] { background: #1C2940; border: 1px solid #3B82F6; border-left: 5px solid #3B82F6; }
QFrame#dashboardCard[metricType="orders"] QLabel#dashboardCardValue,
QFrame#dashboardCard[metricType="orders"] QLabel#dashboardCardUnit,
QFrame#dashboardCard[metricType="orders"] QLabel#dashboardCardAction { color: #3B82F6; }
QFrame#dashboardCard[metricType="orders"]:hover { border: 2px solid #3B82F6; border-left: 5px solid #3B82F6; }
QFrame#dashboardCard[metricType="payments"] { background: #1B2F28; border: 1px solid #22C55E; border-left: 5px solid #22C55E; }
QFrame#dashboardCard[metricType="payments"] QLabel#dashboardCardValue,
QFrame#dashboardCard[metricType="payments"] QLabel#dashboardCardUnit,
QFrame#dashboardCard[metricType="payments"] QLabel#dashboardCardAction { color: #22C55E; }
QFrame#dashboardCard[metricType="payments"]:hover { border: 2px solid #22C55E; border-left: 5px solid #22C55E; }
QFrame#dashboardCard[metricType="stock"] { background: #2F2030; border: 1px solid #EC4899; border-left: 5px solid #EC4899; }
QFrame#dashboardCard[metricType="stock"] QLabel#dashboardCardValue,
QFrame#dashboardCard[metricType="stock"] QLabel#dashboardCardUnit,
QFrame#dashboardCard[metricType="stock"] QLabel#dashboardCardAction { color: #EC4899; }
QFrame#dashboardCard[metricType="stock"]:hover { border: 2px solid #EC4899; border-left: 5px solid #EC4899; }
QFrame#dashboardMetric[metricType="billed"] { border: 1px solid #F28C28; border-left: 5px solid #F28C28; }
QFrame#dashboardMetric[metricType="received"] { border: 1px solid #22C55E; border-left: 5px solid #22C55E; }
QFrame#dashboardMetric[metricType="difference"] { border: 1px solid #A855F7; border-left: 5px solid #A855F7; }
QTableWidget, QTableView { background: #121B23; alternate-background-color: #1A2631; border: 1px solid #3A5266; }
QTableWidget::item, QTableView::item { padding: 8px 12px; border-bottom: 1px solid #263846; }
QTableWidget::item:hover, QTableView::item:hover { background: #3A2D1F; }
QTableWidget::item:selected, QTableView::item:selected { background: #7A4A1C; color: #FFFFFF; }
QHeaderView::section { background: #24445C; color: #FFFFFF; border: 0; border-right: 1px solid #35586F; border-bottom: 3px solid #F28C28; padding: 11px 12px; font-weight: 700; }
QHeaderView::section:hover, QHeaderView::section:checked { background: #2E5571; color: #FFFFFF; }
QPushButton#navigationButton:hover, QPushButton#navigationButton:checked:hover,
QTreeWidget#adminNavigation::item:hover, QTreeWidget#adminNavigation::item:selected:hover {
    background: #F28C28; color: #0E141A; border-color: #F28C28; }
"""

# Customer dashboard colours, matching the admin dashboard
PORTAL_STYLESHEET += """
QFrame#customerMetricCard[metricTone="steel"] { background: #1C2940; border: 1px solid #3B82F6; border-left: 5px solid #3B82F6; }
QFrame#customerMetricCard[metricTone="steel"]:hover { background: #1C2940; border: 2px solid #3B82F6; border-left: 5px solid #3B82F6; }
QLabel#customerMetricValue[metricTone="steel"] { color: #3B82F6; }
QFrame#customerMetricCard[metricTone="warning"] { background: #1B2F28; border: 1px solid #22C55E; border-left: 5px solid #22C55E; }
QFrame#customerMetricCard[metricTone="warning"]:hover { background: #1B2F28; border: 2px solid #22C55E; border-left: 5px solid #22C55E; }
QLabel#customerMetricValue[metricTone="warning"] { color: #22C55E; }
QFrame#customerMetricCard[metricTone="orange"] { background: #2E2620; border: 1px solid #F28C28; border-left: 5px solid #F28C28; }
QFrame#customerMetricCard[metricTone="orange"]:hover { background: #2E2620; border: 2px solid #F28C28; border-left: 5px solid #F28C28; }
QLabel#customerMetricValue[metricTone="orange"] { color: #F28C28; }
QFrame#customerStatusTile[statusTone="warning"] { background: #2F2A1C; border: 1px solid #E5B34C; border-left: 5px solid #E5B34C; }
QFrame#customerStatusTile[statusTone="success"] { background: #1B2F28; border: 1px solid #22C55E; border-left: 5px solid #22C55E; }
QFrame#customerStatusTile[statusTone="steel"] { background: #1C2940; border: 1px solid #3B82F6; border-left: 5px solid #3B82F6; }
QFrame#customerStatusTile[statusTone="danger"] { background: #2F2030; border: 1px solid #EC4899; border-left: 5px solid #EC4899; }
"""
