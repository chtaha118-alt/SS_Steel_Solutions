from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QMenu, QTableWidget


class ResizableTableWidget(QTableWidget):
    def __init__(self, rows=0, columns=0, parent=None):
        super().__init__(rows, columns, parent)
        horizontal = self.horizontalHeader()
        horizontal.setSectionResizeMode(QHeaderView.Interactive)
        horizontal.setDefaultSectionSize(140)
        horizontal.setMinimumSectionSize(52)

        vertical = self.verticalHeader()
        vertical.setSectionResizeMode(QHeaderView.Interactive)
        vertical.setDefaultSectionSize(34)
        vertical.setMinimumSectionSize(24)

        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_resize_menu)

    def show_resize_menu(self, position):
        index = self.indexAt(position)
        if not index.isValid():
            return
        row, column = index.row(), index.column()
        self.setCurrentCell(row, column)

        menu = QMenu(self)
        menu.addAction(
            "Increase column width",
            lambda: self.setColumnWidth(column, self.columnWidth(column) + 24),
        )
        menu.addAction(
            "Decrease column width",
            lambda: self.setColumnWidth(column, max(52, self.columnWidth(column) - 24)),
        )
        menu.addAction(
            "Increase row height",
            lambda: self.setRowHeight(row, self.rowHeight(row) + 8),
        )
        menu.addAction(
            "Decrease row height",
            lambda: self.setRowHeight(row, max(24, self.rowHeight(row) - 8)),
        )
        menu.addSeparator()
        menu.addAction(
            "Fit column to contents",
            lambda: self.resizeColumnToContents(column),
        )
        menu.addAction("Fit row to contents", lambda: self.resizeRowToContents(row))
        menu.exec(self.viewport().mapToGlobal(position))
