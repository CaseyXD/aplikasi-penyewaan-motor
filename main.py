"""FastAPI application entrypoint for BaliRide Admin Dashboard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.auth import AuthRedirectException, ForbiddenPageException, home_route_for_role
from app.config import APP_NAME, APP_ORIGIN, APP_VERSION, DEMO_MODE, HOST, PORT, validate_server_config
from app.controllers.admin_dashboard import router as admin_dashboard_router
from app.controllers.admin_motors import router as admin_motors_router
from app.controllers.auth import router as auth_router
from app.controllers.bookings import router as bookings_router
from app.controllers.catalog import router as catalog_router
from app.controllers.feedback import router as feedback_router
from app.controllers.identity import router as identity_router
from app.controllers.portal import router as portal_router
from app.controllers.profile import router as profile_router
from app.controllers.settings import router as settings_router
from app.schema import init_db
from app.security import RateLimitMiddleware, SecurityHeadersMiddleware

validate_server_config()

BASE_DIR = Path(__file__).resolve().parent
pages = Jinja2Templates(directory=str(BASE_DIR / "pages"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize local 3NF SQLite database and placeholder data on startup."""
    init_db()
    yield


app = FastAPI(
    docs_url="/docs" if DEMO_MODE else None,
    redoc_url="/redoc" if DEMO_MODE else None,
    openapi_url="/openapi.json" if DEMO_MODE else None,
    title=APP_NAME,
    version=APP_VERSION,
    description=(
        "Sistem Informasi Penyewaan Motor Berbasis Web di Bali. "
        "Katalog, pemesanan, akun pelanggan, pengelolaan armada dan dashboard admin."
    ),
    lifespan=lifespan,
)

# Security middlewares (headers + sliding-window rate limit)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

allowed_hosts = (["localhost", "127.0.0.1", "testserver"] if DEMO_MODE
                 else [urlsplit(APP_ORIGIN).hostname, "127.0.0.1"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts, www_redirect=False)


class PublicAssets(StaticFiles):
    async def get_response(self, path, scope):
        asset = Path(path)
        if (any(part.startswith(".") for part in asset.parts)
                or asset.suffix.lower() not in {".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".woff2"}
                or (not DEMO_MODE and "debug-documents" in asset.parts and asset.name != "holding-id.svg")):
            raise HTTPException(404, "Berkas tidak ditemukan.")
        return await super().get_response(path, scope)


app.mount("/static", PublicAssets(directory=str(BASE_DIR / "static")), name="static")

# Controllers (proses & endpoint per halaman)
app.include_router(auth_router)
app.include_router(admin_dashboard_router)
app.include_router(admin_motors_router)
app.include_router(catalog_router)
app.include_router(bookings_router)
app.include_router(profile_router)
app.include_router(settings_router)
app.include_router(feedback_router)
app.include_router(portal_router)
app.include_router(identity_router)


@app.exception_handler(AuthRedirectException)
async def auth_redirect_handler(_request: Request, exc: AuthRedirectException) -> RedirectResponse:
    return RedirectResponse(url=exc.target, status_code=303)


@app.exception_handler(ForbiddenPageException)
async def forbidden_page_handler(request: Request, exc: ForbiddenPageException) -> Response:
    required_label = "Admin" if exc.required_role == "admin" else "Pembeli"
    current_label = "Admin" if exc.user.role == "admin" else "Pembeli"
    return pages.TemplateResponse(
        request=request,
        name="forbidden.html",
        status_code=403,
        context={
            "app_name": APP_NAME,
            "user_name": exc.user.full_name,
            "current_role_label": current_label,
            "required_role_label": required_label,
            "home_url": home_route_for_role(exc.user.role),
        },
    )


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
