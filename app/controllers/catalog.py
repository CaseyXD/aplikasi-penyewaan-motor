"""Motor catalog, search, and availability endpoints (Feature 11 / F-01 & F-02)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.auth import require_buyer_api, require_buyer_page
from app.config import APP_NAME, APP_VERSION
from app.database import get_read_connection
from app.schemas import (
    AuthUserResponse,
    MotorBookedRange,
    MotorCatalogItem,
    MotorCatalogResponse,
    MotorCategoryItem,
    MotorDetailResponse,
    MotorFilterOptionsResponse,
    MotorStatus,
    TransmissionType,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "pages"))

router = APIRouter(tags=["Katalog & Pencarian Motor (F-01/F-02)"])

ACTIVE_BOOKING_STATUSES = ("Menunggu", "Dikonfirmasi", "Berjalan")

SORT_CLAUSES: dict[str, str] = {
    "popular": "CASE WHEN m.status = 'Tersedia' THEN 0 WHEN m.status = 'Disewa' THEN 1 ELSE 2 END ASC, m.daily_rate ASC, m.id ASC",
    "price_asc": "m.daily_rate ASC, m.id ASC",
    "price_desc": "m.daily_rate DESC, m.id ASC",
    "cc_desc": "m.cc DESC, m.daily_rate ASC",
    "year_desc": "m.year DESC, m.daily_rate ASC",
}


@router.get("/katalog", response_class=HTMLResponse, include_in_schema=False)
async def catalog_page(
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_page),
) -> HTMLResponse:
    """Render the Motor Catalog & Search page (Feature 11 — buyer only)."""
    return templates.TemplateResponse(
        request=request,
        name="katalog_motor.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "buyer_username": current_user.full_name,
            "buyer_email": current_user.email,
        },
    )


@router.get("/katalog/{motor_id}", response_class=HTMLResponse, include_in_schema=False)
async def catalog_detail_page(
    motor_id: int,
    request: Request,
    current_user: AuthUserResponse = Depends(require_buyer_page),
) -> HTMLResponse:
    """Render the Shopee-style Motor Detail page with breadcrumb, gallery, and description."""
    return templates.TemplateResponse(
        request=request,
        name="katalog_detail.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "motor_id": motor_id,
            "buyer_username": current_user.full_name,
            "buyer_email": current_user.email,
        },
    )


@router.get(
    "/api/v1/motors/filters",
    response_model=MotorFilterOptionsResponse,
    summary="Opsi Filter Katalog Motor",
    dependencies=[Depends(require_buyer_api)],
)
async def get_motor_filter_options() -> MotorFilterOptionsResponse:
    """Return available categories, transmissions, statuses, and price range from local SQLite."""
    with get_read_connection() as conn:
        cat_rows = conn.execute(
            "SELECT id, name, description FROM motor_categories ORDER BY id ASC"
        ).fetchall()
        price_row = conn.execute(
            "SELECT COALESCE(MIN(daily_rate), 0) AS min_rate, COALESCE(MAX(daily_rate), 0) AS max_rate FROM motors"
        ).fetchone()

    return MotorFilterOptionsResponse(
        categories=[MotorCategoryItem(**dict(row)) for row in cat_rows],
        transmissions=["Automatic", "Manual"],
        statuses=["Tersedia", "Disewa", "Perawatan"],
        min_daily_rate=price_row["min_rate"],
        max_daily_rate=price_row["max_rate"],
    )


@router.get(
    "/api/v1/motors",
    response_model=MotorCatalogResponse,
    summary="F-01/F-02 Katalog & Pencarian Motor",
    dependencies=[Depends(require_buyer_api)],
)
async def list_motors(
    search: Optional[str] = Query(
        default=None,
        max_length=60,
        description="Cari merek, model, spesifikasi, kategori, atau plat nomor",
    ),
    category_id: Optional[int] = Query(default=None, ge=1),
    transmission: Optional[TransmissionType] = Query(default=None),
    status: Optional[MotorStatus] = Query(default=None),
    min_rate: Optional[int] = Query(default=None, ge=0),
    max_rate: Optional[int] = Query(default=None, ge=0),
    min_cc: Optional[int] = Query(default=None, ge=50),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    only_available: bool = Query(default=False),
    sort: Literal["popular", "price_asc", "price_desc", "cc_desc", "year_desc"] = Query(
        default="popular"
    ),
) -> MotorCatalogResponse:
    """Search and filter the local 3NF motor catalog with optional date availability checking."""
    if (start_date is None) != (end_date is None):
        raise HTTPException(
            status_code=400,
            detail="Harap isi tanggal mulai dan tanggal selesai sekaligus untuk cek ketersediaan.",
        )
    if start_date is not None and end_date is not None and end_date <= start_date:
        raise HTTPException(
            status_code=400,
            detail="Tanggal selesai harus lebih besar dari tanggal mulai.",
        )
    if min_rate is not None and max_rate is not None and min_rate > max_rate:
        raise HTTPException(
            status_code=400,
            detail="Tarif minimum tidak boleh melebihi tarif maksimum.",
        )

    query = """
        SELECT
            m.id,
            m.category_id,
            mc.name AS category_name,
            m.plate_number,
            m.brand,
            m.model,
            m.year,
            m.cc,
            m.transmission,
            m.daily_rate,
            m.status,
            m.specs_summary,
            m.description,
            COALESCE(m.description_en, '') AS description_en,
            (
                SELECT mi.image_url
                FROM motor_images mi
                WHERE mi.motor_id = m.id
                ORDER BY mi.sort_order ASC, mi.id ASC
                LIMIT 1
            ) AS cover_image
        FROM motors m
        INNER JOIN motor_categories mc ON m.category_id = mc.id
        WHERE 1 = 1
    """
    params: list[str | int] = []

    if search is not None and search.strip():
        like = f"%{search.strip()}%"
        query += (
            " AND (m.brand LIKE ? OR m.model LIKE ? OR m.specs_summary LIKE ?"
            " OR m.plate_number LIKE ? OR mc.name LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    if category_id is not None:
        query += " AND m.category_id = ?"
        params.append(category_id)

    if transmission is not None:
        query += " AND m.transmission = ?"
        params.append(transmission)

    if status is not None:
        query += " AND m.status = ?"
        params.append(status)

    if min_rate is not None:
        query += " AND m.daily_rate >= ?"
        params.append(min_rate)

    if max_rate is not None:
        query += " AND m.daily_rate <= ?"
        params.append(max_rate)

    if min_cc is not None:
        query += " AND m.cc >= ?"
        params.append(min_cc)

    query += f" ORDER BY {SORT_CLAUSES[sort]}"

    with get_read_connection() as conn:
        rows = conn.execute(query, params).fetchall()

        conflicting_ids: set[int] = set()
        if start_date is not None and end_date is not None:
            conflict_rows = conn.execute(
                """
                SELECT DISTINCT motor_id
                FROM bookings
                WHERE status IN ('Menunggu', 'Dikonfirmasi', 'Berjalan')
                  AND start_date <= ?
                  AND end_date >= ?
                """,
                (end_date.isoformat(), start_date.isoformat()),
            ).fetchall()
            conflicting_ids = {int(r["motor_id"]) for r in conflict_rows}

    items: list[MotorCatalogItem] = []
    for row in rows:
        data = dict(row)
        if start_date is not None and end_date is not None:
            is_avail = data["status"] != "Perawatan" and data["id"] not in conflicting_ids
        else:
            is_avail = data["status"] == "Tersedia"

        if only_available and not is_avail:
            continue

        items.append(MotorCatalogItem(**data, available_for_dates=is_avail))

    available_count = sum(1 for item in items if item.available_for_dates)
    return MotorCatalogResponse(
        items=items,
        total=len(items),
        available_count=available_count,
    )


@router.get(
    "/api/v1/motors/{motor_id}",
    response_model=MotorDetailResponse,
    summary="Detail Unit Motor & Jadwal Terpesan",
    dependencies=[Depends(require_buyer_api)],
)
async def get_motor_detail(motor_id: int) -> MotorDetailResponse:
    """Return full specifications and active booked date ranges for a single motor."""
    with get_read_connection() as conn:
        row = conn.execute(
            """
            SELECT
                m.id,
                m.category_id,
                mc.name AS category_name,
                mc.description AS category_description,
                m.plate_number,
                m.brand,
                m.model,
                m.year,
                m.cc,
                m.transmission,
                m.daily_rate,
                m.status,
                m.specs_summary,
                m.description,
                COALESCE(m.description_en, '') AS description_en,
                (SELECT COUNT(*) FROM bookings b
                 WHERE b.motor_id = m.id AND b.payment_status = 'Lunas'
                   AND (b.status = 'Berjalan' OR (
                       b.status = 'Selesai' AND EXISTS (
                           SELECT 1 FROM audit_logs a
                           WHERE a.action = 'START_RENTAL' AND a.target_table = 'bookings'
                             AND a.target_id = CAST(b.id AS TEXT) AND a.details = b.booking_code
                       )
                   ))) AS rental_count
            FROM motors m
            INNER JOIN motor_categories mc ON m.category_id = mc.id
            WHERE m.id = ?
            """,
            (motor_id,),
        ).fetchone()

        if row is None:
            raise HTTPException(status_code=404, detail="Unit motor tidak ditemukan.")

        img_rows = conn.execute(
            """
            SELECT image_url
            FROM motor_images
            WHERE motor_id = ?
            ORDER BY sort_order ASC, id ASC
            """,
            (motor_id,),
        ).fetchall()

        booked_rows = conn.execute(
            """
            SELECT start_date, end_date, status
            FROM bookings
            WHERE motor_id = ?
              AND status IN ('Menunggu', 'Dikonfirmasi', 'Berjalan')
            ORDER BY start_date ASC
            """,
            (motor_id,),
        ).fetchall()

    data = dict(row)
    images = [str(r["image_url"]) for r in img_rows]
    return MotorDetailResponse(
        **data,
        cover_image=images[0] if images else None,
        images=images,
        available_for_dates=data["status"] == "Tersedia",
        booked_ranges=[MotorBookedRange(**dict(b)) for b in booked_rows],
    )
