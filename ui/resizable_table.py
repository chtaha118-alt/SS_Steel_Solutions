from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QHeaderView, QMenu, QTableWidget,
)


class ResizableTableWidget(QTableWidget):
    def __init__(self, rows=0, columns=0, parent=None):
        super().__init__(rows, columns, parent)
        horizontal = self.horizontalHeader()
        horizontal.setSectionResizeMode(QHeaderView.Interactive)
        horizontal.setDefaultSectionSize(140)
        horizontal.setMinimumSectionSize(52)
        horizontal.setHighlightSections(False)

        vertical = self.verticalHeader()
        vertical.setSectionResizeMode(QHeaderView.Interactive)
        vertical.setDefaultSectionSize(40)
        vertical.setMinimumSectionSize(24)

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setShowGrid(False)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_resize_menu)

        vertical.setDefaultSectionSize(44)
        self.setWordWrap(True)
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.timeout.connect(self.fit_to_view)
        model = self.model()
        for signal in (model.rowsInserted, model.columnsInserted,
                       model.dataChanged, model.modelReset):
            signal.connect(self._schedule_fit)

    def _schedule_fit(self, *_):
        self._fit_timer.start(0)

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._schedule_fit()

    def fit_to_view(self):
        """Show full content, then share any spare width between columns."""
        header = self.horizontalHeader()
        columns = [c for c in range(self.columnCount()) if not self.isColumnHidden(c)]
        if not columns:
            return
        widths = [
            min(360, max(80, self.sizeHintForColumn(c), header.sectionSizeHint(c)) + 16)
            for c in columns
        ]
        spare = max(0, self.viewport().width() - sum(widths))
        share, remainder = divmod(spare, len(columns))
        for position, (column, width) in enumerate(zip(columns, widths)):
            extra = share + (1 if position < remainder else 0)
            self.setColumnWidth(column, width + extra)
        for row in range(min(self.rowCount(), 500)):
            self.setRowHeight(row, max(44, self.sizeHintForRow(row)))

    def setItem(self, row, column, item):
        if item is not None and not item.toolTip():
            text = item.text()
            if len(text) > 24 or "\n" in text:
                item.setToolTip(text)
        super().setItem(row, column, item)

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
        menu.addSeparator()
        menu.addAction("Copy cell", lambda: self._copy_cell(row, column))
        menu.addAction("Copy row", lambda: self._copy_row(row))
        menu.exec(self.viewport().mapToGlobal(position))

    def _copy_cell(self, row, column):
        item = self.item(row, column)
        if item is not None:
            QApplication.clipboard().setText(item.text())

    def _copy_row(self, row):
        values = []
        for column in range(self.columnCount()):
            item = self.item(row, column)
            values.append(item.text() if item is not None else "")
        QApplication.clipboard().setText("\t".join(values))
