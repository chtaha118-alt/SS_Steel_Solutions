PORTAL_STYLESHEET = """
QMainWindow, QDialog {
    background: #14171b;
}
QWidget {
    color: #e4edf7;
    font-size: 10pt;
}
QWidget#LoginWindow {
    background: #14171b;
}
QLabel {
    color: #e4edf7;
    background: transparent;
}
QLabel#brandTitle {
    color: #f3f8ff;
    font-size: 23px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#sectionTitle {
    color: #f3f8ff;
    font-size: 20px;
    font-weight: 700;
}
QLabel#mutedText {
    color: #91a7be;
}
QLabel#statusText {
    color: #ff7a1a;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}
QFrame#topBar, QFrame#loginCard {
    background: #1c2025;
    border: 1px solid #2c323a;
    border-radius: 12px;
}
QFrame#accentLine {
    background: #ff7a1a;
    border: 0;
    max-height: 2px;
}
QPushButton {
    color: #e8eaed;
    background: #262b32;
    border: 1px solid #3a414b;
    border-radius: 7px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    color: #ffffff;
    background: #343b45;
    border-color: #ff7a1a;
}
QPushButton:pressed {
    background: #1c2025;
}
QPushButton:checked {
    color: #14171b;
    background: #ff7a1a;
    border-color: #ff7a1a;
}
QPushButton:disabled {
    color: #687d93;
    background: #1c2025;
    border-color: #2c323a;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QPlainTextEdit {
    color: #e4edf7;
    background: #0f1114;
    border: 1px solid #353c45;
    border-radius: 6px;
    padding: 7px 9px;
    selection-color: #14171b;
    selection-background-color: #ff7a1a;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #ff7a1a;
}
QComboBox QAbstractItemView {
    color: #e4edf7;
    background: #1c2025;
    selection-color: #14171b;
    selection-background-color: #ff7a1a;
    border: 1px solid #353c45;
}
QTableWidget, QTableView {
    color: #dce8f5;
    background: #0f1114;
    alternate-background-color: #1c2025;
    gridline-color: #262b32;
    border: 1px solid #2c323a;
    border-radius: 8px;
    selection-color: #f3f8ff;
    selection-background-color: #343b45;
}
QTableWidget::item, QTableView::item {
    padding: 5px;
}
QHeaderView::section {
    color: #ff9a4d;
    background: #22272e;
    border: 0;
    border-bottom: 1px solid #353c45;
    padding: 9px 7px;
    font-weight: 700;
}
QGroupBox {
    color: #ff9a4d;
    background: #1c2025;
    border: 1px solid #2c323a;
    border-radius: 9px;
    margin-top: 14px;
    padding: 15px 10px 10px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background: #1c2025;
}
QTabWidget::pane {
    background: #14171b;
    border: 1px solid #2c323a;
    border-radius: 8px;
    top: -1px;
}
QTabBar::tab {
    color: #91a7be;
    background: #1c2025;
    border: 1px solid #2c323a;
    border-bottom: 0;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 10px 16px;
    margin-right: 4px;
}
QTabBar::tab:selected {
    color: #ff9a4d;
    background: #22272e;
    border-color: #ff7a1a;
}
QTabBar::tab:hover:!selected {
    color: #e4edf7;
    background: #22272e;
}
QScrollBar:vertical {
    background: #1c2025;
    width: 14px;
    margin: 0;
    border-left: 1px solid #2c323a;
}
QScrollBar::handle:vertical {
    background: #3a414b;
    border-radius: 4px;
    min-height: 32px;
}
QScrollBar::handle:vertical:hover {
    background: #ff7a1a;
}
QScrollBar:horizontal {
    background: #1c2025;
    height: 14px;
    margin: 0;
    border-top: 1px solid #2c323a;
}
QScrollBar::handle:horizontal {
    background: #3a414b;
    border-radius: 4px;
    min-width: 32px;
}
QScrollBar::handle:horizontal:hover {
    background: #ff7a1a;
}
QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
    border: 0;
}
QCheckBox {
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
}
QToolTip {
    color: #e4edf7;
    background: #22272e;
    border: 1px solid #ff7a1a;
    padding: 5px;
}
"""
