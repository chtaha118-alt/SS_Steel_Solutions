import httpx

from core.supabase_client import SUPABASE_KEY, SUPABASE_URL, supabase


class AdminUsersError(Exception):
    """User-facing error from the registered-user management operations."""


def list_registered_users():
    try:
        response = (
            supabase.table("profiles")
            .select("id,email,full_name,phone,role")
            .order("email")
            .execute()
        )
        users = response.data or []
        blacklisted = (
            supabase.table("email_blacklist")
            .select("email")
            .execute()
            .data
            or []
        )
    except Exception as e:
        raise AdminUsersError(f"Could not load registered users: {e}") from e

    blocked = {str(row.get("email") or "").strip().lower() for row in blacklisted}
    for user in users:
        user["blacklisted"] = str(user.get("email") or "").strip().lower() in blocked
    return users


def blacklist_email(email):
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise AdminUsersError("Enter a valid email address.")
    try:
        supabase.table("email_blacklist").upsert(
            {"email": email},
            on_conflict="email",
        ).execute()
    except Exception as e:
        raise AdminUsersError(f"Could not blacklist this email: {e}") from e


def remove_registered_user(user_id, email):
    email = (email or "").strip().lower()
    if not user_id:
        raise AdminUsersError("Select a registered user.")

    try:
        session = supabase.auth.get_session()
        access_token = getattr(session, "access_token", None)
    except Exception:
        access_token = None
    if not access_token:
        raise AdminUsersError("Your admin session expired. Sign in again.")

    try:
        response = httpx.post(
            f"{SUPABASE_URL.rstrip('/')}/functions/v1/manage-registered-users",
            headers={
                "apikey": SUPABASE_KEY,
                "Authorization": f"Bearer {access_token}",
            },
            json={"action": "delete", "user_id": user_id, "email": email},
            timeout=20,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        try:
            detail = e.response.json().get("error")
        except ValueError:
            detail = None
        raise AdminUsersError(detail or "Could not remove this registered user.") from e
    except httpx.RequestError as e:
        raise AdminUsersError("Could not reach the account-removal service.") from e

