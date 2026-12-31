"""Buyer preferences and private account activity."""
from typing import Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.config import DEMO_MODE
from app.auth import require_buyer_api, require_buyer_page, verify_account_change
from app.controllers.feedback import ISSUE_TYPES, QUESTIONS
from app.controllers.profile import pages
from app.database import get_read_connection, get_write_connection
from app.schemas import PaymentMethodType

router = APIRouter(tags=["Pengaturan Pembeli"])


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    guides_enabled: bool = True
    verify_changes: bool = False
    address: str = Field(default="", max_length=500)
    payment_method: PaymentMethodType = "Transfer Bank - Virtual Account"
    pickup_id: int | None = Field(default=None, ge=1)
    send_enter: bool = True
    show_badges: bool = True
    hide_name: bool = False
    block_chat: bool = False
    rating: int | None = Field(default=None, ge=1, le=5)
    current_password: str | None = Field(default=None, max_length=128)


@router.get("/pengaturan", include_in_schema=False)
def settings_page(request: Request, user=Depends(require_buyer_page)):
    with get_read_connection() as conn:
        hubs = conn.execute("SELECT id,name,area FROM pickup_locations WHERE is_active=1 ORDER BY id").fetchall()
    return pages.TemplateResponse(request=request, name="pengaturan.html", context={
        "buyer_username": user.full_name, "hubs": hubs, "demo_mode": DEMO_MODE,
        "methods": get_args(PaymentMethodType) if DEMO_MODE else ["Bayar di Tempat (COD)"],
        "prefs": request.state.preferences, "questions": QUESTIONS, "issue_types": ISSUE_TYPES,
    })


@router.patch("/api/v1/settings")
def save_settings(payload: Preferences, request: Request, user=Depends(require_buyer_api)):
    # Only explicitly supplied model fields can be column names. Credentials never enter the update.
    changes = payload.model_dump(exclude_unset=True, exclude={"current_password"})
    if not changes:
        raise HTTPException(422, "Tidak ada perubahan.")
    if not DEMO_MODE and "payment_method" in changes and payload.payment_method != "Bayar di Tempat (COD)":
        raise HTTPException(422, "Pembayaran hanya tersedia di lokasi pengambilan.")
    if "address" in changes:
        changes["address"] = payload.address.strip()
        if 0 < len(changes["address"]) < 15:
            raise HTTPException(422, "Tuliskan alamat rumah lengkap, minimal 15 karakter.")
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if "verify_changes" in changes:
            verify_account_change(conn, user.id, payload.current_password, required=True)
        if payload.pickup_id and not conn.execute(
            "SELECT 1 FROM pickup_locations WHERE id=? AND is_active=1", (payload.pickup_id,)
        ).fetchone():
            raise HTTPException(422, "Lokasi pengambilan tidak tersedia.")
        conn.execute("INSERT OR IGNORE INTO buyer_settings(user_id) VALUES (?)", (user.id,))
        assignments = ", ".join(f"{key}=?" for key in changes)
        conn.execute(f"UPDATE buyer_settings SET {assignments} WHERE user_id=?", (*changes.values(), user.id))
        action = "UPDATE_SETTINGS"
        if "verify_changes" in changes:
            action = "VERIFICATION_ON" if payload.verify_changes else "VERIFICATION_OFF"
        conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address)
                        VALUES (?,?,'buyer_settings',?,?)""",
                     (user.id, action, str(user.id), request.client.host if request.client else "unknown"))
    return {"saved": True}


@router.get("/api/v1/settings/history/{kind}")
def history(kind: Literal["activity", "logins"], before: int | None = Query(None, ge=1),
            user=Depends(require_buyer_api)):
    query = """
        SELECT id, action, device, datetime(created_at, '+8 hours') AS time_wita
        FROM audit_logs WHERE user_id=? AND (? IS NULL OR id<?)
    """
    if kind == "logins":
        query += " AND action IN ('LOGIN_SUCCESS','REGISTER_BUYER')"
    else:
        query += """ AND created_at >= datetime('now', '-30 days')
                     AND action IN ('LOGIN_SUCCESS','LOGIN_FAILED','REGISTER_BUYER','UPDATE_PROFILE',
                                    'PASSWORD_CHANGED','UPDATE_SETTINGS','VERIFICATION_ON','VERIFICATION_OFF',
                                    'DOCUMENT_SUBMITTED','AVATAR_UPDATED','AVATAR_REMOVED')"""
    with get_read_connection() as conn:
        rows = conn.execute(query + " ORDER BY id DESC LIMIT 21", (user.id, before, before)).fetchall()
    return {"items": [dict(row) for row in rows[:20]], "more": len(rows) > 20}
