"""Booking & rental workflow endpoints (Feature 12 / F-05 & F-06 — buyer only)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.auth import require_buyer_api, require_buyer_page
from app.config import APP_NAME, APP_VERSION, DEMO_MODE
from app.database import get_read_connection, get_write_connection
from app.history import load_cancelled_booking_history, load_pending_change_requests_map
from app.schemas import (
    AuthUserResponse,
    BookingCancelRequest,
    BookingChangeRequestInfo,
    BookingChangeSubmitResponse,
    BookingCreateRequest,
    BookingCreateResponse,
    BookingItem,
    BookingListResponse,
    BookingStatus,
    BookingUpdateRequest,
    PaymentDebugResponse,
    PickupLocationItem,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "pages"))

router = APIRouter(tags=["Pemesanan & Penyewaan (F-05/F-06)"])

_BOOKING_SELECT = """
    SELECT
        b.id,
        b.booking_code,
        u.full_name AS customer_name,
        u.email AS customer_email,
        u.phone AS customer_phone,
        b.motor_id,
        (CASE WHEN m.brand != '-' AND m.brand != '' THEN (m.brand || ' ') ELSE '' END || m.model) AS motor_name,
        m.plate_number,
        m.status AS motor_status,
        m.year AS motor_year,
        m.cc AS motor_cc,
        m.transmission AS motor_transmission,
        (
            SELECT mi.image_url
            FROM motor_images mi
            WHERE mi.motor_id = m.id
            ORDER BY mi.sort_order ASC, mi.id ASC
            LIMIT 1
        ) AS motor_cover_image,
        mc.name AS category_name,
        b.pickup_location_id,
        pl.name AS pickup_location,
        pl.area AS pickup_area,
        pl.address AS pickup_address,
        point.latitude AS pickup_latitude,
        point.longitude AS pickup_longitude,
        COALESCE(point.confirmed, 0) AS pickup_confirmed,
        b.start_date,
        b.end_date,
        b.duration_days,
        b.daily_rate_snapshot,
        b.total_cost,
        b.status,
        b.notes,
        b.payment_method,
        b.payment_channel,
        b.payment_status,
        b.payment_reference,
        b.paid_at,
        COALESCE(d.status, 'Belum diajukan') AS document_status,
        b.created_at
    FROM bookings b
    INNER JOIN users u ON b.user_id = u.id
    LEFT JOIN rental_documents d ON d.customer = b.user_id
    INNER JOIN motors m ON b.motor_id = m.id
    INNER JOIN motor_categories mc ON m.category_id = mc.id
    INNER JOIN pickup_locations pl ON b.pickup_location_id = pl.id
    LEFT JOIN pickup_points point ON point.location_id = pl.id
"""


def _generate_payment_reference(payment_method: str, payment_channel: str, booking_code: str, phone: str) -> str:
    """Generate a deterministic Indonesian e-commerce style payment reference / VA number."""
    digits = "".join(ch for ch in phone if ch.isdigit())[-8:].rjust(8, "0")
    suffix = booking_code.split("-")[-1]
    if payment_method == "Transfer Bank - Virtual Account":
        ch = payment_channel.upper()
        prefix = "8801"
        if "MANDIRI" in ch:
            prefix = "8950"
        elif "BRI" in ch:
            prefix = "8881"
        elif "BNI" in ch:
            prefix = "8808"
        return f"{prefix}{digits}{suffix}"
    if payment_method == "QRIS":
        return f"QRIS-{booking_code}"
    if payment_method == "E-Wallet":
        tag = "".join(c for c in payment_channel.upper() if c.isalnum())[:8] or "EWALLET"
        return f"{tag}-{digits}-{suffix}"
    if payment_method == "Kartu Kredit/Debit":
        return f"CARD-{booking_code}"
    return f"HUB-COD-{booking_code}"


BALI_TIME = timezone(timedelta(hours=8))


def _generate_booking_code(conn) -> str:
    """Generate a unique booking code formatted like BR-YYYYMMDD-NNN."""
    prefix = f"BR-{datetime.now(BALI_TIME).strftime('%Y%m%d')}"
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM bookings WHERE booking_code LIKE ?",
        (f"{prefix}-%",),
    ).fetchone()
    seq = int(row["cnt"]) + 1
    while True:
        candidate = f"{prefix}-{seq:03d}"
        exists = conn.execute(
            """SELECT 1 FROM bookings WHERE booking_code = ?
               UNION ALL
               SELECT 1 FROM audit_logs WHERE action = 'CANCEL_AND_DELETE_BOOKING'
                 AND CASE WHEN json_valid(details)
                          THEN json_extract(details, '$.booking_code') = ?2
                          ELSE instr(details, ?2) > 0 END
               LIMIT 1""",
            (candidate, candidate),
        ).fetchone()
        if exists is None:
            return candidate
        seq += 1


def _insert_admin_notification(
    conn,
    *,
    event_type: str,
    booking_code: str,
    user_id: int,
    title: str,
    message: str,
) -> None:
    conn.execute(
        """
        INSERT INTO admin_notifications (event_type, booking_code, user_id, title, message, is_read)
        VALUES (?, ?, ?, ?, ?, 0)
        """,
        (event_type, booking_code, user_id, title, message),
    )


def _hydrate_booking_item(row_dict: dict, change_req: Optional[dict]) -> BookingItem:
    cr_info = BookingChangeRequestInfo(**change_req) if change_req else None
    can_auto_cancel = row_dict["status"] == "Menunggu" and cr_info is None
    return BookingItem(
        **row_dict,
        can_auto_cancel=can_auto_cancel,
        pending_change_request=cr_info,
    )


@router.get("/pemesanan", response_class=HTMLResponse, include_in_schema=False)
async def booking_page(
    request: Request,
    motor_id: Optional[int] = Query(default=None, ge=1),
    current_user: AuthUserResponse = Depends(require_buyer_page),
) -> HTMLResponse:
    """Render the Buyer Orders History page ('Pemesanan Saya')."""
    return templates.TemplateResponse(
        request=request,
        name="pemesanan.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "preselected_motor_id": motor_id,
            "buyer_username": current_user.full_name,
            "buyer_email": current_user.email,
            "buyer_phone": current_user.phone,
        },
    )


@router.get("/sewa", response_class=HTMLResponse, include_in_schema=False)
async def checkout_booking_page(
    request: Request,
    motor_id: Optional[int] = Query(default=None, ge=1),
    current_user: AuthUserResponse = Depends(require_buyer_page),
) -> HTMLResponse:
    """Render Step 1 of the Rental Checkout flow (form & payment method selection)."""
    return templates.TemplateResponse(
        request=request,
        name="sewa_motor.html",
        context={
            "demo_mode": DEMO_MODE,
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "preselected_motor_id": motor_id,
            "buyer_username": current_user.full_name,
            "buyer_email": current_user.email,
            "buyer_phone": current_user.phone,
        },
    )


@router.get("/sewa/pembayaran/{booking_code}", response_class=HTMLResponse, include_in_schema=False)
async def payment_step_page(
    booking_code: str,
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_page),
) -> HTMLResponse:
    """Render Step 2 of the Rental Checkout flow (payment instructions, document status, debug pay)."""
    return templates.TemplateResponse(
        request=request,
        name="sewa_pembayaran.html",
        context={
            "demo_mode": DEMO_MODE,
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "booking_code": booking_code.strip().upper(),
            "buyer_username": current_user.full_name,
            "buyer_email": current_user.email,
        },
    )


@router.get("/sewa/selesai/{booking_code}", response_class=HTMLResponse, include_in_schema=False)
async def booking_summary_page(
    booking_code: str,
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_page),
) -> HTMLResponse:
    """Render Step 3 of the Rental Checkout flow (e-commerce style order finalization & receipt)."""
    return templates.TemplateResponse(
        request=request,
        name="sewa_selesai.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "booking_code": booking_code.strip().upper(),
            "buyer_username": current_user.full_name,
            "buyer_email": current_user.email,
        },
    )


@router.get(
    "/api/v1/pickup-locations",
    response_model=list[PickupLocationItem],
    summary="Daftar Lokasi Pengambilan Motor",
    dependencies=[Depends(require_buyer_api)],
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
    summary="F-05/F-06 Daftar & Lacak Pemesanan Pembeli",
)
async def list_bookings(
    search: Optional[str] = Query(
        default=None,
        max_length=80,
        description="Cari berdasarkan kode booking, nama, atau motor",
    ),
    booking_status: Optional[BookingStatus] = Query(default=None, alias="status"),
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> BookingListResponse:
    """List bookings owned by the authenticated buyer."""
    query = _BOOKING_SELECT + " WHERE b.user_id = ?"
    params: list[str | int] = [current_user.id]

    if booking_status is not None:
        query += " AND b.status = ?"
        params.append(booking_status)

    if search is not None and search.strip():
        like = f"%{search.strip()}%"
        query += " AND (b.booking_code LIKE ? OR m.brand LIKE ? OR m.model LIKE ? OR m.plate_number LIKE ?)"
        params.extend([like, like, like, like])

    query += " ORDER BY b.created_at DESC, b.id DESC LIMIT 50"

    with get_read_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        booking_ids = [int(r["id"]) for r in rows]
        change_map = load_pending_change_requests_map(conn, booking_ids)
        cancelled_items = load_cancelled_booking_history(
            conn,
            status_filter=booking_status,
            search=search,
            user_id=current_user.id,
        )

    db_items = [_hydrate_booking_item(dict(row), change_map.get(int(row["id"]))) for row in rows]
    existing_codes = {item.booking_code for item in db_items}
    cancelled_models = [
        BookingItem(**{**c, "can_auto_cancel": False, "pending_change_request": None})
        for c in cancelled_items
        if c["booking_code"] not in existing_codes
    ]
    merged = db_items + cancelled_models
    merged.sort(key=lambda x: str(x.created_at), reverse=True)

    return BookingListResponse(items=merged[:50], total=len(merged[:50]))


@router.get(
    "/api/v1/bookings/{booking_code}",
    response_model=BookingItem,
    summary="Detail Pemesanan Berdasarkan Kode Booking",
)
async def get_booking_by_code(
    booking_code: str,
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> BookingItem:
    """Fetch a single booking record belonging to the authenticated buyer."""
    cleaned_code = booking_code.strip().upper()
    with get_read_connection() as conn:
        row = conn.execute(
            _BOOKING_SELECT + " WHERE UPPER(b.booking_code) = ? AND b.user_id = ?",
            (cleaned_code, current_user.id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")
        change_map = load_pending_change_requests_map(conn, [int(row["id"])])
    return _hydrate_booking_item(dict(row), change_map.get(int(row["id"])))


@router.post(
    "/api/v1/bookings",
    response_model=BookingCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="F-05 Buat Pemesanan & Penyewaan Baru",
)
async def create_booking(
    payload: BookingCreateRequest,
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> BookingCreateResponse:
    """Create a validated booking and emit an admin warning notification."""
    if not DEMO_MODE and (payload.payment_method != "Bayar di Tempat (COD)"
                          or payload.payment_channel != "Tunai / EDC Hub BaliRide"):
        raise HTTPException(422, "Pembayaran hanya tersedia di lokasi pengambilan.")
    client_ip = request.client.host if request.client else "unknown"
    start_str = payload.start_date.isoformat()
    end_str = payload.end_date.isoformat()
    duration_days = (payload.end_date - payload.start_date).days

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        doc = conn.execute(
            "SELECT status FROM rental_documents WHERE customer = ?", (current_user.id,)
        ).fetchone()
        if not doc or doc["status"] != "Valid":
            message = {
                "Menunggu Validasi": "Dokumen sedang diperiksa. Tunggu persetujuan admin sebelum menyewa.",
                "Ditolak": "Dokumen ditolak. Periksa catatan admin dan ajukan ulang sebelum menyewa.",
            }.get(doc["status"] if doc else None, "Ajukan dokumen dan tunggu persetujuan admin sebelum menyewa.")
            raise HTTPException(403, message)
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
                    "Jadwal bentrok dengan pesanan lain. "
                    "Silakan pilih tanggal atau unit motor lain."
                ),
            )

        if payload.start_date < datetime.now(BALI_TIME).date():
            raise HTTPException(400, "Tanggal mulai tidak boleh sebelum hari ini (WITA).")

        conn.execute(
            """
            UPDATE users
            SET full_name = ?, phone = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (payload.customer_name, payload.customer_phone, current_user.id),
        )

        daily_rate_snapshot = int(motor["daily_rate"])
        total_cost = duration_days * daily_rate_snapshot
        booking_code = _generate_booking_code(conn)
        payment_ref = _generate_payment_reference(
            payload.payment_method,
            payload.payment_channel,
            booking_code,
            payload.customer_phone,
        )

        cur_booking = conn.execute(
            """
            INSERT INTO bookings (
                booking_code, user_id, motor_id, pickup_location_id,
                start_date, end_date, duration_days, daily_rate_snapshot,
                total_cost, status, notes,
                payment_method, payment_channel, payment_status, payment_reference, document_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Menunggu', ?, ?, ?, 'Menunggu Pembayaran', ?, ?)
            """,
            (
                booking_code,
                current_user.id,
                payload.motor_id,
                payload.pickup_location_id,
                start_str,
                end_str,
                duration_days,
                daily_rate_snapshot,
                total_cost,
                payload.notes,
                payload.payment_method,
                payload.payment_channel,
                payment_ref,
                doc["status"],
            ),
        )
        booking_id = int(cur_booking.lastrowid)

        _insert_admin_notification(
            conn,
            event_type="PESANAN_BARU",
            booking_code=booking_code,
            user_id=current_user.id,
            title=f"Pesanan Baru Menunggu Konfirmasi ({booking_code})",
            message=(
                f"Pembeli {payload.customer_name} memesan {motor['brand']} {motor['model']} "
                f"({start_str} s/d {end_str}, {duration_days} hari). Menunggu konfirmasi admin."
            ),
        )

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                current_user.id,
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
        message=f"Pemesanan {booking_code} berhasil dibuat dan menunggu konfirmasi admin.",
        booking=_hydrate_booking_item(dict(created_row), None),
    )


@router.post(
    "/api/v1/bookings/{booking_code}/cancel",
    response_model=BookingItem,
    summary="F-06 Batalkan Pesanan Belum Dikonfirmasi",
)
async def cancel_booking(
    booking_code: str,
    payload: BookingCancelRequest,
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> BookingItem:
    """Cancel only unconfirmed ('Menunggu') bookings; confirmed ('Disewa') bookings cannot be auto-cancelled."""
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            _BOOKING_SELECT + " WHERE UPPER(b.booking_code) = ?",
            (cleaned_code,),
        ).fetchone()

        if row is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")

        owner_row = conn.execute(
            "SELECT user_id FROM bookings WHERE id = ?",
            (row["id"],),
        ).fetchone()
        if owner_row is None or int(owner_row["user_id"]) != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Anda tidak memiliki akses untuk membatalkan pesanan ini.",
            )

        if row["customer_email"].lower() != payload.customer_email:
            raise HTTPException(
                status_code=403,
                detail="Email tidak cocok dengan data pemesan untuk kode booking ini.",
            )

        pending_cr = conn.execute(
            """
            SELECT previous_status
            FROM booking_change_requests
            WHERE booking_id = ? AND request_status = 'Menunggu Konfirmasi'
            ORDER BY id DESC LIMIT 1
            """,
            (row["id"],),
        ).fetchone()

        if row["status"] != "Menunggu" or (
            pending_cr is not None and pending_cr["previous_status"] == "Dikonfirmasi"
        ):
            raise HTTPException(
                status_code=409,
                detail="Pesanan sudah dikonfirmasi (status unit: Disewa) dan tidak dapat dibatalkan secara otomatis.",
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

        _insert_admin_notification(
            conn,
            event_type="PEMBATALAN",
            booking_code=cleaned_code,
            user_id=current_user.id,
            title=f"Pembatalan Pesanan oleh Pembeli ({cleaned_code})",
            message=(
                f"Pembeli {row['customer_name']} membatalkan pesanan {cleaned_code} "
                f"({row['motor_name']}, {row['start_date']} s/d {row['end_date']})."
            ),
        )

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                current_user.id,
                "CANCEL_AND_DELETE_BOOKING",
                "bookings",
                str(row["id"]),
                client_ip,
                json.dumps(snapshot, ensure_ascii=False),
            ),
        )

    return BookingItem(**snapshot, can_auto_cancel=False, pending_change_request=None)


@router.put(
    "/api/v1/bookings/{booking_code}",
    response_model=BookingChangeSubmitResponse,
    summary="F-06 Ajukan Perubahan Jadwal / Pesanan (Menunggu Konfirmasi Admin)",
)
async def request_booking_change(
    booking_code: str,
    payload: BookingUpdateRequest,
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> BookingChangeSubmitResponse:
    """Submit a booking/schedule modification request requiring admin confirmation."""
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"
    start_str = payload.start_date.isoformat()
    end_str = payload.end_date.isoformat()
    duration_days = (payload.end_date - payload.start_date).days

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT id, user_id, status, payment_status FROM bookings WHERE UPPER(booking_code) = ?",
            (cleaned_code,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")
        if int(existing["user_id"]) != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Anda tidak memiliki akses untuk mengubah pesanan ini.",
            )
        if not DEMO_MODE and existing["payment_status"] == "Lunas":
            raise HTTPException(409, "Pesanan yang sudah lunas tidak dapat diubah.")
        if existing["status"] not in ("Menunggu", "Dikonfirmasi"):
            raise HTTPException(
                status_code=409,
                detail=f"Pesanan berstatus '{existing['status']}' tidak dapat diubah.",
            )

        unresolved = conn.execute(
            """
            SELECT 1
            FROM booking_change_requests
            WHERE booking_id = ? AND request_status = 'Menunggu Konfirmasi'
            """,
            (existing["id"],),
        ).fetchone()
        if unresolved is not None:
            raise HTTPException(
                status_code=409,
                detail="Perubahan pesanan sebelumnya masih menunggu konfirmasi admin.",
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
                    "Jadwal bentrok dengan pesanan lain. "
                ),
            )

        if payload.start_date < datetime.now(BALI_TIME).date():
            raise HTTPException(400, "Tanggal mulai tidak boleh sebelum hari ini (WITA).")
        daily_rate_snapshot = int(motor["daily_rate"])
        total_cost = duration_days * daily_rate_snapshot

        conn.execute(
            """
            INSERT INTO booking_change_requests (
                booking_id, requested_by_user_id, previous_status,
                requested_motor_id, requested_pickup_location_id,
                requested_start_date, requested_end_date, requested_duration_days,
                requested_daily_rate_snapshot, requested_total_cost, requested_notes,
                request_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Menunggu Konfirmasi')
            """,
            (
                existing["id"],
                current_user.id,
                existing["status"],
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

        conn.execute(
            """
            UPDATE bookings
            SET status = 'Menunggu', updated_at = datetime('now')
            WHERE id = ?
            """,
            (existing["id"],),
        )

        _insert_admin_notification(
            conn,
            event_type="UBAH_JADWAL",
            booking_code=cleaned_code,
            user_id=current_user.id,
            title=f"Permintaan Ubah Jadwal / Pesanan ({cleaned_code})",
            message=(
                f"Pembeli {current_user.full_name} mengajukan perubahan pada {cleaned_code}: "
                f"{motor['brand']} {motor['model']} ({start_str} s/d {end_str}, Rp{total_cost:,}). "
                "Menunggu konfirmasi admin."
            ),
        )

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                current_user.id,
                "REQUEST_BOOKING_CHANGE",
                "bookings",
                str(existing["id"]),
                client_ip,
                f"Permintaan perubahan {cleaned_code} ({motor['brand']} {motor['model']}, {start_str} s/d {end_str}).",
            ),
        )

        updated_row = conn.execute(
            _BOOKING_SELECT + " WHERE b.id = ?",
            (existing["id"],),
        ).fetchone()
        change_map = load_pending_change_requests_map(conn, [int(existing["id"])])

    booking_item = _hydrate_booking_item(dict(updated_row), change_map.get(int(existing["id"])))
    return BookingChangeSubmitResponse(
        message=f"Permintaan perubahan pesanan {cleaned_code} dikirim dan menunggu konfirmasi admin.",
        booking=booking_item,
    )


@router.post(
    "/api/v1/bookings/{booking_code}/debug-pay",
    response_model=PaymentDebugResponse,
    summary="Debug: Simulasikan Pembayaran Berhasil",
)
async def debug_mark_booking_paid(
    booking_code: str,
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_api),
) -> PaymentDebugResponse:
    """Debug endpoint to immediately mark a buyer's booking payment as Lunas."""
    if not DEMO_MODE:
        raise HTTPException(404, "Fitur tidak tersedia.")
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        row = conn.execute(
            "SELECT id, user_id, status, payment_status FROM bookings WHERE UPPER(booking_code) = ?",
            (cleaned_code,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")
        if int(row["user_id"]) != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Anda tidak memiliki akses untuk memproses pembayaran pesanan ini.",
            )
        if row["status"] == "Dibatalkan":
            raise HTTPException(
                status_code=409,
                detail="Pesanan yang sudah dibatalkan tidak dapat dibayar.",
            )

        conn.execute(
            """
            UPDATE bookings
            SET payment_status = 'Lunas',
                paid_at = COALESCE(paid_at, datetime('now')),
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (row["id"],),
        )

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'DEBUG_PAYMENT_SUCCESS', 'bookings', ?, ?, ?)
            """,
            (
                current_user.id,
                str(row["id"]),
                client_ip,
                f"Simulasi pembayaran berhasil (Lunas) untuk pesanan {cleaned_code}.",
            ),
        )

        updated_row = conn.execute(
            _BOOKING_SELECT + " WHERE b.id = ?",
            (row["id"],),
        ).fetchone()
        change_map = load_pending_change_requests_map(conn, [int(row["id"])])

    return PaymentDebugResponse(
        message=f"Pembayaran untuk {cleaned_code} berhasil dikonfirmasi (Lunas).",
        booking=_hydrate_booking_item(dict(updated_row), change_map.get(int(row["id"]))),
    )
