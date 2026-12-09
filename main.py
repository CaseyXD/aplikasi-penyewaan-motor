"""FastAPI application entrypoint for BaliRide Admin Dashboard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import APP_NAME, APP_VERSION, HOST, PORT
from app.routers.admin_dashboard import router as admin_dashboard_router
from app.routers.bookings import router as bookings_router
from app.routers.catalog import router as catalog_router
from app.routers.placeholders import router as placeholders_router
from app.schema import init_db
from app.security import RateLimitMiddleware, SecurityHeadersMiddleware

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize local 3NF SQLite database and placeholder data on startup."""
    init_db()
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description=(
        "Sistem Informasi Penyewaan Motor Berbasis Web di Bali. "
        "Tahap saat ini: Admin Home / Dashboard (F-10) terhubung dengan struktur database lokal 3NF yang diamankan."
    ),
    lifespan=lifespan,
)

# Security middlewares (headers + sliding-window rate limit)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)

# Static files (CSS & JS only — database folder is never mounted!)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# Routers
app.include_router(admin_dashboard_router)
app.include_router(catalog_router)
app.include_router(bookings_router)
app.include_router(placeholders_router)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": f"HTTP_{exc.status_code}", "message": str(exc.detail)}},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    message = "Parameter permintaan tidak valid."
    for err in exc.errors():
        err_msg = str(err.get("msg", ""))
        if "Tanggal selesai" in err_msg or "Durasi sewa" in err_msg:
            message = "Mohon isi tanggal yang benar!"
            break

    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": message,
            }
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    # Never expose internal stack traces or SQLite details to clients
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "Terjadi kesalahan internal pada server.",
            }
        },
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT, reload=False)
