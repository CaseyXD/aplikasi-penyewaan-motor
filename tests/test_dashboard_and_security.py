"""Automated tests for Admin Dashboard (F-10), 3NF SQLite DB, and Cybersecurity controls."""

from __future__ import annotations

import sqlite3
from fastapi.testclient import TestClient

from app.database import get_read_connection
from app.schema import init_db
from app.security import create_signed_token, hash_password, verify_password, verify_signed_token
from main import app


def test_dashboard_page_and_security_headers():
    with TestClient(app) as client:
        res = client.get("/admin/dashboard")
        assert res.status_code == 200
        assert "Dashboard Pengelola Rental" in res.text
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("X-Frame-Options") == "DENY"
        assert "Content-Security-Policy" in res.headers
        assert "no-store" in res.headers.get("Cache-Control", "")


def test_health_and_dashboard_api_data():
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "healthy"

        res = client.get("/api/v1/admin/dashboard")
        assert res.status_code == 200
        data = res.json()

        assert data["kpi"]["total_orders"] >= 8
        assert data["kpi"]["fleet_by_status"]["total_units"] >= 8
        assert data["security_posture"]["foreign_keys_enabled"] is True
        assert data["security_posture"]["read_only_dashboard_queries"] is True
        assert len(data["recent_bookings"]) >= 1
        assert len(data["fleet_overview"]) >= 1


def test_sql_injection_resistance_and_input_validation():
    with TestClient(app) as client:
        # SQLi attempt in search parameter must be safely treated as literal text
        sqli = client.get("/api/v1/admin/dashboard", params={"search": "' OR '1'='1'; DROP TABLE bookings; --"})
        assert sqli.status_code == 200
        assert sqli.json()["recent_bookings"] == []

        # Invalid status enum must be rejected by Pydantic validation (422) with uniform error format
        bad_status = client.get("/api/v1/admin/dashboard", params={"status": "Menunggu' OR 1=1--"})
        assert bad_status.status_code == 422
        assert bad_status.json()["error"]["code"] == "VALIDATION_ERROR"

        # Database file must never be exposed over HTTP
        db_leak = client.get("/data/rental_motor_bali.db")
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

    token = create_signed_token({"user_id": 1, "role": "admin"}, ttl_seconds=60)
    payload = verify_signed_token(token)
    assert payload is not None
    assert payload["role"] == "admin"

    # Tampered token must fail verification
    tampered = token[:-4] + "XXXX"
    assert verify_signed_token(tampered) is None
