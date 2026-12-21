PORTAL_STYLESHEET = """
QMainWindow, QDialog {
    background: #080f1c;
}
QWidget {
    color: #e4edf7;
    font-size: 10pt;
}
QWidget#LoginWindow {
    background: #080f1c;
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
    color: #31d5f3;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}
QFrame#topBar, QFrame#loginCard {
    background: #101c2d;
    border: 1px solid #253750;
    border-radius: 12px;
}
QFrame#accentLine {
    background: #31d5f3;
    border: 0;
    max-height: 2px;
}
QPushButton {
    color: #d8f8ff;
    background: #123044;
    border: 1px solid #21617a;
    border-radius: 7px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    color: #ffffff;
    background: #17445c;
    border-color: #31d5f3;
}
QPushButton:pressed {
    background: #0c2637;
}
QPushButton:checked {
    color: #06121c;
    background: #31d5f3;
    border-color: #31d5f3;
}
QPushButton:disabled {
    color: #687d93;
    background: #142033;
    border-color: #253750;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    color: #e4edf7;
    background: #0b1524;
    border: 1px solid #2a3d56;
    border-radius: 6px;
    padding: 7px 9px;
    selection-color: #07121e;
    selection-background-color: #31d5f3;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus {
    border: 1px solid #31d5f3;
}
QComboBox QAbstractItemView {
    color: #e4edf7;
    background: #101c2d;
    selection-color: #07121e;
    selection-background-color: #31d5f3;
    border: 1px solid #2a3d56;
}
QTableWidget, QTableView {
    color: #dce8f5;
    background: #0b1524;
    alternate-background-color: #101c2d;
    gridline-color: #1d2c40;
    border: 1px solid #253750;
    border-radius: 8px;
    selection-color: #f3f8ff;
    selection-background-color: #17445c;
}
QTableWidget::item, QTableView::item {
    padding: 5px;
}
QHeaderView::section {
    color: #91eaff;
    background: #132239;
    border: 0;
    border-bottom: 1px solid #2a3d56;
    padding: 9px 7px;
    font-weight: 700;
}
QGroupBox {
    color: #91eaff;
    background: #101c2d;
    border: 1px solid #253750;
    border-radius: 9px;
    margin-top: 14px;
    padding: 15px 10px 10px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background: #101c2d;
}
QTabWidget::pane {
    background: #080f1c;
    border: 1px solid #253750;
    border-radius: 8px;
    top: -1px;
}
QTabBar::tab {
    color: #91a7be;
    background: #101c2d;
    border: 1px solid #253750;
    border-bottom: 0;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 10px 16px;
    margin-right: 4px;
}
QTabBar::tab:selected {
    color: #91eaff;
    background: #132239;
    border-color: #31d5f3;
}
QTabBar::tab:hover:!selected {
    color: #e4edf7;
    background: #15243a;
}
QScrollBar:vertical {
    background: #101c2d;
    width: 14px;
    margin: 0;
    border-left: 1px solid #253750;
}
QScrollBar::handle:vertical {
    background: #21617a;
    border-radius: 4px;
    min-height: 32px;
}
QScrollBar::handle:vertical:hover {
    background: #31d5f3;
}
QScrollBar:horizontal {
    background: #101c2d;
    height: 14px;
    margin: 0;
    border-top: 1px solid #253750;
}
QScrollBar::handle:horizontal {
    background: #21617a;
    border-radius: 4px;
    min-width: 32px;
}
QScrollBar::handle:horizontal:hover {
    background: #31d5f3;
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
    background: #132239;
    border: 1px solid #31d5f3;
    padding: 5px;
}
"""
