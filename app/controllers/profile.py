"""Buyer profile page & APIs: view, update profile in DB, and delete account."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.auth import (
    SESSION_COOKIE_NAME,
    set_session_cookie,
    require_buyer_api,
    require_buyer_page,
    verify_account_change,
)
from app.config import APP_NAME, APP_VERSION, DEMO_MODE
from app.database import get_write_connection
from app.schemas import AccountDeleteRequest, AuthUserResponse, ProfileUpdateRequest
from app.security import hash_password, verify_signed_token

BASE_DIR = Path(__file__).resolve().parent.parent.parent
pages = Jinja2Templates(directory=str(BASE_DIR / "pages"))

router = APIRouter(tags=["Profil Pembeli"])


@router.get("/profil", response_class=HTMLResponse, include_in_schema=False)
async def profile_page(
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_page),
) -> HTMLResponse:
    """Render the Buyer Profile page ('Profil Saya')."""
    return pages.TemplateResponse(
        request=request,
        name="profil.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "buyer_username": current_user.full_name,
            "buyer_email": current_user.email,
            "buyer_phone": current_user.phone,
            "buyer_id": current_user.id,
            "demo_mode": DEMO_MODE,
        },
    )


@router.get(
    "/api/v1/profile",
    response_model=AuthUserResponse,
    summary="Ambil Data Profil Pembeli",
)
async def get_profile(
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> AuthUserResponse:
    return current_user


@router.put(
    "/api/v1/profile",
    response_model=AuthUserResponse,
    summary="Perbarui Profil Pembeli di Database",
)
async def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    response: Response,
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> AuthUserResponse:
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        sensitive = bool(payload.new_password) or payload.email != current_user.email
        verify_account_change(conn, current_user.id, payload.current_password,
                              required=not DEMO_MODE and sensitive)
        conflict = conn.execute(
            "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?",
            (payload.email, current_user.id),
        ).fetchone()
        if conflict is not None:
            raise HTTPException(
                status_code=409,
                detail="Email tersebut sudah digunakan oleh akun lain.",
            )

        session = verify_signed_token(request.cookies.get(SESSION_COOKIE_NAME, ""))
        version = conn.execute("SELECT session_version FROM users WHERE id=?", (current_user.id,)).fetchone()[0]
        if not session or not session.get("sid") or session.get("version") != version:
            raise HTTPException(401, "Sesi telah berakhir.")
        conn.execute(
            "INSERT OR IGNORE INTO revoked_sessions VALUES (?, ?)",
            (session["sid"], session["exp"]),
        )
        if sensitive:
            version += 1
            conn.execute("UPDATE users SET session_version=? WHERE id=?", (version, current_user.id))
        if payload.new_password:
            conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address)
                            VALUES (?, 'PASSWORD_CHANGED', 'users', ?, ?)""",
                         (current_user.id, str(current_user.id), client_ip))
            pw_hash = hash_password(payload.new_password)
            conn.execute(
                """
                UPDATE users
                SET full_name = ?, email = ?, phone = ?, password_hash = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (payload.full_name, payload.email, payload.phone, pw_hash, current_user.id),
            )
        else:
            conn.execute(
                """
                UPDATE users
                SET full_name = ?, email = ?, phone = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (payload.full_name, payload.email, payload.phone, current_user.id),
            )

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'UPDATE_PROFILE', 'users', ?, ?, ?)
            """,
            (
                current_user.id,
                str(current_user.id),
                client_ip,
                f"Pembeli memperbarui profil ({payload.full_name}, {payload.email}).",
            ),
        )

    updated_user = AuthUserResponse(
        id=current_user.id,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        role=current_user.role,
    )
    set_session_cookie(response, updated_user, version)
    return updated_user


@router.delete(
    "/api/v1/profile",
    summary="Hapus Akun Pembeli dari Database",
)
async def delete_account(
    payload: AccountDeleteRequest,
    request: Request,
    response: Response,
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> dict[str, str]:
    client_ip = request.client.host if request.client else "unknown"
    _ = payload.confirmation

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        verify_account_change(conn, current_user.id, payload.current_password, required=not DEMO_MODE)
        if conn.execute(
            """SELECT 1 FROM bookings WHERE user_id = ?
               AND status IN ('Menunggu', 'Dikonfirmasi', 'Berjalan') LIMIT 1""",
            (current_user.id,),
        ).fetchone():
            raise HTTPException(409, "Selesaikan atau batalkan pesanan aktif sebelum menghapus akun.")
        # Remove dependent booking change requests and bookings first to satisfy FK constraints
        conn.execute(
            """
            DELETE FROM booking_change_requests
            WHERE requested_by_user_id = ?
               OR booking_id IN (SELECT id FROM bookings WHERE user_id = ?)
            """,
            (current_user.id, current_user.id),
        )
        conn.execute("DELETE FROM bookings WHERE user_id = ?", (current_user.id,))
        conn.execute("DELETE FROM users WHERE id = ?", (current_user.id,))
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (NULL, 'DELETE_ACCOUNT', 'users', ?, ?, ?)
            """,
            (
                str(current_user.id),
                client_ip,
                f"Akun pembeli {current_user.full_name} ({current_user.email}) dihapus permanen.",
            ),
        )

    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {
        "message": "Akun Anda beserta data pesanan terkait telah dihapus permanen dari database.",
        "redirect_to": "/login",
    }
