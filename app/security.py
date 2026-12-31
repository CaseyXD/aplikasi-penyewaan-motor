"""Cybersecurity utilities: password hashing, signed tokens, headers, rate limiting, and audit logs."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import json
import os
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import (
    APP_ORIGIN,
    DEMO_MODE,
    RATE_LIMIT_MAX_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
    SECRET_KEY,
)


def hash_password(password: str) -> str:
    """Hash a password using scrypt with a random 16-byte cryptographic salt."""
    if not password or len(password) < 8:
        raise ValueError("Password minimal 8 karakter.")
    salt = os.urandom(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${base64.b64encode(salt).decode('ascii')}${base64.b64encode(derived).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash in constant time."""
    try:
        algo, n_str, r_str, p_str, salt_b64, hash_b64 = stored_hash.split("$")
        if algo != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_str),
            r=int(r_str),
            p=int(p_str),
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except Exception:
        return False


def create_signed_token(payload: dict[str, Any], ttl_seconds: int = 3600) -> str:
    """Create an HMAC-SHA256 signed token for session/CSRF use."""
    data = {**payload, "sid": secrets.token_hex(24), "exp": int(time.time()) + ttl_seconds}
    encoded = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(SECRET_KEY.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{encoded}.{sig}"


def verify_signed_token(token: str) -> dict[str, Any] | None:
    """Verify an HMAC-SHA256 signed token and check expiration."""
    try:
        encoded, sig = token.split(".", 1)
        expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        data = json.loads(base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach strict HTTP security headers to every response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.scope["path"]
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            # Use a configured public origin behind reverse proxies. Never trust forwarded host headers.
            origin = request.headers.get("origin")
            expected = str(request.base_url).rstrip("/") if DEMO_MODE else APP_ORIGIN
            if ((origin is not None and origin != expected) or (not DEMO_MODE and not origin)
                    or request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}):
                return JSONResponse({"error": {"message": "Asal permintaan tidak diizinkan."}}, 403)
            limit = {
                "/api/v1/documents": 21,
                "/api/v1/avatars": 6,
            }.get(path, 46 if path.startswith("/api/v1/admin/motors") else 1)
            length = request.headers.get("content-length", "0")
            if (not length.isdecimal() or len(length) > 10 or int(length) > limit * 1024 * 1024
                    or "transfer-encoding" in request.headers):
                return JSONResponse({"error": {"message": "Ukuran permintaan tidak valid."}}, 413)

        response: Response = await call_next(request)
        # Allow Swagger UI (/docs, /redoc) to load its own assets while locking down app pages
        if DEMO_MODE and request.url.path in ("/docs", "/redoc", "/openapi.json"):
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            return response

        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "object-src 'none'; "
            "media-src 'self' blob:; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob: https://tile.openstreetmap.org; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        camera = "(self)" if path == "/dokumen" else "()"
        response.headers["Permissions-Policy"] = f"geolocation=(), microphone=(), camera={camera}"
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        if not DEMO_MODE:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window in-memory rate limiter per client IP to mitigate brute-force and DoS."""

    def __init__(
        self,
        app,
        max_requests: int = RATE_LIMIT_MAX_REQUESTS,
        window_seconds: int = RATE_LIMIT_WINDOW_SECONDS,
    ) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[tuple[str, bool], deque[float]] = defaultdict(deque)
        self._next_cleanup = 0.0

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path.startswith("/static/"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        if now >= self._next_cleanup:
            self._next_cleanup = now + self.window_seconds
            for key, hits in list(self._hits.items()):
                if not hits or now - hits[-1] > self.window_seconds:
                    del self._hits[key]
        auth = request.url.path in {"/api/v1/auth/login", "/api/v1/auth/register"}
        bucket = self._hits[client_ip, auth]
        maximum = min(10, self.max_requests) if auth and not DEMO_MODE else self.max_requests

        while bucket and (now - bucket[0]) > self.window_seconds:
            bucket.popleft()

        if len(bucket) >= maximum:
            return Response(
                content=json.dumps({
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Terlalu banyak permintaan. Silakan coba lagi nanti.",
                    }
                }),
                status_code=429,
                media_type="application/json",
            )

        bucket.append(now)
        return await call_next(request)
