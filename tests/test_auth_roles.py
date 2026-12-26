import sys
import types
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

fake = types.ModuleType("core.supabase_client")
fake.supabase = MagicMock()
sys.modules.setdefault("core.supabase_client", fake)
sys.modules["core.supabase_client"].SUPABASE_KEY = ""
sys.modules["core.supabase_client"].SUPABASE_URL = ""

from core import auth  # noqa: E402


@pytest.mark.parametrize("role", ["admin", "customer"])
def test_login_accepts_only_admin_and_customer_roles(monkeypatch, role):
    client = MagicMock()
    user = SimpleNamespace(
        id="user-1",
        email="user@example.com",
        email_confirmed_at="2026-01-01",
        phone=None,
        user_metadata={},
    )
    client.auth.sign_in_with_password.return_value.user = user
    client.table.return_value.select.return_value.eq.return_value.execute.return_value.data = [{
        "id": "user-1",
        "full_name": "User",
        "phone": "",
        "role": role,
    }]
    monkeypatch.setattr(auth, "supabase", client)

    result = auth.login("user@example.com", "secret")

    assert result["role"] == role
    client.auth.sign_out.assert_not_called()


def test_login_rejects_legacy_staff_role(monkeypatch):
    client = MagicMock()
    client.auth.sign_in_with_password.return_value.user = SimpleNamespace(
        id="user-1", email="user@example.com", user_metadata={},
    )
    client.table.return_value.select.return_value.eq.return_value.execute.return_value.data = [{
        "id": "user-1",
        "role": "staff",
    }]
    monkeypatch.setattr(auth, "supabase", client)

    with pytest.raises(auth.AuthError, match="unsupported role"):
        auth.login("user@example.com", "secret")

    client.auth.sign_out.assert_called_once()
