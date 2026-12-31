"""Admin Home / Dashboard routes and REST API (Feature F-10 — admin only)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import (
    get_current_user_optional,
    home_route_for_role,
    require_admin_api,
    require_admin_page,
)
from app.config import (
    APP_NAME,
    APP_VERSION,
    DB_PATH,
    RATE_LIMIT_MAX_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
)
from app.database import get_read_connection, get_write_connection
from app.history import load_cancelled_booking_history, load_pending_change_requests_map
from app.schemas import (
    AdminBookingActionResponse,
    AdminDashboardResponse,
    AdminNotificationItem,
    AuthUserResponse,
    BookingChangeRequestInfo,
    BookingStatus,
    DashboardKPI,
    FleetOverviewItem,
    FleetStatusSummary,
    OrderStatusSummary,
    RecentBookingItem,
    SecurityPostureSummary,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "pages"))

router = APIRouter(tags=["Admin Dashboard (F-10)"])


@router.get("/", include_in_schema=False)
async def root_redirect(request: Request) -> RedirectResponse:
    """Redirect visitors to login or their role-specific home page."""
    user = get_current_user_optional(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=303)
    return RedirectResponse(url=home_route_for_role(user.role), status_code=303)


@router.get("/admin/pesanan", response_class=HTMLResponse, include_in_schema=False)
@router.get("/admin/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def admin_dashboard_page(
    request: Request,
    current_user: AuthUserResponse = Depends(require_admin_page),
) -> HTMLResponse:
    """Render the Admin Home / Dashboard page (admin only)."""
    return templates.TemplateResponse(
        request=request,
        name="admin_dashboard.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "orders_page": request.url.path == "/admin/pesanan",
            "admin_name": current_user.full_name,
            "admin_email": current_user.email,
        },
    )


@router.get("/api/v1/health", summary="Health Check & DB Connectivity")
async def health_check() -> dict[str, str]:
    """Verify API and local SQLite database availability."""
    with get_read_connection() as conn:
        conn.execute("SELECT 1").fetchone()
    return {"status": "healthy", "database": "connected", "version": APP_VERSION}


_ADMIN_BOOKINGS = """
    SELECT
        b.id,
        b.booking_code,
        u.full_name AS customer_name,
        u.phone AS customer_phone,
        d.id AS document_id,
        COALESCE(d.status, 'Belum diajukan') AS account_document_status,
        b.payment_status, b.payment_method, b.payment_channel, b.notes,
        b.paid_at, b.daily_rate_snapshot, pl.address AS pickup_address,
        b.user_id, p.version AS avatar,
        (SELECT mi.image_url FROM motor_images mi WHERE mi.motor_id=m.id
         ORDER BY mi.sort_order, mi.id LIMIT 1) AS motor_cover_image,
        (m.brand || ' ' || m.model) AS motor_name,
        m.plate_number,
        m.status AS motor_status,
        pl.name AS pickup_location,
        b.start_date,
        b.end_date,
        b.duration_days,
        b.total_cost,
        b.status,
        b.created_at
    FROM bookings b
    INNER JOIN users u ON b.user_id = u.id
    LEFT JOIN profile_photos p ON p.user_id=u.id
    LEFT JOIN rental_documents d ON d.customer = b.user_id
    INNER JOIN motors m ON b.motor_id = m.id
    INNER JOIN pickup_locations pl ON b.pickup_location_id = pl.id
    WHERE 1 = 1
"""


@router.get("/api/v1/admin/action-queue", dependencies=[Depends(require_admin_api)])
def action_queue() -> list[RecentBookingItem]:
    """Open decisions and paid handovers due by today in Bali, across all reporting periods."""
    with get_read_connection() as conn:
        conn.execute("BEGIN")
        rows = conn.execute(_ADMIN_BOOKINGS + """
            AND (b.status = 'Menunggu' OR
                 (b.status = 'Dikonfirmasi' AND b.payment_status = 'Lunas'
                  AND b.start_date <= date('now', '+8 hours')))
            ORDER BY b.start_date, b.created_at, b.id
        """).fetchall()
        changes = load_pending_change_requests_map(conn, [row["id"] for row in rows])
        return [RecentBookingItem(**dict(row), pending_change_request=changes.get(row["id"]))
                for row in rows]


DashboardPeriod = Literal["all", "24h", "7d", "30d", "365d"]
PERIOD_OFFSETS = {"24h": "-24 hours", "7d": "-7 days", "30d": "-30 days", "365d": "-365 days"}


@router.get(
    "/api/v1/admin/orders",
    summary="F-09 Pesanan dan ringkasan dashboard",
    dependencies=[Depends(require_admin_api)],
)
@router.get(
    "/api/v1/admin/dashboard",
    response_model=AdminDashboardResponse,
    summary="Ringkasan Dashboard Admin & Notifikasi (F-10)",
    dependencies=[Depends(require_admin_api)],
)
async def get_admin_dashboard_data(
    request: Request,
    period: DashboardPeriod = "all",
    notification_period: DashboardPeriod = "all",
    notification_state: Literal["all", "read", "unread"] = "all",
    notification_type: Literal["all", "PESANAN_BARU", "PEMBATALAN", "UBAH_JADWAL"] = "all",
    notification_page: int | None = Query(None, ge=1),
    status: Optional[BookingStatus] = Query(
        default=None,
        description="Filter pesanan berdasarkan status (Menunggu, Dikonfirmasi, Berjalan, Selesai, Dibatalkan)",
    ),
    search: Optional[str] = Query(
        default=None,
        max_length=60,
        description="Cari berdasarkan kode booking, nama pelanggan, atau model motor",
    ),
) -> AdminDashboardResponse:
    """Return KPIs, order summaries, fleet status, notifications, and security posture."""
    with get_read_connection() as conn:
        modifier = PERIOD_OFFSETS.get(period)
        window = conn.execute("SELECT datetime('now', ?), datetime('now')", (modifier,)).fetchone()
        bounds = (window[0], window[1]) if modifier else ("0001-01-01", "9999-12-31 23:59:59")
        status_rows = conn.execute("""
            SELECT status, COUNT(*) AS cnt, SUM(total_cost) AS revenue
            FROM bookings WHERE created_at BETWEEN ? AND ? GROUP BY status
        """, bounds).fetchall()
        order_counts = {row["status"]: row["cnt"] for row in status_rows}
        # Deleted bookings retain their original creation time in the cancellation snapshot.
        cancelled_count = conn.execute("""
            SELECT COUNT(*) FROM audit_logs WHERE action = 'CANCEL_AND_DELETE_BOOKING'
            AND COALESCE(CASE WHEN json_valid(details) THEN json_extract(details, '$.created_at') END,
                         created_at) BETWEEN ? AND ?
        """, bounds).fetchone()[0]
        orders_by_status = OrderStatusSummary(
            Menunggu=order_counts.get("Menunggu", 0),
            Dikonfirmasi=order_counts.get("Dikonfirmasi", 0),
            Berjalan=order_counts.get("Berjalan", 0),
            Selesai=order_counts.get("Selesai", 0),
            Dibatalkan=order_counts.get("Dibatalkan", 0) + cancelled_count,
        )

        cust_row = conn.execute("""
            SELECT COUNT(*) AS cnt FROM users WHERE role='customer' AND is_active=1
            AND created_at BETWEEN ? AND ?
        """, bounds).fetchone()

        fleet_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM motors GROUP BY status"
        ).fetchall()
        fleet_counts = {row["status"]: row["cnt"] for row in fleet_rows}
        total_units = sum(fleet_counts.values())
        fleet_by_status = FleetStatusSummary(
            Tersedia=fleet_counts.get("Tersedia", 0),
            Disewa=fleet_counts.get("Disewa", 0),
            Perawatan=fleet_counts.get("Perawatan", 0),
            total_units=total_units,
        )

        all_orders = request.url.path == "/api/v1/admin/orders"
        query = _ADMIN_BOOKINGS
        running = []
        if not all_orders:
            running = [RecentBookingItem(**dict(row)) for row in conn.execute(
                query + " AND b.status='Berjalan' ORDER BY b.end_date, b.id"
            )]
        params: list[str] = []

        if status is not None:
            query += " AND b.status = ?"
            params.append(status)

        if search is not None and search.strip():
            like_term = f"%{search.strip()}%"
            query += " AND (b.booking_code LIKE ? OR u.full_name LIKE ? OR m.model LIKE ? OR m.brand LIKE ?)"
            params.extend([like_term, like_term, like_term, like_term])

        query += " ORDER BY b.created_at DESC, b.id DESC"
        if not all_orders:
            query += " LIMIT 20"
        booking_rows = conn.execute(query, params).fetchall()
        change_map = load_pending_change_requests_map(conn, [int(r["id"]) for r in booking_rows])

        cancelled_filtered = load_cancelled_booking_history(
            conn,
            status_filter=status,
            search=search,
            limit=None if all_orders else 20,
        )
        db_items = []
        for row in booking_rows:
            item = dict(row)
            cr = change_map.get(int(row["id"]))
            item["pending_change_request"] = BookingChangeRequestInfo(**cr) if cr else None
            db_items.append(item)

        existing_codes = {item["booking_code"] for item in db_items}
        merged_recent = db_items + [
            {
                "id": int(c.get("id", 0)),
                "booking_code": c["booking_code"],
                "customer_name": c["customer_name"],
                "customer_phone": c["customer_phone"],
                "motor_name": c["motor_name"],
                "plate_number": c["plate_number"],
                "motor_status": None,
                **{key: c.get(key) for key in ("payment_method", "payment_channel", "payment_status",
                                              "motor_cover_image", "notes", "paid_at",
                                              "daily_rate_snapshot", "pickup_address")},
                "pickup_location": c["pickup_location"],
                "start_date": c["start_date"],
                "end_date": c["end_date"],
                "duration_days": int(c["duration_days"]),
                "total_cost": int(c["total_cost"]),
                "status": "Dibatalkan",
                "created_at": str(c.get("created_at", "")),
                "pending_change_request": None,
            }
            for c in cancelled_filtered
            if c["booking_code"] not in existing_codes
        ]
        merged_recent.sort(key=lambda x: str(x.get("created_at", "")), reverse=True)
        recent_bookings = [RecentBookingItem(**item) for item in (merged_recent if all_orders else merged_recent[:20])]

        motor_rows = conn.execute(
            """
            SELECT
                m.id,
                m.plate_number,
                m.brand,
                m.model,
                mc.name AS category_name,
                m.daily_rate,
                m.status
            FROM motors m
            INNER JOIN motor_categories mc ON m.category_id = mc.id
            ORDER BY m.status ASC, m.brand ASC, m.model ASC
            """
        ).fetchall()
        fleet_overview = [FleetOverviewItem(**dict(row)) for row in motor_rows]

        conditions = ["1=1"]
        filters = []
        if notification_period != "all":
            conditions.append("created_at BETWEEN datetime('now', ?) AND datetime('now')")
            filters.append(PERIOD_OFFSETS[notification_period])
        if notification_state != "all":
            conditions.append("is_read = ?")
            filters.append(int(notification_state == "read"))
        if notification_type != "all":
            conditions.append("event_type = ?")
            filters.append(notification_type)
        source = " FROM admin_notifications WHERE " + " AND ".join(conditions)
        notification_count = conn.execute("SELECT COUNT(*)" + source, filters).fetchone()[0]
        page_size = 3 if notification_page else 25
        pages = max(1, (notification_count + page_size - 1) // page_size)
        page = min(notification_page or 1, pages)
        notif_rows = conn.execute(
            "SELECT id, event_type, booking_code, title, message, is_read, created_at" + source
            + " ORDER BY is_read ASC, created_at DESC, id DESC LIMIT ? OFFSET ?",
            [*filters, page_size, (page - 1) * page_size],
        ).fetchall()
        unread_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM admin_notifications WHERE is_read = 0"
        ).fetchone()["cnt"]
        notifications = [
            AdminNotificationItem(
                id=int(n["id"]),
                event_type=n["event_type"],
                booking_code=n["booking_code"],
                title=n["title"],
                message=n["message"],
                is_read=bool(n["is_read"]),
                created_at=n["created_at"],
            )
            for n in notif_rows
        ]

        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        fk_enabled = bool(conn.execute("PRAGMA foreign_keys;").fetchone()[0])
        audit_count = conn.execute("SELECT COUNT(*) AS cnt FROM audit_logs").fetchone()["cnt"]

        kpi = DashboardKPI(
            total_orders=sum(order_counts.values()) + cancelled_count,
            active_orders=orders_by_status.Berjalan + orders_by_status.Dikonfirmasi,
            pending_orders=orders_by_status.Menunggu,
            total_revenue_idr=sum(r["revenue"] for r in status_rows if r["status"] != "Dibatalkan"),
            total_customers=cust_row["cnt"],
            orders_by_status=orders_by_status,
            fleet_by_status=fleet_by_status,
        )

        security_posture = SecurityPostureSummary(
            db_engine="SQLite 3 (3NF + Parameterized Queries)",
            db_location=f"database/{DB_PATH.name}",
            journal_mode=str(journal_mode).upper(),
            foreign_keys_enabled=fk_enabled,
            read_only_dashboard_queries=True,
            password_hashing="scrypt (N=16384, salt=16B)",
            rate_limit_rule=f"{RATE_LIMIT_MAX_REQUESTS} req / {RATE_LIMIT_WINDOW_SECONDS}s",
            recent_audit_events=audit_count,
        )

        return AdminDashboardResponse(
            kpi=kpi,
            running_bookings=running,
            recent_bookings=recent_bookings,
            fleet_overview=fleet_overview,
            security_posture=security_posture,
            notifications=notifications,
            notification_page=page,
            notification_pages=pages,
            notification_count=notification_count,
            unread_notification_count=int(unread_count),
            gantt_phase_info={
                "active_phase": "3.0 Pengembangan Fitur Aplikasi",
                "current_scope": "Admin Dashboard + RBAC Login + Notifikasi & Konfirmasi Sewa",
                "next_modules": "Manajemen Motor (3.2.1), Manajemen Pesanan Lanjutan (3.2.2)",
            },
        )


@router.post(
    "/api/v1/admin/notifications/{notif_id}/read",
    summary="Tandai Satu Notifikasi Sudah Dibaca",
)
async def mark_notification_read(
    notif_id: int,
    _admin: AuthUserResponse = Depends(require_admin_api),
) -> dict[str, str]:
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "UPDATE admin_notifications SET is_read = 1 WHERE id = ?",
            (notif_id,),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Notifikasi tidak ditemukan.")
    return {"message": "Notifikasi ditandai sudah dibaca."}


@router.post(
    "/api/v1/admin/notifications/read-all",
    summary="Tandai Semua Notifikasi Sudah Dibaca",
)
async def mark_all_notifications_read(
    _admin: AuthUserResponse = Depends(require_admin_api),
) -> dict[str, str]:
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE admin_notifications SET is_read = 1 WHERE is_read = 0")
    return {"message": "Semua notifikasi telah ditandai sudah dibaca."}


@router.post(
    "/api/v1/admin/bookings/{booking_code}/confirm",
    response_model=AdminBookingActionResponse,
    summary="Konfirmasi Pesanan Pembeli (Status Unit -> Disewa)",
)
async def confirm_booking(
    booking_code: str,
    request: Request,
    admin_user: AuthUserResponse = Depends(require_admin_api),
) -> AdminBookingActionResponse:
    """Confirm a pending booking, lock motor status to 'Disewa', and mark notifications read."""
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT b.id, b.booking_code, b.motor_id, b.status, m.status AS motor_status
            FROM bookings b
            INNER JOIN motors m ON b.motor_id = m.id
            WHERE UPPER(b.booking_code) = ?
            """,
            (cleaned_code,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")

        pending_cr = conn.execute(
            """
            SELECT 1 FROM booking_change_requests
            WHERE booking_id = ? AND request_status = 'Menunggu Konfirmasi'
            """,
            (row["id"],),
        ).fetchone()
        if pending_cr is not None:
            raise HTTPException(
                status_code=409,
                detail="Pesanan memiliki permintaan perubahan jadwal. Gunakan aksi Setujui atau Tolak Perubahan.",
            )

        if row["status"] != "Menunggu":
            raise HTTPException(
                status_code=409,
                detail=f"Hanya pesanan berstatus 'Menunggu' yang dapat dikonfirmasi (saat ini: '{row['status']}').",
            )
        if row["motor_status"] == "Perawatan":
            raise HTTPException(
                status_code=409,
                detail="Unit motor sedang dalam perawatan dan tidak dapat disewakan.",
            )

        conn.execute(
            "UPDATE bookings SET status = 'Dikonfirmasi', updated_at = datetime('now') WHERE id = ?",
            (row["id"],),
        )
        conn.execute(
            "UPDATE motors SET status = 'Disewa', updated_at = datetime('now') WHERE id = ?",
            (row["motor_id"],),
        )
        conn.execute(
            "UPDATE admin_notifications SET is_read = 1 WHERE booking_code = ? AND event_type = 'PESANAN_BARU'",
            (cleaned_code,),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'CONFIRM_BOOKING', 'bookings', ?, ?, ?)
            """,
            (
                admin_user.id,
                str(row["id"]),
                client_ip,
                f"Admin mengonfirmasi pesanan {cleaned_code}; status unit motor berubah menjadi Disewa.",
            ),
        )

    return AdminBookingActionResponse(
        message=f"Pesanan {cleaned_code} dikonfirmasi. Status unit berubah menjadi Disewa.",
        booking_code=cleaned_code,
        booking_status="Dikonfirmasi",
        motor_status="Disewa",
    )


@router.post(
    "/api/v1/admin/bookings/{booking_code}/reject",
    response_model=AdminBookingActionResponse,
    summary="Tolak Pesanan Menunggu",
)
async def reject_booking(
    booking_code: str,
    request: Request,
    admin_user: AuthUserResponse = Depends(require_admin_api),
) -> AdminBookingActionResponse:
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT b.id, b.motor_id, b.status, m.status AS motor_status
            FROM bookings b
            INNER JOIN motors m ON b.motor_id = m.id
            WHERE UPPER(b.booking_code) = ?
            """,
            (cleaned_code,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")
        if row["status"] != "Menunggu":
            raise HTTPException(
                status_code=409,
                detail="Hanya pesanan berstatus 'Menunggu' yang dapat ditolak.",
            )

        if conn.execute(
            """SELECT 1 FROM booking_change_requests
               WHERE booking_id = ? AND request_status = 'Menunggu Konfirmasi'""",
            (row["id"],),
        ).fetchone():
            raise HTTPException(409, "Selesaikan permintaan perubahan jadwal terlebih dahulu.")
        conn.execute(
            "UPDATE bookings SET status = 'Dibatalkan', updated_at = datetime('now') WHERE id = ?",
            (row["id"],),
        )
        conn.execute(
            "UPDATE admin_notifications SET is_read = 1 WHERE booking_code = ?",
            (cleaned_code,),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'REJECT_BOOKING', 'bookings', ?, ?, ?)
            """,
            (admin_user.id, str(row["id"]), client_ip, f"Admin menolak pesanan {cleaned_code}."),
        )
        motor_status = row["motor_status"]

    return AdminBookingActionResponse(
        message=f"Pesanan {cleaned_code} ditolak.",
        booking_code=cleaned_code,
        booking_status="Dibatalkan",
        motor_status=motor_status,
    )


@router.post("/api/v1/admin/bookings/{booking_code}/payment")
def record_payment(booking_code: str, request: Request, total: int = Query(ge=1, le=2**63 - 1),
                   admin=Depends(require_admin_api)):
    """Record a verified in-person payment once, for the amount shown to the admin."""
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("""
            UPDATE bookings SET payment_status='Lunas', paid_at=datetime('now'), updated_at=datetime('now')
            WHERE booking_code=? AND status='Dikonfirmasi' AND payment_status='Menunggu Pembayaran'
              AND payment_method='Bayar di Tempat (COD)' AND total_cost=?
              AND NOT EXISTS (SELECT 1 FROM booking_change_requests
                              WHERE booking_id=bookings.id AND request_status='Menunggu Konfirmasi')
            RETURNING id
        """, (booking_code.strip().upper(), total)).fetchone()
        if not row:
            raise HTTPException(409, "Periksa kembali status pesanan dan jumlah pembayaran.")
        conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address,details)
                        VALUES (?, 'PAYMENT_RECEIVED', 'bookings', ?, ?, ?)""",
                     (admin.id, str(row["id"]), request.client.host if request.client else "unknown",
                      f"Pembayaran di lokasi Rp{total}"))
    return {"message": "Pembayaran di lokasi tercatat lunas."}


@router.post("/api/v1/admin/bookings/{booking_code}/start")
async def start_booking(
    booking_code: str,
    request: Request,
    admin_user: AuthUserResponse = Depends(require_admin_api),
) -> AdminBookingActionResponse:
    code = booking_code.strip().upper()
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, motor_id, status, payment_status FROM bookings WHERE booking_code = ?", (code,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Kode booking tidak ditemukan.")
        if row["status"] != "Dikonfirmasi":
            raise HTTPException(409, "Pesanan harus dikonfirmasi sebelum serah terima.")
        if row["payment_status"] != "Lunas":
            raise HTTPException(409, "Pembayaran harus lunas sebelum sewa dimulai.")
        updated = conn.execute(
            """UPDATE motors SET status = 'Disewa', updated_at = datetime('now')
               WHERE id = ? AND status != 'Perawatan' AND NOT EXISTS (
                 SELECT 1 FROM bookings WHERE motor_id = motors.id AND status = 'Berjalan'
               )""", (row["motor_id"],)
        )
        if not updated.rowcount:
            raise HTTPException(409, "Motor masih digunakan atau dalam perawatan.")
        conn.execute(
            "UPDATE bookings SET status = 'Berjalan', updated_at = datetime('now') WHERE id = ?",
            (row["id"],),
        )
        conn.execute(
            """INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
               VALUES (?, 'START_RENTAL', 'bookings', ?, ?, ?)""",
            (admin_user.id, str(row["id"]), request.client.host if request.client else "unknown", code),
        )
    return AdminBookingActionResponse(
        message="Serah terima tercatat.", booking_code=code,
        booking_status="Berjalan", motor_status="Disewa",
    )


@router.post(
    "/api/v1/admin/bookings/{booking_code}/complete",
    response_model=AdminBookingActionResponse,
    summary="Selesaikan Penyewaan (Kembalikan Unit ke Tersedia)",
)
async def complete_booking(
    booking_code: str,
    request: Request,
    admin_user: AuthUserResponse = Depends(require_admin_api),
) -> AdminBookingActionResponse:
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT b.id, b.motor_id, b.status, m.status AS motor_status
            FROM bookings b
            INNER JOIN motors m ON b.motor_id = m.id
            WHERE UPPER(b.booking_code) = ?
            """,
            (cleaned_code,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")
        if row["status"] != "Berjalan":
            raise HTTPException(
                status_code=409,
                detail="Hanya penyewaan berstatus 'Berjalan' yang dapat diselesaikan.",
            )

        conn.execute(
            "UPDATE bookings SET status = 'Selesai', updated_at = datetime('now') WHERE id = ?",
            (row["id"],),
        )
        other_active = conn.execute(
            """
            SELECT 1 FROM bookings
            WHERE motor_id = ? AND id != ? AND status IN ('Dikonfirmasi', 'Berjalan')
            LIMIT 1
            """,
            (row["motor_id"], row["id"]),
        ).fetchone()

        new_motor_status = row["motor_status"]
        if other_active is None and row["motor_status"] != "Perawatan":
            conn.execute(
                "UPDATE motors SET status = 'Tersedia', updated_at = datetime('now') WHERE id = ?",
                (row["motor_id"],),
            )
            new_motor_status = "Tersedia"

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'COMPLETE_RENTAL', 'bookings', ?, ?, ?)
            """,
            (admin_user.id, str(row["id"]), client_ip, f"Penyewaan {cleaned_code} selesai."),
        )

    return AdminBookingActionResponse(
        message=f"Penyewaan {cleaned_code} selesai.",
        booking_code=cleaned_code,
        booking_status="Selesai",
        motor_status=new_motor_status,
    )


@router.post(
    "/api/v1/admin/bookings/{booking_code}/change-request/approve",
    response_model=AdminBookingActionResponse,
    summary="Setujui Permintaan Perubahan Jadwal / Pesanan",
)
async def approve_change_request(
    booking_code: str,
    request: Request,
    admin_user: AuthUserResponse = Depends(require_admin_api),
) -> AdminBookingActionResponse:
    """Approve a pending change request, apply new schedule/unit, and set motor to Disewa."""
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        booking = conn.execute(
            "SELECT id, motor_id FROM bookings WHERE UPPER(booking_code) = ?",
            (cleaned_code,),
        ).fetchone()
        if booking is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")

        cr = conn.execute(
            """
            SELECT *
            FROM booking_change_requests
            WHERE booking_id = ? AND request_status = 'Menunggu Konfirmasi'
            ORDER BY id DESC LIMIT 1
            """,
            (booking["id"],),
        ).fetchone()
        if cr is None:
            raise HTTPException(status_code=404, detail="Tidak ada permintaan perubahan yang menunggu konfirmasi.")

        target_motor = conn.execute(
            "SELECT id, status FROM motors WHERE id = ?",
            (cr["requested_motor_id"],),
        ).fetchone()
        if target_motor is None or target_motor["status"] == "Perawatan":
            raise HTTPException(status_code=409, detail="Unit motor tujuan sedang tidak tersedia / perawatan.")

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
            (
                cr["requested_motor_id"],
                booking["id"],
                cr["requested_end_date"],
                cr["requested_start_date"],
            ),
        ).fetchone()
        if conflict is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Jadwal baru bentrok dengan {conflict['booking_code']} ({conflict['start_date']} s/d {conflict['end_date']}).",
            )

        old_motor_id = int(booking["motor_id"])
        new_motor_id = int(cr["requested_motor_id"])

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
                status = 'Dikonfirmasi',
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                new_motor_id,
                cr["requested_pickup_location_id"],
                cr["requested_start_date"],
                cr["requested_end_date"],
                cr["requested_duration_days"],
                cr["requested_daily_rate_snapshot"],
                cr["requested_total_cost"],
                cr["requested_notes"],
                booking["id"],
            ),
        )

        conn.execute(
            "UPDATE motors SET status = 'Disewa', updated_at = datetime('now') WHERE id = ?",
            (new_motor_id,),
        )

        if old_motor_id != new_motor_id:
            other_active = conn.execute(
                """
                SELECT 1 FROM bookings
                WHERE motor_id = ? AND status IN ('Dikonfirmasi', 'Berjalan')
                LIMIT 1
                """,
                (old_motor_id,),
            ).fetchone()
            if other_active is None:
                conn.execute(
                    """
                    UPDATE motors
                    SET status = CASE WHEN status = 'Perawatan' THEN 'Perawatan' ELSE 'Tersedia' END,
                        updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (old_motor_id,),
                )

        conn.execute(
            """
            UPDATE booking_change_requests
            SET request_status = 'Disetujui', resolved_at = datetime('now')
            WHERE id = ?
            """,
            (cr["id"],),
        )
        conn.execute(
            "UPDATE admin_notifications SET is_read = 1 WHERE booking_code = ? AND event_type = 'UBAH_JADWAL'",
            (cleaned_code,),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'APPROVE_BOOKING_CHANGE', 'bookings', ?, ?, ?)
            """,
            (
                admin_user.id,
                str(booking["id"]),
                client_ip,
                f"Admin menyetujui perubahan pesanan {cleaned_code}; unit motor status Disewa.",
            ),
        )

    return AdminBookingActionResponse(
        message=f"Perubahan jadwal pesanan {cleaned_code} disetujui. Status unit menjadi Disewa.",
        booking_code=cleaned_code,
        booking_status="Dikonfirmasi",
        motor_status="Disewa",
    )


@router.post(
    "/api/v1/admin/bookings/{booking_code}/change-request/reject",
    response_model=AdminBookingActionResponse,
    summary="Tolak Permintaan Perubahan Jadwal / Pesanan",
)
async def reject_change_request(
    booking_code: str,
    request: Request,
    admin_user: AuthUserResponse = Depends(require_admin_api),
) -> AdminBookingActionResponse:
    """Reject a pending change request and restore the booking's previous status."""
    cleaned_code = booking_code.strip().upper()
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        booking = conn.execute(
            """
            SELECT b.id, m.status AS motor_status
            FROM bookings b
            INNER JOIN motors m ON b.motor_id = m.id
            WHERE UPPER(b.booking_code) = ?
            """,
            (cleaned_code,),
        ).fetchone()
        if booking is None:
            raise HTTPException(status_code=404, detail="Kode booking tidak ditemukan.")

        cr = conn.execute(
            """
            SELECT id, previous_status
            FROM booking_change_requests
            WHERE booking_id = ? AND request_status = 'Menunggu Konfirmasi'
            ORDER BY id DESC LIMIT 1
            """,
            (booking["id"],),
        ).fetchone()
        if cr is None:
            raise HTTPException(status_code=404, detail="Tidak ada permintaan perubahan yang menunggu konfirmasi.")

        restored_status = cr["previous_status"]
        conn.execute(
            "UPDATE bookings SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (restored_status, booking["id"]),
        )
        conn.execute(
            """
            UPDATE booking_change_requests
            SET request_status = 'Ditolak', resolved_at = datetime('now')
            WHERE id = ?
            """,
            (cr["id"],),
        )
        conn.execute(
            "UPDATE admin_notifications SET is_read = 1 WHERE booking_code = ? AND event_type = 'UBAH_JADWAL'",
            (cleaned_code,),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'REJECT_BOOKING_CHANGE', 'bookings', ?, ?, ?)
            """,
            (
                admin_user.id,
                str(booking["id"]),
                client_ip,
                f"Admin menolak perubahan pesanan {cleaned_code}; status dikembalikan ke {restored_status}.",
            ),
        )
        motor_status = booking["motor_status"]

    return AdminBookingActionResponse(
        message=f"Perubahan jadwal pesanan {cleaned_code} ditolak. Status dikembalikan ke {restored_status}.",
        booking_code=cleaned_code,
        booking_status=restored_status,
        motor_status=motor_status,
    )


@router.get(
    "/api/v1/admin/audit-logs",
    summary="Log Audit Keamanan Terbaru",
    dependencies=[Depends(require_admin_api)],
)
async def get_recent_audit_logs() -> dict[str, list[dict]]:
    """Return latest security audit log entries from the local SQLite database."""
    with get_read_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, action, target_table, target_id, ip_address, details, created_at
            FROM audit_logs
            ORDER BY id DESC
            LIMIT 15
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows]}
