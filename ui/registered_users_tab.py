from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.admin_users import (
    AdminUsersError,
    blacklist_email,
    list_registered_users,
    remove_registered_user,
)


class RegisteredUsersTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        heading = QLabel("Registered Users")
        heading.setObjectName("pageHeading")
        layout.addWidget(heading)

        actions = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        actions.addWidget(refresh)
        actions.addStretch()
        blacklist = QPushButton("Blacklist selected email")
        blacklist.setProperty("buttonVariant", "danger")
        blacklist.clicked.connect(self.blacklist_selected)
        actions.addWidget(blacklist)
        remove = QPushButton("Remove selected account")
        remove.setProperty("buttonVariant", "danger")
        remove.clicked.connect(self.remove_selected)
        actions.addWidget(remove)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Name", "Email", "Phone", "Role", "Status", "User ID",
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.table.setColumnHidden(5, True)
        layout.addWidget(self.table)

        self.users = []
        self.refresh()

    def refresh(self):
        try:
            self.users = list_registered_users()
        except AdminUsersError as e:
            QMessageBox.warning(self, "Registered users", str(e))
            return

        self.table.setRowCount(0)
        for row, user in enumerate(self.users):
            self.table.insertRow(row)
            values = [
                user.get("full_name") or "",
                user.get("email") or "",
                user.get("phone") or "",
                user.get("role") or "",
                "Blacklisted" if user.get("blacklisted") else "Active",
                user.get("id") or "",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.UserRole, user)
                self.table.setItem(row, column, item)

    def selected_user(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Registered users", "Select a user first.")
            return None
        user = self.table.item(row, 0).data(Qt.UserRole)
        if user.get("role") == "admin":
            QMessageBox.warning(self, "Registered users", "Administrator accounts cannot be removed.")
            return None
        return user

    def blacklist_selected(self):
        user = self.selected_user()
        if not user:
            return
        email = user.get("email") or ""
        if QMessageBox.question(
            self,
            "Blacklist email",
            f"Blacklist {email}?\nThe email will not be allowed to register again.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            blacklist_email(email)
        except AdminUsersError as e:
            QMessageBox.warning(self, "Could not blacklist email", str(e))
            return
        QMessageBox.information(self, "Email blacklisted", f"{email} is now blacklisted.")
        self.refresh()

    def remove_selected(self):
        user = self.selected_user()
        if not user:
            return
        email = user.get("email") or ""
        if QMessageBox.question(
            self,
            "Remove account",
            f"Remove the account for {email}?\nThis deletes the registration permanently.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            remove_registered_user(user.get("id"), email)
        except AdminUsersError as e:
            QMessageBox.warning(self, "Could not remove account", str(e))
            return
        QMessageBox.information(self, "Account removed", f"{email} was removed.")
        self.refresh()

