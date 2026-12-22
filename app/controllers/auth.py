"""Authentication routes: login page, login/register/logout APIs, and session check."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    get_current_user_optional,
    home_route_for_role,
)
from app.config import APP_NAME, APP_VERSION, ENVIRONMENT
from app.database import get_write_connection
from app.schemas import (
    AuthLoginResponse,
    AuthUserResponse,
    LoginRequest,
    RegisterBuyerRequest,
)
from app.security import create_signed_token, hash_password, verify_password, verify_signed_token

BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "pages"))

router = APIRouter(tags=["Autentikasi & Hak Akses (F-07)"])


def _device(request: Request) -> str:
    """Store a coarse browser/platform label, never the full user agent."""
    ua = request.headers.get("user-agent", "").lower()
    browser = next((name for token, name in (
        ("edg", "Edge"), ("opr/", "Opera"), ("samsungbrowser", "Samsung Internet"),
        ("firefox", "Firefox"), ("fxios", "Firefox"), ("crios", "Chrome"),
        ("chrome", "Chrome"), ("safari", "Safari"),
    ) if token in ua), "")
    platform = next((name for token, name in (
        ("android", "Android"), ("iphone", "iPhone"), ("ipad", "iPad"),
        ("windows", "Windows"), ("macintosh", "macOS"), ("cros", "ChromeOS"), ("linux", "Linux"),
    ) if token in ua), "")
    return " · ".join(filter(None, (browser, platform)))


def _set_session_cookie(response: Response, user: AuthUserResponse) -> None:
    token = create_signed_token(
        {"uid": user.id, "role": user.role},
        ttl_seconds=SESSION_TTL_SECONDS,
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=(ENVIRONMENT == "production"),
        path="/",
    )


@router.get("/login", response_class=HTMLResponse, include_in_schema=False)
async def login_page(request: Request) -> Response:
    """Render the login page, or redirect authenticated users to their role's home."""
    user = get_current_user_optional(request)
    if user is not None:
        return RedirectResponse(url=home_route_for_role(user.role), status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
        },
    )


@router.post(
    "/api/v1/auth/login",
    response_model=AuthLoginResponse,
    summary="Login Admin atau Pembeli",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
) -> AuthLoginResponse:
    """Authenticate an admin or buyer account and issue an HttpOnly signed session cookie."""
    client_ip = request.client.host if request.client else "unknown"

    with get_write_connection() as conn:
        row = conn.execute(
            """
            SELECT id, full_name, email, phone, password_hash, role, is_active
            FROM users
            WHERE LOWER(email) = LOWER(?)
            """,
            (payload.email,),
        ).fetchone()

        if row is None or not verify_password(payload.password, row["password_hash"]):
            conn.execute(
                """
                INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details, device)
                VALUES (?, 'LOGIN_FAILED', 'users', ?, ?, ?, ?)
                """,
                (
                    int(row["id"]) if row is not None else None,
                    str(row["id"]) if row is not None else "0",
                    client_ip,
                    f"Percobaan login gagal untuk email {payload.email}.",
                    _device(request),
                ),
            )
            # Persist this attempt even though authentication raises an HTTP error.
            conn.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email atau kata sandi salah.",
            )

        if not row["is_active"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Akun Anda sedang dinonaktifkan.",
            )

        user = AuthUserResponse(
            id=int(row["id"]),
            full_name=str(row["full_name"]),
            email=str(row["email"]),
            phone=str(row["phone"]),
            role=row["role"],
        )

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details, device)
            VALUES (?, 'LOGIN_SUCCESS', 'users', ?, ?, ?, ?)
            """,
            (user.id, str(user.id), client_ip, f"Login berhasil sebagai {user.role}.", _device(request)),
        )

    _set_session_cookie(response, user)
    return AuthLoginResponse(
        message="Login berhasil.",
        redirect_to=home_route_for_role(user.role),
        user=user,
    )


@router.post(
    "/api/v1/auth/register",
    response_model=AuthLoginResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Daftar Akun Pembeli Baru",
)
async def register_buyer(
    payload: RegisterBuyerRequest,
    request: Request,
    response: Response,
) -> AuthLoginResponse:
    """Register a new buyer (customer) account; role is strictly locked to customer."""
    client_ip = request.client.host if request.client else "unknown"
    pw_hash = hash_password(payload.password)

    with get_write_connection() as conn:
        exists = conn.execute(
            "SELECT 1 FROM users WHERE LOWER(email) = LOWER(?)",
            (payload.email,),
        ).fetchone()
        if exists is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email sudah terdaftar. Silakan login menggunakan akun tersebut.",
            )

        cur = conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, role, is_active)
            VALUES (?, ?, ?, ?, 'customer', 1)
            """,
            (payload.full_name, payload.email, payload.phone, pw_hash),
        )
        user_id = int(cur.lastrowid)

        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details, device)
            VALUES (?, 'REGISTER_BUYER', 'users', ?, ?, ?, ?)
            """,
            (user_id, str(user_id), client_ip, f"Registrasi pembeli baru ({payload.email}).", _device(request)),
        )

    user = AuthUserResponse(
        id=user_id,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        role="customer",
    )
    _set_session_cookie(response, user)
    return AuthLoginResponse(
        message="Pendaftaran akun pembeli berhasil.",
        redirect_to="/katalog",
        user=user,
    )


@router.post("/api/v1/auth/logout", summary="Keluar dari Sesi")
async def logout(request: Request, response: Response) -> dict[str, str]:
    """Revoke this session before clearing the browser cookie."""
    payload = verify_signed_token(request.cookies.get(SESSION_COOKIE_NAME, ""))
    if payload and payload.get("sid"):
        with get_write_connection() as conn:
            conn.execute("DELETE FROM revoked_sessions WHERE expires < unixepoch()")
            conn.execute(
                "INSERT OR IGNORE INTO revoked_sessions VALUES (?, ?)",
                (payload["sid"], payload["exp"]),
            )
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"message": "Anda telah keluar dari sesi."}


@router.get(
    "/api/v1/auth/me",
    response_model=AuthUserResponse,
    summary="Profil Pengguna Aktif",
)
async def get_me(request: Request) -> AuthUserResponse:
    """Return the currently authenticated user profile."""
    user = get_current_user_optional(request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Belum login atau sesi telah kedaluwarsa.",
        )
    return user
