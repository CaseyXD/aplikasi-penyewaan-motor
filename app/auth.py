"""Session authentication and strict Role-Based Access Control (RBAC) dependencies."""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException, Request, Response, status

from app.config import ENVIRONMENT
from app.database import get_read_connection
from app.schemas import AuthUserResponse, UserRole
from app.security import create_signed_token, verify_password, verify_signed_token

SESSION_COOKIE_NAME = "baliride_session"
SESSION_TTL_SECONDS = 8 * 60 * 60


def set_session_cookie(response: Response, user: AuthUserResponse, version: int) -> None:
    token = create_signed_token(
        {"uid": user.id, "role": user.role, "version": version},
        ttl_seconds=SESSION_TTL_SECONDS,
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=(ENVIRONMENT == "production"),
        path="/",
    )


def verify_account_change(conn, uid: int, password: str | None, *, required: bool = False):
    """Check the current setting inside the same transaction as the account change."""
    row = conn.execute("""
        SELECT u.password_hash, s.verify_changes FROM users u
        LEFT JOIN buyer_settings s ON s.user_id=u.id WHERE u.id=?
    """, (uid,)).fetchone()
    if not row or ((required or row["verify_changes"]) and
                   not verify_password(password or "", row["password_hash"])):
        raise HTTPException(403, "Masukkan kata sandi saat ini yang benar.")


class AuthRedirectException(Exception):
    """Raised when an unauthenticated browser request hits a protected HTML page."""

    def __init__(self, target: str = "/login") -> None:
        self.target = target


class ForbiddenPageException(Exception):
    """Raised when an authenticated user accesses a page outside their role."""

    def __init__(self, user: AuthUserResponse, required_role: UserRole) -> None:
        self.user = user
        self.required_role = required_role


def get_current_user_optional(request: Request) -> Optional[AuthUserResponse]:
    """Read and verify the signed session cookie against the local users table."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None

    payload = verify_signed_token(token)
    if payload is None:
        return None

    user_id = payload.get("uid")
    if not isinstance(user_id, int):
        return None

    with get_read_connection() as conn:
        if not payload.get("sid") or conn.execute(
            "SELECT 1 FROM revoked_sessions WHERE sid = ?", (payload["sid"],)
        ).fetchone():
            return None
        row = conn.execute(
            """
            SELECT id, full_name, email, phone, role, is_active, session_version
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

    if row is None or not row["is_active"] or row["session_version"] != payload.get("version"):
        return None

    return AuthUserResponse(
        id=int(row["id"]),
        full_name=str(row["full_name"]),
        email=str(row["email"]),
        phone=str(row["phone"]),
        role=row["role"],
    )


def require_page_role(request: Request, allowed_role: UserRole) -> AuthUserResponse:
    """Enforce authentication and strict role separation for HTML pages."""
    user = get_current_user_optional(request)
    if user is None:
        raise AuthRedirectException("/login")
    if user.role != allowed_role:
        raise ForbiddenPageException(user=user, required_role=allowed_role)
    return user


def require_api_role(request: Request, allowed_role: UserRole) -> AuthUserResponse:
    """Enforce authentication and strict role separation for REST API routes."""
    user = get_current_user_optional(request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Silakan login terlebih dahulu.",
        )
    if user.role != allowed_role:
        role_label = "Admin" if allowed_role == "admin" else "Pembeli"
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Akses ditolak. Endpoint ini hanya untuk akun {role_label}.",
        )
    return user


def require_admin_api(request: Request) -> AuthUserResponse:
    return require_api_role(request, "admin")


def require_buyer_api(request: Request) -> AuthUserResponse:
    return require_api_role(request, "customer")


def require_admin_page(request: Request) -> AuthUserResponse:
    return require_page_role(request, "admin")


def require_buyer_page(request: Request) -> AuthUserResponse:
    user = require_page_role(request, "customer")
    with get_read_connection() as conn:
        row = conn.execute("SELECT * FROM buyer_settings WHERE user_id=?", (user.id,)).fetchone()
    request.state.preferences = dict(row) if row else {"user_id": user.id}
    return user


def home_route_for_role(role: UserRole) -> str:
    return "/admin/dashboard" if role == "admin" else "/katalog"
