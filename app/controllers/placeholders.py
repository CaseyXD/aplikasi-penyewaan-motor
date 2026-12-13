"""Planned API endpoints per Proposal PDF (F-08..F-09) — awaiting Gantt Chart progression."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.auth import require_admin_api

router = APIRouter(
    prefix="/api/v1",
    tags=["Planned Modules (Gantt Roadmap)"],
    dependencies=[Depends(require_admin_api)],
)


def _planned_response(feature_code: str, wp_code: str, title: str) -> JSONResponse:
    return JSONResponse(
        status_code=501,
        content={
            "error": {
                "code": "MODULE_IN_GANTT_QUEUE",
                "message": f"Fitur {feature_code} ({title}) dijadwalkan pada Work Package {wp_code}.",
            }
        },
    )


@router.get("/admin/motors", summary="F-08 Manajemen Data Motor (Planned WP 3.2.1)")
async def planned_admin_motors() -> JSONResponse:
    return _planned_response("F-08", "3.2.1", "Manajemen Data Motor")


@router.get("/admin/orders", summary="F-09 Manajemen Pesanan (Planned WP 3.2.2)")
async def planned_admin_orders() -> JSONResponse:
    return _planned_response("F-09", "3.2.2", "Manajemen Pesanan")
