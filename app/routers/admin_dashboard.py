"""Admin Home / Dashboard routes and REST API (Feature F-10)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.config import (
    APP_NAME,
    APP_VERSION,
    DB_PATH,
    RATE_LIMIT_MAX_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
)
from app.database import get_read_connection
from app.history import load_cancelled_booking_history
from app.schemas import (
    AdminDashboardResponse,
    BookingStatus,
    DashboardKPI,
    FleetOverviewItem,
    FleetStatusSummary,
    OrderStatusSummary,
    RecentBookingItem,
    SecurityPostureSummary,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter(tags=["Admin Dashboard (F-10)"])


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
@router.get("/admin/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def admin_dashboard_page(request: Request) -> HTMLResponse:
    """Render the Admin Home / Dashboard page."""
    return templates.TemplateResponse(
        request=request,
        name="admin_dashboard.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
        },
    )


@router.get("/api/v1/health", summary="Health Check & DB Connectivity")
async def health_check() -> dict[str, str]:
    """Verify API and local SQLite database availability."""
    with get_read_connection() as conn:
        conn.execute("SELECT 1").fetchone()
    return {"status": "healthy", "database": "connected", "version": APP_VERSION}


@router.get(
    "/api/v1/admin/dashboard",
    response_model=AdminDashboardResponse,
    summary="Ringkasan Dashboard Admin (F-10)",
)
async def get_admin_dashboard_data(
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
    """Return KPIs, order summaries, fleet status, and security posture using a read-only SQLite connection."""
    with get_read_connection() as conn:
        # 1. Order counts by status (parameter-free aggregate)
        status_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM bookings GROUP BY status"
        ).fetchall()
        order_counts = {row["status"]: row["cnt"] for row in status_rows}
        cancelled_history_all = load_cancelled_booking_history(conn, limit=200)
        orders_by_status = OrderStatusSummary(
            Menunggu=order_counts.get("Menunggu", 0),
            Dikonfirmasi=order_counts.get("Dikonfirmasi", 0),
            Berjalan=order_counts.get("Berjalan", 0),
            Selesai=order_counts.get("Selesai", 0),
            Dibatalkan=order_counts.get("Dibatalkan", 0) + len(cancelled_history_all),
        )

        # 2. Revenue & total orders (excluding Dibatalkan)
        rev_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(CASE WHEN status != 'Dibatalkan' THEN total_cost ELSE 0 END), 0) AS total_revenue
            FROM bookings
            """
        ).fetchone()

        # 3. Active customers count
        cust_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = ? AND is_active = 1",
            ("customer",),
        ).fetchone()

        # 4. Fleet summary by status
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

        # 5. Recent bookings with strict parameterized filtering (SQLi-safe)
        query = """
            SELECT
                b.id,
                b.booking_code,
                u.full_name AS customer_name,
                u.phone AS customer_phone,
                (m.brand || ' ' || m.model) AS motor_name,
                m.plate_number,
                pl.name AS pickup_location,
                b.start_date,
                b.end_date,
                b.duration_days,
                b.total_cost,
                b.status
            FROM bookings b
            INNER JOIN users u ON b.user_id = u.id
            INNER JOIN motors m ON b.motor_id = m.id
            INNER JOIN pickup_locations pl ON b.pickup_location_id = pl.id
            WHERE 1 = 1
        """
        params: list[str] = []

        if status is not None:
            query += " AND b.status = ?"
            params.append(status)

        if search is not None and search.strip():
            like_term = f"%{search.strip()}%"
            query += " AND (b.booking_code LIKE ? OR u.full_name LIKE ? OR m.model LIKE ? OR m.brand LIKE ?)"
            params.extend([like_term, like_term, like_term, like_term])

        query += " ORDER BY b.created_at DESC, b.id DESC LIMIT 20"
        booking_rows = conn.execute(query, params).fetchall()

        cancelled_filtered = load_cancelled_booking_history(
            conn,
            status_filter=status,
            search=search,
            limit=20,
        )
        db_items = [dict(row) for row in booking_rows]
        existing_codes = {item["booking_code"] for item in db_items}
        merged_recent = db_items + [
            {
                "id": int(c.get("id", 0)),
                "booking_code": c["booking_code"],
                "customer_name": c["customer_name"],
                "customer_phone": c["customer_phone"],
                "motor_name": c["motor_name"],
                "plate_number": c["plate_number"],
                "pickup_location": c["pickup_location"],
                "start_date": c["start_date"],
                "end_date": c["end_date"],
                "duration_days": int(c["duration_days"]),
                "total_cost": int(c["total_cost"]),
                "status": "Dibatalkan",
                "created_at": str(c.get("created_at", "")),
            }
            for c in cancelled_filtered
            if c["booking_code"] not in existing_codes
        ]
        merged_recent.sort(key=lambda x: str(x.get("created_at", "")), reverse=True)
        recent_bookings = [RecentBookingItem(**item) for item in merged_recent[:20]]

        # 6. Fleet overview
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

        # 7. DB & Security posture metadata
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        fk_enabled = bool(conn.execute("PRAGMA foreign_keys;").fetchone()[0])
        audit_count = conn.execute("SELECT COUNT(*) AS cnt FROM audit_logs").fetchone()["cnt"]

        kpi = DashboardKPI(
            total_orders=rev_row["total_orders"] + len(cancelled_history_all),
            active_orders=orders_by_status.Berjalan + orders_by_status.Dikonfirmasi,
            pending_orders=orders_by_status.Menunggu,
            total_revenue_idr=rev_row["total_revenue"],
            total_customers=cust_row["cnt"],
            orders_by_status=orders_by_status,
            fleet_by_status=fleet_by_status,
        )

        security_posture = SecurityPostureSummary(
            db_engine="SQLite 3 (3NF + Parameterized Queries)",
            db_location=f"data/{DB_PATH.name}",
            journal_mode=str(journal_mode).upper(),
            foreign_keys_enabled=fk_enabled,
            read_only_dashboard_queries=True,
            password_hashing="scrypt (N=16384, salt=16B)",
            rate_limit_rule=f"{RATE_LIMIT_MAX_REQUESTS} req / {RATE_LIMIT_WINDOW_SECONDS}s",
            recent_audit_events=audit_count,
        )

        return AdminDashboardResponse(
            kpi=kpi,
            recent_bookings=recent_bookings,
            fleet_overview=fleet_overview,
            security_posture=security_posture,
            gantt_phase_info={
                "active_phase": "3.0 Pengembangan Fitur Aplikasi",
                "current_scope": "Admin Home / Dashboard (F-10) & Skema DB 3NF (3.3.2)",
                "next_modules": "Autentikasi & RBAC (3.3.1), Manajemen Motor (3.2.1), Manajemen Pesanan (3.2.2)",
            },
        )


@router.get("/api/v1/admin/audit-logs", summary="Log Audit Keamanan Terbaru")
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
