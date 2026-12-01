"""Planned API endpoints per Proposal PDF (F-01..F-09) — awaiting Gantt Chart progression."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/v1", tags=["Planned Modules (Gantt Roadmap)"])


def _planned_response(feature_code: str, wp_code: str, title: str) -> JSONResponse:
    return JSONResponse(
        status_code=501,
        content={
            "error": {
                "code": "MODULE_IN_GANTT_QUEUE",
                "message": f"Fitur {feature_code} ({title}) dijadwalkan pada Work Package {wp_code}. Saat ini fokus pada Admin Home/Dashboard (F-10).",
            }
        },
    )


@router.get("/motors", summary="F-01/F-02 Katalog & Pencarian Motor (Planned WP 3.1.1)")
async def planned_catalog() -> JSONResponse:
    return _planned_response("F-01/F-02", "3.1.1", "Katalog & Pencarian Motor")


@router.get("/bookings", summary="F-05/F-06 Pemesanan & Riwayat (Planned WP 3.1.2)")
async def planned_bookings() -> JSONResponse:
    return _planned_response("F-05/F-06", "3.1.2", "Pemesanan & Penyewaan")


@router.post("/auth/login", summary="F-07 Autentikasi & Hak Akses (Planned WP 3.3.1)")
async def planned_auth() -> JSONResponse:
    return _planned_response("F-07", "3.3.1", "Autentikasi & Hak Akses")


@router.get("/admin/motors", summary="F-08 Manajemen Data Motor (Planned WP 3.2.1)")
async def planned_admin_motors() -> JSONResponse:
    return _planned_response("F-08", "3.2.1", "Manajemen Data Motor")


@router.get("/admin/orders", summary="F-09 Manajemen Pesanan (Planned WP 3.2.2)")
async def planned_admin_orders() -> JSONResponse:
    return _planned_response("F-09", "3.2.2", "Manajemen Pesanan")
