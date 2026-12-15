PORTAL_STYLESHEET = """
QMainWindow {
    background: #f4f7fb;
}
QWidget {
    color: #23364a;
    background-color: #f4f7fb;
}
QLabel {
    color: #23364a;
}
QPushButton {
    background: #24577a;
    color: #ffffff;
    border: 1px solid #24577a;
    border-radius: 5px;
    padding: 7px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background: #1d4867;
    border-color: #1d4867;
}
QPushButton:pressed {
    background: #173a54;
}
QPushButton:disabled {
    color: #8b98a6;
    background: #e2e8ef;
    border-color: #d3dbe4;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    color: #23364a;
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 5px;
    padding: 6px;
    selection-background-color: #24577a;
}
QTableWidget {
    color: #23364a;
    background: #ffffff;
    alternate-background-color: #f3f7fa;
    gridline-color: #e1e7ed;
    border: 1px solid #dbe3eb;
    border-radius: 5px;
}
QTableWidget::item:selected {
    color: #17324d;
    background: #b9daf2;
    font-weight: 600;
    border: 1px solid #8bb9d8;
}
QHeaderView::section {
    color: #ffffff;
    background: #24577a;
    border: 0;
    padding: 8px;
    font-weight: 600;
}
QGroupBox {
    color: #17324d;
    background: #ffffff;
    border: 1px solid #dbe3eb;
    border-radius: 7px;
    margin-top: 12px;
    padding: 12px 8px 8px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
}
QTabWidget::pane {
    background: #f4f7fb;
    border: 0;
}
QTabBar::tab {
    color: #42566b;
    background: #e8eef4;
    border: 0;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    padding: 9px 16px;
    margin-right: 3px;
}
QTabBar::tab:selected {
    color: #ffffff;
    background: #24577a;
}
"""
