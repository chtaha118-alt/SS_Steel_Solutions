
PORTAL_STYLESHEET = """
/* MAIN WINDOW */
QMainWindow, QDialog {
    background: #101214;
}

QWidget {
    color: #E8EDF2;
    font-size: 10pt;
}

QWidget#LoginWindow {
    background: #101214;
}

/* LABELS */
QLabel {
    color: #E8EDF2;
    background: transparent;
}

QLabel#brandTitle {
    color: #F3F5F7;
    font-size: 23px;
    font-weight: 700;
    letter-spacing: 1px;
}

QLabel#sectionTitle {
    color: #F3F5F7;
    font-size: 20px;
    font-weight: 700;
}

QLabel#mutedText {
    color: #AEB8C2;
}

QLabel#statusText {
    color: #FF7A1A;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}

/* HEADER AND CARDS */
QFrame#topBar, QFrame#loginCard {
    background: #1C2023;
    border: 1px solid #454B50;
    border-radius: 12px;
}

QFrame#accentLine {
    background: #FF7A1A;
    border: 0;
    max-height: 2px;
}

/* BUTTONS */
QPushButton {
    color: #E8EDF2;
    background: #25292D;
    border: 1px solid #454B50;
    border-radius: 7px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    color: #FFFFFF;
    background: #34393E;
    border-color: #FF7A1A;
}

QPushButton:pressed {
    background: #191C1F;
}

QPushButton:checked {
    color: #101214;
    background: #FF7A1A;
    border-color: #FF9A4D;
}

QPushButton:disabled {
    color: #707A83;
    background: #1C2023;
    border-color: #343A3F;
}

/* INPUT FIELDS */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox,
QDateEdit, QPlainTextEdit, QTextEdit {
    color: #E8EDF2;
    background: #111416;
    border: 1px solid #41484E;
    border-radius: 6px;
    padding: 7px 9px;
    selection-color: #101214;
    selection-background-color: #FF7A1A;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus,
QPlainTextEdit:focus, QTextEdit:focus {
    border: 1px solid #FF7A1A;
}

/* DROPDOWN */
QComboBox QAbstractItemView {
    color: #E8EDF2;
    background: #202428;
    selection-color: #101214;
    selection-background-color: #FF7A1A;
    border: 1px solid #454B50;
}

/* TABLES */
QTableWidget, QTableView {
    color: #E0E5EA;
    background: #111416;
    alternate-background-color: #1C2023;
    gridline-color: #353B40;
    border: 1px solid #454B50;
    border-radius: 8px;
    selection-color: #FFFFFF;
    selection-background-color: #444B51;
}

QTableWidget::item, QTableView::item {
    padding: 6px;
}

QHeaderView::section {
    color: #FF9A4D;
    background: #252A2E;
    border: 0;
    border-bottom: 2px solid #FF7A1A;
    padding: 9px 7px;
    font-weight: 700;
}

/* GROUP BOX */
QGroupBox {
    color: #FF9A4D;
    background: #1C2023;
    border: 1px solid #41484E;
    border-radius: 9px;
    margin-top: 14px;
    padding: 15px 10px 10px;
    font-weight: 600;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background: #1C2023;
}

/* TABS */
QTabWidget::pane {
    background: #101214;
    border: 1px solid #41484E;
    border-radius: 8px;
    top: -1px;
}

QTabBar::tab {
    color: #AEB8C2;
    background: #1C2023;
    border: 1px solid #41484E;
    border-bottom: 0;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 10px 16px;
    margin-right: 4px;
}

QTabBar::tab:selected {
    color: #FF9A4D;
    background: #252A2E;
    border-color: #FF7A1A;
}

QTabBar::tab:hover:!selected {
    color: #FFFFFF;
    background: #30363A;
}

/* SCROLLBARS */
QScrollBar:vertical {
    background: #1C2023;
    width: 12px;
    margin: 0;
    border: none;
}

QScrollBar::handle:vertical {
    background: #596168;
    border-radius: 5px;
    min-height: 32px;
}

QScrollBar::handle:vertical:hover {
    background: #FF7A1A;
}

QScrollBar:horizontal {
    background: #1C2023;
    height: 12px;
    margin: 0;
    border: none;
}

QScrollBar::handle:horizontal {
    background: #596168;
    border-radius: 5px;
    min-width: 32px;
}

QScrollBar::handle:horizontal:hover {
    background: #FF7A1A;
}

QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
    border: 0;
}

/* CHECKBOX */
QCheckBox {
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
}

/* TOOLTIPS */
QToolTip {
    color: #F3F5F7;
    background: #252A2E;
    border: 1px solid #FF7A1A;
    padding: 5px;
}
"""
