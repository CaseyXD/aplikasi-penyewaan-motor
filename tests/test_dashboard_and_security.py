"""Automated tests for Admin Dashboard (F-10), RBAC Login, 3NF SQLite DB, and Cybersecurity controls."""

from __future__ import annotations

import sqlite3
from fastapi.testclient import TestClient

from app.database import get_read_connection
from app.schema import init_db
from app.security import create_signed_token, hash_password, verify_password, verify_signed_token
from main import app


def _login_as(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def test_login_validation_and_role_separation():
    with TestClient(app) as client:
        # Unauthenticated page requests redirect to /login
        for path in ("/", "/admin/dashboard", "/katalog", "/pemesanan"):
            res = client.get(path, follow_redirects=False)
            assert res.status_code in (302, 303)
            assert res.headers["location"] == "/login"

        # Unauthenticated API requests return 401
        assert client.get("/api/v1/admin/dashboard").status_code == 401
        assert client.get("/api/v1/motors").status_code == 401
        assert client.get("/api/v1/bookings").status_code == 401

        # Login validation & wrong credentials
        bad_format = client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "123"})
        assert bad_format.status_code == 422
        assert bad_format.json()["error"]["code"] == "VALIDATION_ERROR"

        wrong_pass = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@baliride.id", "password": "WrongPassword123"},
        )
        assert wrong_pass.status_code == 401

        # Login as Admin: dashboard allowed, buyer pages/APIs forbidden (403)
        admin_login = _login_as(client, "admin@baliride.id", "AdminBali2026!")
        assert admin_login["redirect_to"] == "/admin/dashboard"
        assert admin_login["user"]["role"] == "admin"

        dash_page = client.get("/admin/dashboard")
        assert dash_page.status_code == 200
        assert "Dashboard Pengelola Rental" in dash_page.text
        assert "admin-notifications-list" in dash_page.text
        assert "admin-confirm-modal" in dash_page.text
        assert "admin_dashboard.js?v=20261212-2" in dash_page.text
        assert 'href="/katalog"' not in dash_page.text
        assert 'href="/pemesanan"' not in dash_page.text
        assert dash_page.headers.get("X-Content-Type-Options") == "nosniff"
        assert dash_page.headers.get("X-Frame-Options") == "DENY"
        assert "Content-Security-Policy" in dash_page.headers
        assert "no-store" in dash_page.headers.get("Cache-Control", "")

        js_asset = client.get("/static/js/admin_dashboard.js")
        assert js_asset.status_code == 200
        assert "no-store" in js_asset.headers.get("Cache-Control", "")

        assert client.get("/katalog").status_code == 403
        assert client.get("/pemesanan").status_code == 403
        assert client.get("/api/v1/motors").status_code == 403
        assert client.get("/api/v1/bookings").status_code == 403

        # Logout and login as Pembeli: buyer pages allowed, admin dashboard/APIs forbidden (403)
        assert client.post("/api/v1/auth/logout").status_code == 200
        buyer_login = _login_as(client, "krishna_kc@baliride.id", "PembeliBali2026!")
        assert buyer_login["redirect_to"] == "/katalog"
        assert buyer_login["user"]["role"] == "customer"

        assert client.get("/katalog").status_code == 200
        assert client.get("/pemesanan").status_code == 200
        assert client.get("/admin/dashboard").status_code == 403
        assert client.get("/api/v1/admin/dashboard").status_code == 403


def test_health_and_dashboard_api_data():
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "healthy"

        _login_as(client, "admin@baliride.id", "AdminBali2026!")
        res = client.get("/api/v1/admin/dashboard")
        assert res.status_code == 200
        data = res.json()

        assert data["kpi"]["total_orders"] >= 8
        assert data["kpi"]["fleet_by_status"]["total_units"] >= 8
        assert data["security_posture"]["foreign_keys_enabled"] is True
        assert data["security_posture"]["read_only_dashboard_queries"] is True
        assert len(data["recent_bookings"]) >= 1
        assert len(data["fleet_overview"]) >= 1
        assert "notifications" in data
        assert "unread_notification_count" in data


def test_sql_injection_resistance_and_input_validation():
    with TestClient(app) as client:
        _login_as(client, "admin@baliride.id", "AdminBali2026!")

        sqli = client.get("/api/v1/admin/dashboard", params={"search": "' OR '1'='1'; DROP TABLE bookings; --"})
        assert sqli.status_code == 200
        assert sqli.json()["recent_bookings"] == []

        bad_status = client.get("/api/v1/admin/dashboard", params={"status": "Menunggu' OR 1=1--"})
        assert bad_status.status_code == 422
        assert bad_status.json()["error"]["code"] == "VALIDATION_ERROR"

        db_leak = client.get("/database/rental_motor_bali.db")
        assert db_leak.status_code == 404


def test_read_only_db_connection_blocks_writes():
    init_db()
    with get_read_connection() as conn:
        try:
            conn.execute("DELETE FROM bookings")
            assert False, "Read-only connection should have blocked DELETE"
        except sqlite3.OperationalError:
            pass


def test_password_hashing_and_signed_tokens():
    pw_hash = hash_password("RahasiaBali2026!")
    assert verify_password("RahasiaBali2026!", pw_hash) is True
    assert verify_password("SalahPassword", pw_hash) is False

    token = create_signed_token({"uid": 1, "role": "admin"}, ttl_seconds=60)
    payload = verify_signed_token(token)
    assert payload is not None
    assert payload["role"] == "admin"

    tampered = token[:-4] + "XXXX"
    assert verify_signed_token(tampered) is None
