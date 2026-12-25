import sys
import types
from unittest.mock import MagicMock

import pytest

# The PDF module imports the Supabase client, which needs a real .env.
fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
fake.supabase.table.return_value.select.return_value.eq.return_value.execute.return_value.data = []
sys.modules.setdefault("core.supabase_client", fake)

from core.cutting import can_cut, plan_cuts, rod_length_m  # noqa: E402
from reports.invoice_pdf import build_invoice_pdf  # noqa: E402


def test_invoice_pdf_accepts_markup_like_customer_text(tmp_path):
    path = tmp_path / "invoice.pdf"
    build_invoice_pdf({
        "id": 1, "total": 100, "invoice_items": [],
        "customers": {"name": "A <i>", "phone": "<b", "address": "Street <b\nLahore & Co"},
    }, str(path))
    assert path.stat().st_size > 0


@pytest.mark.parametrize("label,expected", [
    ("12 mm x 12 m", 12),
    ("Diameter: 16 mm; Length: 6 m", 6),
    ("Side: 10 mm; Length: 20 ft", 6.096),
    ("200 mm", None),
    ("2440x1220x10", None),
    (None, None),
])
def test_rod_length(label, expected):
    assert rod_length_m({"size_label": label}) == (pytest.approx(expected) if expected else None)


def test_sheets_are_not_cut():
    assert not can_cut({"category": "Sheet"})
    assert can_cut({"category": "rebar"})


def test_plan_uses_the_given_rod_length():
    assert plan_cuts([4, 2, 3, 3], rod=6) == [[4, 2], [3, 3]]
    with pytest.raises(ValueError):
        plan_cuts([7], rod=6)
