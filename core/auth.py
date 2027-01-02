"""Login, signup and logout using Supabase Auth."""
import httpx
from supabase_auth.errors import AuthRetryableError
from core.supabase_client import SUPABASE_KEY, SUPABASE_URL, supabase


class AuthError(Exception):
    """Message is safe to show to the user."""


def login(email, password, expected_role=None):
    email = (email or "").strip()
    if not email or not password:
        raise AuthError("Enter your email and password.")
    if expected_role not in (None, "customer", "admin"):
        raise AuthError("Unsupported login type.")
    try:
        res = supabase.auth.sign_in_with_password({"email": email, "password": password})
    except (httpx.HTTPError, AuthRetryableError) as e:
        raise AuthError(
            "Could not reach the server. Check your internet connection and try again."
        ) from e
    except Exception as e:
        raise AuthError("Wrong email or password.") from e

    user = res.user
    try:
        blocked = (
            supabase.rpc("is_email_blacklisted", {"p_email": email})
            .execute()
            .data
        )
    except Exception as e:
        supabase.auth.sign_out()
        raise AuthError(f"Could not verify account eligibility: {e}") from e
    if blocked is True:
        supabase.auth.sign_out()
        raise AuthError("This email address is not allowed to sign in.")
    try:
        profiles = supabase.table("profiles")
        rows = profiles.select("*").eq("id", user.id).execute().data
        if not rows:
            metadata = getattr(user, "user_metadata", None) or {}
            profiles.insert({
                "id": user.id,
                "email": user.email,
                "full_name": metadata.get("full_name") or user.email,
                "phone": metadata.get("phone") or "",
                "role": "customer",
            }).execute()
            rows = profiles.select("*").eq("id", user.id).execute().data
    except Exception as e:
        try:
            supabase.auth.sign_out()
        except Exception as sign_out_error:
            raise AuthError(
                f"Could not load or create your profile: {e}. "
                f"Signing out also failed: {sign_out_error}"
            ) from e
        raise AuthError(f"Could not load or create your profile: {e}") from e
    if not rows:
        supabase.auth.sign_out()
        raise AuthError("Your profile could not be created. Please try again.")
    p = rows[0]
    if p.get("role") not in ("customer", "admin"):
        try:
            supabase.auth.sign_out()
        except Exception as e:
            raise AuthError(
                "This account has an unsupported role, and signing out failed. "
                "Please close the app and contact support."
            ) from e
        raise AuthError("This account has an unsupported role.")
    allowed_roles = {
        "customer": ("customer",),
        "admin": ("admin",),
    }
    if expected_role and p.get("role") not in allowed_roles[expected_role]:
        try:
            supabase.auth.sign_out()
        except Exception as e:
            raise AuthError(
                "This account cannot use the selected login, and signing out failed. "
                "Please close the app and contact support."
            ) from e
        raise AuthError("This account cannot use the selected login.")
    return {
        "id": user.id,
        "email": user.email,
        "email_confirmed": bool(getattr(user, "email_confirmed_at", None)),
        "full_name": p.get("full_name") or user.email,
        "phone": getattr(user, "phone", None) or p.get("phone") or "",
        "role": p["role"],
    }


def signup_customer(email, password, full_name, phone=""):
    email = (email or "").strip()
    full_name = (full_name or "").strip()
    phone = (phone or "").strip()
    if not email or not full_name or not phone:
        raise AuthError("Name, email, and phone are required.")
    if len(password or "") < 6:
        raise AuthError("Password must be at least 6 characters.")
    try:
        blocked = (
            supabase.rpc("is_email_blacklisted", {"p_email": email})
            .execute()
            .data
        )
    except Exception as e:
        raise AuthError(f"Could not verify account eligibility: {e}") from e
    if blocked is True:
        raise AuthError("This email address is not allowed to register.")
    try:
        res = supabase.auth.sign_up({
            "email": email,
            "password": password,
            "options": {"data": {"full_name": full_name, "phone": phone}},
        })
    except Exception as e:
        raise AuthError(f"Could not create account: {e}") from e

    if res.session is None:
        return False
    if res.user is None:
        raise AuthError("Supabase created the account but did not return its user profile.")
    try:
        _ensure_customer_profile(res.user)
    except Exception as e:
        raise AuthError(f"Account created but its profile could not be saved: {e}") from e
    try:
        supabase.auth.sign_out()
    except Exception as e:
        raise AuthError(f"Account created, but its session could not be closed: {e}") from e
    return True


def complete_customer_signup(email, code):
    response = verify_email_otp(email, code)
    if not response.user:
        raise AuthError("Email was verified, but Supabase did not return the account.")
    try:
        _ensure_customer_profile(response.user)
    except Exception as e:
        try:
            supabase.auth.sign_out()
        except Exception as sign_out_error:
            raise AuthError(
                f"Email verified, but the customer profile could not be saved: {e}. "
                f"Signing out also failed: {sign_out_error}"
            ) from e
        raise AuthError(f"Email verified, but the customer profile could not be saved: {e}") from e
    try:
        supabase.auth.sign_out()
    except Exception as e:
        raise AuthError(f"Email verified, but the session could not be closed: {e}") from e


def _ensure_customer_profile(user):
    rows = (
        supabase.table("profiles").select("id")
        .eq("id", user.id).limit(1).execute().data
    )
    if rows:
        return
    metadata = getattr(user, "user_metadata", None) or {}
    supabase.table("profiles").insert({
        "id": user.id,
        "email": user.email,
        "full_name": metadata.get("full_name") or user.email,
        "phone": metadata.get("phone") or "",
        "role": "customer",
    }).execute()


def logout():
    try:
        supabase.auth.sign_out()
    except Exception:
        pass


def request_email_otp(email):
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise AuthError("Enter a valid email address.")
    try:
        supabase.auth.sign_in_with_otp({
            "email": email,
            "options": {"should_create_user": True},
        })
    except Exception as e:
        raise AuthError(f"Could not send verification code: {e}") from e


def verify_email_otp(email, code):
    email = (email or "").strip().lower()
    code = (code or "").strip()
    if not code:
        raise AuthError("Enter the 6-digit code.")
    try:
        res = supabase.auth.verify_otp({
            "email": email,
            "token": code,
            "type": "email",
        })
        return res
    except Exception as e:
        raise AuthError(f"Invalid or expired code: {e}") from e


def resend_email_otp(email, otp_type):
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise AuthError("Enter a valid email address.")
    if otp_type not in ("signup", "email_change"):
        raise AuthError("Unsupported verification code type.")
    try:
        supabase.auth.resend({"email": email, "type": otp_type})
    except Exception as e:
        raise AuthError(f"Could not resend verification code: {e}") from e


def request_password_reset(email):
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise AuthError("Enter a valid email address.")
    try:
        response = httpx.post(
            f"{SUPABASE_URL.rstrip('/')}/functions/v1/request-password-reset",
            headers={
                "apikey": SUPABASE_KEY,
                "Authorization": f"Bearer {SUPABASE_KEY}",
            },
            json={"email": email},
            timeout=15.0,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        try:
            response_body = e.response.json()
        except ValueError:
            response_body = {}
        if (
            isinstance(response_body, dict)
            and response_body.get("code") == "NOT_FOUND"
        ):
            detail = (
                "The password reset service is not deployed. "
                "Deploy the request-password-reset Supabase Edge Function."
            )
        else:
            detail = (
                response_body.get("error")
                if isinstance(response_body, dict) else None
            )
        if not isinstance(detail, str) or not detail.strip():
            detail = "Could not send password reset code."
        raise AuthError(detail) from e
    except httpx.RequestError as e:
        raise AuthError("Could not reach the password reset service.") from e


def complete_password_reset(email, code, new_password):
    email = (email or "").strip().lower()
    code = (code or "").strip()
    if not email or "@" not in email:
        raise AuthError("Enter a valid email address.")
    if not code:
        raise AuthError("Enter the 6-digit reset code.")
    if len(new_password or "") < 6:
        raise AuthError("Password must be at least 6 characters.")

    try:
        response = supabase.auth.verify_otp({
            "email": email,
            "token": code,
            "type": "recovery",
        })
    except Exception as e:
        raise AuthError(f"Invalid or expired reset code: {e}") from e
    if not response.user:
        raise AuthError("The code was accepted, but Supabase did not return the account.")

    try:
        profiles = (
            supabase.table("profiles").select("role")
            .eq("id", response.user.id).limit(1).execute().data
        )
    except Exception as e:
        try:
            supabase.auth.sign_out()
        except Exception as sign_out_error:
            raise AuthError(
                f"Could not verify the account type: {e}. "
                f"Closing the recovery session also failed: {sign_out_error}"
            ) from e
        raise AuthError(f"Could not verify the account type: {e}") from e
    if not profiles or profiles[0].get("role") not in ("customer", "admin"):
        try:
            supabase.auth.sign_out()
        except Exception as e:
            raise AuthError(
                "Password reset is not available for this account, and "
                f"the recovery session could not be closed: {e}"
            ) from e
        raise AuthError("Password reset is not available for this account.")

    try:
        supabase.auth.update_user({"password": new_password})
    except Exception as e:
        try:
            supabase.auth.sign_out()
        except Exception as sign_out_error:
            raise AuthError(
                f"Could not update the password: {e}. "
                f"Closing the recovery session also failed: {sign_out_error}"
            ) from e
        raise AuthError(f"Could not update the password: {e}") from e
    try:
        supabase.auth.sign_out()
    except Exception as e:
        raise AuthError(f"Password changed, but the recovery session could not be closed: {e}") from e


def request_email_change(email):
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise AuthError("Enter a valid email address.")
    try:
        supabase.auth.update_user({"email": email})
    except Exception as e:
        raise AuthError(f"Could not send email verification code: {e}") from e


def verify_contact_change(contact_type, verification_email, token, expected_email):
    verification_email = (verification_email or "").strip().lower()
    token = (token or "").strip()
    expected_email = (expected_email or "").strip().lower()
    if not verification_email or not expected_email or not token:
        raise AuthError("Enter the email address and OTP.")
    if contact_type != "email":
        raise AuthError("Unsupported contact type.")
    try:
        response = supabase.auth.verify_otp({
            "email": verification_email,
            "token": token,
            "type": "email_change",
        })
    except Exception as e:
        raise AuthError(f"Could not verify the new email: {e}") from e

    verified_user = getattr(response, "user", None)
    if verified_user is None or not getattr(verified_user, "id", None):
        return False
    verified_email = (getattr(verified_user, "email", None) or "").strip().lower()
    if verified_email != expected_email:
        return False

    try:
        supabase.rpc("sync_verified_contact", {}).execute()
        profile_rows = (
            supabase.table("profiles").select("email")
            .eq("id", verified_user.id).limit(1).execute().data
        )
    except Exception as e:
        raise AuthError(
            "The email was verified in Authentication, but the customer profile "
            "could not be synchronized. Apply "
            "database/step13_sync_verified_email.sql in the Supabase SQL Editor. "
            f"Details: {e}"
        ) from e

    profile_email = (
        (profile_rows[0].get("email") or "").strip().lower()
        if profile_rows else ""
    )
    if profile_email != verified_email:
        raise AuthError(
            "The email was verified in Authentication, but the customer profile "
            "still has a different email. Apply "
            "database/step13_sync_verified_email.sql in the Supabase SQL Editor."
        )
    return True


def change_customer_password(current_password, new_password, confirm_password):
    if not current_password:
        raise AuthError("Enter your current password.")
    if len(new_password or "") < 6:
        raise AuthError("New password must be at least 6 characters.")
    if new_password != confirm_password:
        raise AuthError("The new passwords do not match.")
    try:
        supabase.auth.update_user({
            "current_password": current_password,
            "password": new_password,
        })
    except Exception as e:
        raise AuthError(f"Could not change your password: {e}") from e
