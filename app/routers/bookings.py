"""Booking & rental workflow endpoints (Feature 12 / F-05 & F-06)."""

from __future__ import annotations

import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.config import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_BUYER_EMAIL,
    DEFAULT_BUYER_PHONE,
    DEFAULT_BUYER_USERNAME,
)
from app.database import get_read_connection, get_write_connection
from app.history import load_cancelled_booking_history
from app.schemas import (
    BookingCancelRequest,
    BookingCreateRequest,
    BookingCreateResponse,
    BookingDeleteResponse,
    BookingItem,
    BookingListResponse,
    BookingStatus,
    BookingUpdateRequest,
    PickupLocationItem,
)
from app.security import hash_password

BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter(tags=["Pemesanan & Penyewaan (F-05/F-06)"])

_BOOKING_SELECT = """
    SELECT
        b.id,
        b.booking_code,
        u.full_name AS customer_name,
        u.email AS customer_email,
        u.phone AS customer_phone,
        b.motor_id,
        (m.brand || ' ' || m.model) AS motor_name,
        m.plate_number,
        mc.name AS category_name,
        b.pickup_location_id,
        pl.name AS pickup_location,
        pl.area AS pickup_area,
        b.start_date,
        b.end_date,
        b.duration_days,
        b.daily_rate_snapshot,
        b.total_cost,
        b.status,
        b.notes,
        b.created_at
    FROM bookings b
    INNER JOIN users u ON b.user_id = u.id
    INNER JOIN motors m ON b.motor_id = m.id
    INNER JOIN motor_categories mc ON m.category_id = mc.id
    INNER JOIN pickup_locations pl ON b.pickup_location_id = pl.id
"""


def _generate_booking_code(conn) -> str:
    """Generate a unique booking code formatted like BR-YYYYMMDD-NNN."""
    prefix = f"BR-{datetime.now().strftime('%Y%m%d')}"
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM bookings WHERE booking_code LIKE ?",
        (f"{prefix}-%",),
    ).fetchone()
    seq = int(row["cnt"]) + 1
    while True:
        candidate = f"{prefix}-{seq:03d}"
        exists = conn.execute(
            "SELECT 1 FROM bookings WHERE booking_code = ?",
            (candidate,),
        ).fetchone()
        if exists is None:
            return candidate
        seq += 1


@router.get("/pemesanan", response_class=HTMLResponse, include_in_schema=False)
async def booking_page(
    request: Request,
    motor_id: Optional[int] = Query(default=None, ge=1),
) -> HTMLResponse:
    """Render the Booking & Rental page (Feature 12)."""
    return templates.TemplateResponse(
        request=request,
        name="pemesanan.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "preselected_motor_id": motor_id,
            "buyer_username": DEFAULT_BUYER_USERNAME,
            "buyer_email": DEFAULT_BUYER_EMAIL,
            "buyer_phone": DEFAULT_BUYER_PHONE,
        },
    )


@router.get(
    "/api/v1/pickup-locations",
    response_model=list[PickupLocationItem],
    summary="Daftar Lokasi Pengambilan Motor",
)
async def list_pickup_locations() -> list[PickupLocationItem]:
    """Return active pickup hubs in Bali from the local SQLite database."""
    with get_read_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, name, area, address
            FROM pickup_locations
            WHERE is_active = 1
            ORDER BY id ASC
            """
        ).fetchall()
    return [PickupLocationItem(**dict(r)) for r in rows]


@router.get(
    "/api/v1/bookings",
    response_model=BookingListResponse,
    summary="F-05/F-06 Daftar & Lacak Pemesanan",
)
async def list_bookings(
    search: Optional[str] = Query(
        default=None,
        max_length=80,
        description="Cari berdasarkan kode booking, nama, email, atau motor",
    ),
    booking_status: Optional[BookingStatus] = Query(default=None, alias="status"),
    email: Optional[str] = Query(default=None, max_length=120),
) -> BookingListResponse:
    """List rental bookings with parameterized filtering via read-only connection."""
    query = _BOOKING_SELECT + " WHERE 1 = 1"
    params: list[str] = []

    if booking_status is not None:
        query += " AND b.status = ?"
        params.append(booking_status)

    if email is not None and email.strip():
        query += " AND LOWER(u.email) = LOWER(?)"
        params.append(email.strip())

    if search is not None and search.strip():
        like = f"%{search.strip()}%"
        query += (
            " AND (b.booking_code LIKE ? OR u.full_name LIKE ? OR u.email LIKE ?"
            " OR m.brand LIKE ? OR m.model LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    query += " ORDER BY b.created_at DESC, b.id DESC LIMIT 50"

    with get_read_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        cancelled_items = load_cancelled_booking_history(
            conn,
            status_filter=booking_status,
            search=search,
            email=email,
        )

    db_items = [dict(row) for row in rows]
    existing_codes = {item["booking_code"] for item in db_items}
    merged = db_items + [c for c in cancelled_items if c["booking_code"] not in existing_codes]
    merged.sort(key=lambda x: str(x.get("created_at", "")), reverse=True)

    items = [BookingItem(**item) for item in merged[:50]]
    return BookingListResponse(items=items, total=len(items))


@router.get(
    "/api/v1/bookings/{booking_code}",
    response_model=BookingItem,
    summary="Detail Pemesanan Berdasarkan Kode Booking",
)
async def get_booking_by_code(booking_code: str) -> BookingItem:
    """Fetch a single booking record by its unique booking code."""
    cleaned_code = booking_code.strip().upper()
    with get_read_connection() as conn:
        row = conn.execute(
            _BOOKING_SELECT + " WHERE UPPER(b.booking_code) = ?",
            (cleaned_code,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")
    return BookingItem(**dict(row))


@router.post(
    "/api/v1/bookings",
    response_model=BookingCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="F-05 Buat Pemesanan & Penyewaan Baru",
)
async def create_booking(
    payload: BookingCreateRequest,
    request: Request,
) -> BookingCreateResponse:
    """Create a validated booking in the local 3NF database with overlap and rate integrity checks."""
    client_ip = request.client.host if request.client else "unknown"
    start_str = payload.start_date.isoformat()
    end_str = payload.end_date.isoformat()
    duration_days = (payload.end_date - payload.start_date).days

    with get_write_connection() as conn:
        motor = conn.execute(
            "SELECT id, brand, model, daily_rate, status FROM motors WHERE id = ?",
            (payload.motor_id,),
        ).fetchone()
        if motor is None:
            raise HTTPException(status_code=404, detail="Unit motor yang dipilih tidak ditemukan.")
        if motor["status"] == "Perawatan":
            raise HTTPException(
                status_code=409,
                detail="Unit motor sedang dalam perawatan dan belum dapat disewa.",
            )

        location = conn.execute(
            "SELECT id, is_active FROM pickup_locations WHERE id = ?",
            (payload.pickup_location_id,),
        ).fetchone()
        if location is None or not location["is_active"]:
            raise HTTPException(
                status_code=404,
                detail="Lokasi pengambilan tidak ditemukan atau sedang nonaktif.",
            )

        conflict = conn.execute(
            """
            SELECT booking_code, start_date, end_date
            FROM bookings
            WHERE motor_id = ?
              AND status IN ('Menunggu', 'Dikonfirmasi', 'Berjalan')
              AND start_date <= ?
              AND end_date >= ?
            LIMIT 1
            """,
            (payload.motor_id, end_str, start_str),
        ).fetchone()
        if conflict is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Jadwal bentrok dengan pesanan {conflict['booking_code']} "
                    f"({conflict['start_date']} s/d {conflict['end_date']}). "
                    "Silakan pilih tanggal atau unit motor lain."
                ),
            )

        user_row = conn.execute(
            "SELECT id, role, is_active FROM users WHERE LOWER(email) = LOWER(?)",
            (payload.customer_email,),
        ).fetchone()

        if user_row is not None:
            if user_row["role"] != "customer":
                raise HTTPException(
                    status_code=400,
                    detail="Email tersebut terdaftar sebagai akun pengelola. Gunakan email pelanggan.",
                )
            if not user_row["is_active"]:
                raise HTTPException(
                    status_code=403,
                    detail="Akun pelanggan sedang dinonaktifkan.",
                )
            user_id = int(user_row["id"])
            conn.execute(
                """
                UPDATE users
                SET full_name = ?, phone = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (payload.customer_name, payload.customer_phone, user_id),
            )
        else:
            temp_hash = hash_password(secrets.token_urlsafe(18))
            cur_user = conn.execute(
                """
                INSERT INTO users (full_name, email, phone, password_hash, role, is_active)
                VALUES (?, ?, ?, ?, 'customer', 1)
                """,
                (payload.customer_name, payload.customer_email, payload.customer_phone, temp_hash),
            )
            user_id = int(cur_user.lastrowid)

        daily_rate_snapshot = int(motor["daily_rate"])
        total_cost = duration_days * daily_rate_snapshot
        booking_code = _generate_booking_code(conn)

        cur_booking = conn.execute(
            """
            INSERT INTO bookings (
                booking_code, user_id, motor_id, pickup_location_id,
                start_date, end_date, duration_days, daily_rate_snapshot,
                total_cost, status, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Menunggu', ?)
            """,
            (
                booking_code,
                user_id,
                payload.motor_id,
                payload.pickup_location_id,
                start_str,
                end_str,
                duration_days,
                daily_rate_snapshot,
                total_cost,
                payload.notes,
            ),
        )
        booking_id = int(cur_booking.lastrowid)

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                "CREATE_BOOKING",
                "bookings",
                str(booking_id),
                client_ip,
                f"Pemesanan {booking_code} ({motor['brand']} {motor['model']}, {duration_days} hari, Rp{total_cost:,}).",
            ),
        )

        created_row = conn.execute(
            _BOOKING_SELECT + " WHERE b.id = ?",
            (booking_id,),
        ).fetchone()

    return BookingCreateResponse(
        message=f"Pemesanan {booking_code} berhasil dibuat dan menunggu konfirmasi.",
        booking=BookingItem(**dict(created_row)),
    )


@router.post(
    "/api/v1/bookings/{booking_code}/cancel",
    response_model=BookingItem,
    summary="F-06 Batalkan & Hapus Pemesanan dari Database",
)
async def cancel_booking(
    booking_code: str,
    payload: BookingCancelRequest,
    request: Request,
) -> BookingItem:
    """Cancel a pending/confirmed booking by deleting it from bookings and returning a history snapshot."""
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        row = conn.execute(
            _BOOKING_SELECT + " WHERE UPPER(b.booking_code) = ?",
            (cleaned_code,),
        ).fetchone()

        if row is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")

        user_row = conn.execute(
            "SELECT user_id FROM bookings WHERE id = ?",
            (row["id"],),
        ).fetchone()
        user_id = user_row["user_id"] if user_row else None

        if row["customer_email"].lower() != payload.customer_email:
            raise HTTPException(
                status_code=403,
                detail="Email tidak cocok dengan data pemesan untuk kode booking ini.",
            )

        if row["status"] not in ("Menunggu", "Dikonfirmasi"):
            raise HTTPException(
                status_code=409,
                detail=f"Pesanan berstatus '{row['status']}' tidak dapat dibatalkan.",
            )

        cancel_note = (payload.reason or "").strip()
        updated_notes = row["notes"]
        if cancel_note:
            updated_notes = (
                f"{row['notes']} | Dibatalkan pelanggan: {cancel_note}"
                if row["notes"]
                else f"Dibatalkan pelanggan: {cancel_note}"
            )[:300]

        snapshot = dict(row)
        snapshot["status"] = "Dibatalkan"
        snapshot["notes"] = updated_notes

        conn.execute("DELETE FROM bookings WHERE id = ?", (row["id"],))

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                "CANCEL_AND_DELETE_BOOKING",
                "bookings",
                str(row["id"]),
                client_ip,
                json.dumps(snapshot, ensure_ascii=False),
            ),
        )

    return BookingItem(**snapshot)


@router.put(
    "/api/v1/bookings/{booking_code}",
    response_model=BookingItem,
    summary="F-06 Perbarui Data Pemesanan Pelanggan",
)
async def update_booking(
    booking_code: str,
    payload: BookingUpdateRequest,
    request: Request,
) -> BookingItem:
    """Update motor, pickup location, rental dates, or notes for a pending/confirmed booking."""
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"
    start_str = payload.start_date.isoformat()
    end_str = payload.end_date.isoformat()
    duration_days = (payload.end_date - payload.start_date).days

    with get_write_connection() as conn:
        existing = conn.execute(
            "SELECT id, user_id, status FROM bookings WHERE UPPER(booking_code) = ?",
            (cleaned_code,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")
        if existing["status"] not in ("Menunggu", "Dikonfirmasi"):
            raise HTTPException(
                status_code=409,
                detail=f"Pesanan berstatus '{existing['status']}' tidak dapat diubah.",
            )

        motor = conn.execute(
            "SELECT id, brand, model, daily_rate, status FROM motors WHERE id = ?",
            (payload.motor_id,),
        ).fetchone()
        if motor is None:
            raise HTTPException(status_code=404, detail="Unit motor yang dipilih tidak ditemukan.")
        if motor["status"] == "Perawatan":
            raise HTTPException(
                status_code=409,
                detail="Unit motor sedang dalam perawatan dan belum dapat disewa.",
            )

        location = conn.execute(
            "SELECT id, is_active FROM pickup_locations WHERE id = ?",
            (payload.pickup_location_id,),
        ).fetchone()
        if location is None or not location["is_active"]:
            raise HTTPException(
                status_code=404,
                detail="Lokasi pengambilan tidak ditemukan atau sedang nonaktif.",
            )

        conflict = conn.execute(
            """
            SELECT booking_code, start_date, end_date
            FROM bookings
            WHERE motor_id = ?
              AND id != ?
              AND status IN ('Menunggu', 'Dikonfirmasi', 'Berjalan')
              AND start_date <= ?
              AND end_date >= ?
            LIMIT 1
            """,
            (payload.motor_id, existing["id"], end_str, start_str),
        ).fetchone()
        if conflict is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Jadwal bentrok dengan pesanan {conflict['booking_code']} "
                    f"({conflict['start_date']} s/d {conflict['end_date']})."
                ),
            )

        daily_rate_snapshot = int(motor["daily_rate"])
        total_cost = duration_days * daily_rate_snapshot

        conn.execute(
            """
            UPDATE bookings
            SET motor_id = ?,
                pickup_location_id = ?,
                start_date = ?,
                end_date = ?,
                duration_days = ?,
                daily_rate_snapshot = ?,
                total_cost = ?,
                notes = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                payload.motor_id,
                payload.pickup_location_id,
                start_str,
                end_str,
                duration_days,
                daily_rate_snapshot,
                total_cost,
                payload.notes,
                existing["id"],
            ),
        )

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                existing["user_id"],
                "UPDATE_BOOKING",
                "bookings",
                str(existing["id"]),
                client_ip,
                f"Pembaruan pesanan {cleaned_code} ({motor['brand']} {motor['model']}, {duration_days} hari, Rp{total_cost:,}).",
            ),
        )

        updated_row = conn.execute(
            _BOOKING_SELECT + " WHERE b.id = ?",
            (existing["id"],),
        ).fetchone()

    return BookingItem(**dict(updated_row))
