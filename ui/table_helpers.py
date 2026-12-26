from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QTableWidgetItem

from ui.theme import COLORS


_STATUS_PALETTES = {
    "success": (COLORS["success"], "#1D332B"),
    "warning": (COLORS["warning"], "#352E20"),
    "steel": ("#A7C5D9", "#233642"),
    "danger": ("#E58A8A", "#382628"),
    "neutral": (COLORS["secondary_text"], COLORS["elevated"]),
}

_EXACT_STATUS_TONES = {
    "approved": "success",
    "completed": "success",
    "delivered": "success",
    "paid": "success",
    "fully paid": "success",
    "quotation ready": "success",
    "prepared": "steel",
    "advance paid": "steel",
    "refunded": "steel",
    "pending": "warning",
    "unpaid": "warning",
    "awaiting quotation": "warning",
    "rejected": "danger",
    "cancelled": "danger",
    "not invoiced": "neutral",
}


def status_item(status):
    text = str(status)
    normalized = " ".join(text.casefold().replace("-", " ").split())
    tone = _EXACT_STATUS_TONES.get(normalized, "neutral")
    if "awaiting confirmation" in normalized or normalized.endswith(" due"):
        tone = "warning"
    elif normalized.startswith("refunded "):
        tone = "steel"

    foreground, background = _STATUS_PALETTES[tone]
    item = QTableWidgetItem(text)
    item.setTextAlignment(Qt.AlignCenter)
    item.setForeground(QColor(foreground))
    item.setBackground(QColor(background))
    font = item.font()
    font.setWeight(QFont.DemiBold)
    item.setFont(font)
    return item


def numeric_item(value, emphasize=False):
    item = QTableWidgetItem(str(value))
    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if emphasize:
        font = item.font()
        font.setWeight(QFont.DemiBold)
        item.setFont(font)
    return item


def format_timestamp(value, include_time=False):
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text.replace("T", " ")[:16]
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone()
    pattern = "%d %b %Y, %H:%M" if include_time else "%d %b %Y"
    return parsed.strftime(pattern)
