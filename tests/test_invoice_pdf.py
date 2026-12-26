import sys
import types
from unittest.mock import MagicMock

# The PDF module imports the Supabase client, which needs a real .env.
fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
fake.supabase.table.return_value.select.return_value.eq.return_value.execute.return_value.data = []
sys.modules.setdefault("core.supabase_client", fake)

from reports.invoice_pdf import build_invoice_pdf  # noqa: E402


def test_invoice_pdf_accepts_markup_like_customer_text(tmp_path):
    path = tmp_path / "invoice.pdf"
    build_invoice_pdf({
        "id": 1, "total": 100, "invoice_items": [],
        "customers": {"name": "A <i>", "phone": "<b", "address": "Street <b\nLahore & Co"},
    }, str(path))
    assert path.stat().st_size > 0
