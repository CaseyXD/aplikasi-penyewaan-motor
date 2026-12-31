"""Exercise production settings in a fresh process before importing main."""
import os
import secrets
import subprocess
import sys
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import config
from app.database import get_read_connection
from app.schema import init_db


def test_invalid_production_config(monkeypatch):
    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(config, "APP_ORIGIN", "https://rental.example")
    for key in ("", "ganti-dengan-secret-key-acak-yang-kuat", "a" * 48):
        monkeypatch.setattr(config, "SECRET_KEY", key)
        with pytest.raises(RuntimeError, match="APP_SECRET_KEY"):
            config.validate_server_config()
    monkeypatch.setattr(config, "SECRET_KEY", secrets.token_urlsafe(48))
    for origin in ("", "http://rental.example", "https://rental.example/path"):
        monkeypatch.setattr(config, "APP_ORIGIN", origin)
        with pytest.raises(RuntimeError, match="APP_ORIGIN"):
            config.validate_server_config()


def test_production(tmp_path):
    init_db(tmp_path / "demo.db")
    env = dict(os.environ, APP_ENV="production", APP_ORIGIN="https://rental.example",
               APP_SECRET_KEY=secrets.token_urlsafe(48), ADMIN_EMAIL="owner@example.com",
               ADMIN_PASSWORD=secrets.token_urlsafe(24), DB_PATH=str(tmp_path / "live.db"))
    root = Path(__file__).resolve().parents[1]
    env["PYTHONPATH"] = str(root)
    subprocess.run([sys.executable, str(Path(__file__).resolve())], env=env, cwd=root, check=True, timeout=60)


def production_checks():
    from main import app

    assert config.DB_PATH.name == "live.db"
    with pytest.raises(RuntimeError, match="DB_PATH"):
        init_db(config.DB_PATH.with_name("demo.db"))

    admin = {"email": os.environ["ADMIN_EMAIL"], "password": os.environ.pop("ADMIN_PASSWORD")}
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        init_db()
    os.environ["ADMIN_PASSWORD"] = admin["password"]
    init_db()
    del os.environ["ADMIN_PASSWORD"]

    with TestClient(app, base_url=config.APP_ORIGIN) as client:
        with get_read_connection() as db:
            assert [r["email"] for r in db.execute("SELECT email FROM users")] == [admin["email"]]
            assert db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0
        for url in ("/.env", "/.env.example", "/static/.env", "/database/live.db", "/docs",
                    "/openapi.json", "/static/debug-documents/ktp.webp"):
            assert client.get(url).status_code == 404
        assert client.get("/login", headers={"Host": "wrong.example"}).status_code == 400
        login = client.get("/login")
        assert "camera=()" in login.headers["permissions-policy"]
        assert "data-pass" not in login.text and "Debug" not in login.text
        auth = "/api/v1/auth/login"
        assert client.post(auth, json=admin).status_code == 403
        assert client.post(auth, json=admin, headers={"Origin": "https://wrong.example"}).status_code == 403
        client.headers["Origin"] = config.APP_ORIGIN
        assert client.post(auth, headers={"Content-Length": "2097152"}).status_code == 413
        assert client.post(auth, json={"email": "admin@baliride.id", "password": "AdminBali2026!"}).status_code == 401
        buyer = dict(email="rider@example.com", full_name="O'Neil <b>Test</b>", phone="08123456789",
                     password="Buyer-Test-2026!")
        registration = client.post("/api/v1/auth/register", json=buyer)
        assert registration.status_code == 201
        assert "secure" in registration.headers["set-cookie"].lower()
        old_cookie = client.cookies["baliride_session"]
        assert client.post(auth, json=buyer).is_success
        change = dict(buyer, new_password="Changed-Buyer-2026!")
        assert client.put("/api/v1/profile", json=change).status_code == 403
        assert client.put("/api/v1/profile", json=dict(change, current_password=buyer["password"])).is_success
        buyer["password"] = change["new_password"]
        with TestClient(app, base_url=config.APP_ORIGIN) as other:
            other.cookies.set("baliride_session", old_cookie)
            assert other.get("/api/v1/auth/me").status_code == 401

        assert "selalu memerlukan kata sandi" in client.get("/pengaturan").text
        assert 'data-demo="0"' in client.get("/sewa").text
        page = client.get("/dokumen")
        assert "camera=(self)" in page.headers["permissions-policy"]
        assert "microphone=()" in page.headers["permissions-policy"]
        assert "Debug" not in page.text and "playsinline" in page.text
        assert "&lt;b&gt;Test&lt;/b&gt;" in page.text
        assert client.patch("/api/v1/settings", json={"unknown_column": 1}).status_code == 422
        assert client.get("/api/v1/motors", params={"sort": "unknown"}).status_code == 422
        assert client.post("/api/v1/documents/1/debug-reset").status_code == 404
        buf = BytesIO()
        Image.new("RGB", (32, 32), "green").save(buf, "JPEG")
        photo = ("photo.jpg", buf.getvalue() + b"TRAILING_DATA", "image/jpeg")
        assert client.post("/api/v1/documents", data={"kind": "local", "licence": "SIM C",
                           "address": "Jalan Uji 1, Denpasar"}, files={"identity_photo": photo,
                           "licence_photo": photo}).is_success
        assert client.post(auth, json=admin).is_success
        doc = "/api/v1/admin/documents/1"
        result = client.get(doc + "/identity_photo")
        assert result.is_success and b"TRAILING_DATA" not in result.content
        assert client.post(doc, json={"status": "Valid"}).is_success

        assert client.post(auth, json=buyer).is_success
        start = date.today() + timedelta(days=5)
        order = dict(customer_name=buyer["full_name"], customer_phone=buyer["phone"],
                     customer_email=buyer["email"], start_date=start.isoformat(),
                     end_date=(start + timedelta(days=1)).isoformat(), motor_id=2, pickup_location_id=1)
        assert client.post("/api/v1/bookings", json=order).status_code == 422
        order.update(payment_method="Bayar di Tempat (COD)", payment_channel="Tunai / EDC Hub BaliRide")
        booking = client.post("/api/v1/bookings", json=order).json()["booking"]
        code = booking["booking_code"]
        assert "debug-pay-btn" not in client.get("/sewa/pembayaran/" + code).text
        assert client.post(f"/api/v1/bookings/{code}/debug-pay").status_code == 404
        path = "/api/v1/admin/bookings/" + code
        payment = path + "/payment?total=" + str(booking["total_cost"])
        assert client.post(payment).status_code == 403
        assert client.post(auth, json=admin).is_success
        assert client.post(path + "/confirm").is_success
        assert client.post(path + "/complete").status_code == 409
        assert client.post(payment + "0").status_code == 409
        assert client.post(payment).is_success
        assert client.post(payment).status_code == 409
        assert client.post(path + "/start").is_success
        assert client.post(path + "/complete").is_success


if __name__ == "__main__":
    production_checks()
