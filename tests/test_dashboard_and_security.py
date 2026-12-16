"""Automated tests for Admin Dashboard (F-10), RBAC Login, 3NF SQLite DB, and Cybersecurity controls."""

from __future__ import annotations

import sqlite3
from fastapi.testclient import TestClient

from app.database import get_read_connection, get_write_connection
from app.schema import init_db
from app.security import create_signed_token, hash_password, verify_password, verify_signed_token
from main import app


def _login_as(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def test_notification_filters_and_paging(monkeypatch):
    monkeypatch.setattr(app, "middleware_stack", None)
    with TestClient(app) as client:
        _login_as(client, "admin@baliride.id", "AdminBali2026!")
        with get_write_connection() as db:
            db.executemany("""
                INSERT INTO admin_notifications(event_type, booking_code, title, message, is_read, created_at)
                VALUES (?, 'TEST-FILTER', 'Test', 'Test', ?, datetime('now', ?))
            """, [("UBAH_JADWAL", 0, "-1 hour")] * 4 + [
                ("UBAH_JADWAL", 1, "-1 hour"), ("UBAH_JADWAL", 0, "-2 days"),
                ("PEMBATALAN", 0, "-1 hour")])
        try:
            params = dict(notification_type="UBAH_JADWAL", notification_state="unread",
                          notification_period="24h", notification_page=1)
            url = "/api/v1/admin/dashboard"
            first = client.get(url, params=params).json()
            assert first["notification_count"] == 4 and first["notification_pages"] == 2
            assert len(first["notifications"]) == 3
            params["notification_page"] = 2
            second = client.get(url, params=params).json()
            assert len(second["notifications"]) == 1
            assert second["notifications"][0] not in first["notifications"]
            params["notification_state"] = "read"
            read = client.get(url, params=params).json()
            assert read["notification_page"] == 1 and read["notifications"][0]["is_read"]
            assert read["kpi"] == first["kpi"]
        finally:
            with get_write_connection() as db:
                db.execute("DELETE FROM admin_notifications WHERE booking_code='TEST-FILTER'")


def test_dashboard_periods(monkeypatch):
    monkeypatch.setattr(app, "middleware_stack", None)
    with TestClient(app) as client:
        _login_as(client, "admin@baliride.id", "AdminBali2026!")
        url = "/api/v1/admin/dashboard"
        periods = ["24h", "7d", "30d", "365d", "all"]

        def summary(period):
            return client.get(url, params={"period": period}).json()["kpi"]

        before = {p: summary(p) for p in periods}
        try:
            with get_write_connection() as db:
                db.executemany("""
                    INSERT INTO bookings(booking_code, user_id, motor_id, pickup_location_id,
                        start_date, end_date, duration_days, daily_rate_snapshot, total_cost, status, created_at)
                    SELECT ?, user_id, motor_id, pickup_location_id, start_date, end_date, duration_days,
                        daily_rate_snapshot, 100000, 'Dikonfirmasi', datetime('now', ?) FROM bookings LIMIT 1
                """, [(f"TEST-PERIOD-{d}", f"-{d} days") for d in (0, 3, 15, 90, 400)])
            for count, period in enumerate(periods, 1):
                kpi = summary(period)
                for field in ("total_orders", "active_orders"):
                    assert kpi[field] == before[period][field] + count
                assert kpi["total_revenue_idr"] == before[period]["total_revenue_idr"] + 100000 * count
                assert kpi["fleet_by_status"] == before["all"]["fleet_by_status"]
            assert client.get(url, params={"period": "invalid"}).status_code == 422
        finally:
            with get_write_connection() as db:
                db.execute("DELETE FROM bookings WHERE booking_code LIKE 'TEST-PERIOD-%'")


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
        assert "admin-notifications-list" not in dash_page.text
        assert "ride-activity" in dash_page.text
        assert 'id="running-list"' in dash_page.text
        assert 'href="/admin/pesanan"' in dash_page.text
        assert 'id="order-list"' not in dash_page.text
        orders = client.get("/admin/pesanan")
        assert orders.status_code == 200
        assert 'id="order-list"' in orders.text and 'id="running-list"' not in orders.text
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
        assert client.get("/admin/pesanan").status_code == 403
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
        running = data["running_bookings"]
        assert len(running) == data["kpi"]["orders_by_status"]["Berjalan"]
        assert all(b["status"] == "Berjalan" and b["user_id"] and b["motor_cover_image"] for b in running)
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
