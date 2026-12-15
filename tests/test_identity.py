"""Profile editing, photo portability, and pickup coordinates."""
from contextlib import closing
from io import BytesIO
import sqlite3

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import avatars
from app.config import DB_PATH
from app.database import get_read_connection, get_write_connection
from app.schema import init_db
from main import app


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "middleware_stack", None)
    monkeypatch.setattr(avatars, "DIRECTORY", tmp_path / "demo_photos")
    init_db()
    with closing(sqlite3.connect(":memory:")) as original:
        with closing(sqlite3.connect(DB_PATH)) as current:
            current.backup(original)
        try:
            with TestClient(app) as session:
                yield session
        finally:
            with closing(sqlite3.connect(DB_PATH)) as current:
                original.backup(current)


def login(client, role):
    email, password = {
        "buyer": ("krishna_kc@baliride.id", "PembeliBali2026!"),
        "other": ("made.wijaya@example.com", "Wisatawan2026!"),
        "admin": ("admin@baliride.id", "AdminBali2026!"),
    }[role]
    assert client.post("/api/v1/auth/login", json={"email": email, "password": password}).is_success
    return client.get("/api/v1/identity").json()["id"]


def sample(color):
    buf = BytesIO()
    Image.new("RGB", (300, 240), color).save(buf, "PNG")
    return {"image": ("demo.png", buf.getvalue(), "image/png")}


def test_avatar_permissions_and_chat(client):
    path = "/api/v1/avatars"
    assert client.get(path + "/1").status_code == 401
    buyer = login(client, "buyer")
    assert client.post(path, files={"image": ("bad.jpg", b"invalid")}).status_code == 422
    assert client.post(path, files=sample("blue"), data={"share": "true"}).status_code == 403
    upload = client.post(path, files=sample("blue")).json()
    assert not upload["shared"]
    assert not avatars.DIRECTORY.exists()
    jpeg = client.get(f"{path}/{buyer}").content
    with Image.open(BytesIO(jpeg)) as img:
        assert img.size == (384, 384) and img.format == "JPEG"
    assert client.post("/api/v1/portal/chat", json={"body": "Foto"}).status_code == 201
    login(client, "other")
    assert client.get(f"{path}/{buyer}").status_code == 404
    admin = login(client, "admin")
    assert client.get(f"{path}/{buyer}").content == jpeg
    thread = client.get("/api/v1/portal").json()["threads"][0]
    assert thread["avatar"] == upload["avatar"]
    admin_pic = client.post(path, files=sample("yellow")).json()
    client.post("/api/v1/portal/chat", json={"customer": buyer, "body": "OK"})
    login(client, "buyer")
    msg = client.get("/api/v1/portal?chat=true").json()["messages"][-1]
    assert msg["sender"] == admin and msg["avatar"] == admin_pic["avatar"]
    assert client.delete(path).is_success
    assert client.get(f"{path}/{buyer}").status_code == 404


def test_demo_import_fresh_database_and_local_override(client, tmp_path, monkeypatch):
    login(client, "buyer")
    monkeypatch.setattr(avatars, "can_share", lambda request, user: True)
    result = client.post("/api/v1/avatars", files=sample("pink"), data={"share": "true"})
    assert result.json()["shared"]
    seed = (avatars.DIRECTORY / "buyer.jpg").read_bytes()
    fresh = tmp_path / "clone.db"
    init_db(fresh)
    with get_read_connection(fresh) as conn:
        assert conn.execute("SELECT jpeg FROM profile_photos WHERE user_id=1").fetchone()[0] == seed
        assert not conn.execute("SELECT 1 FROM chat_messages").fetchone()
    with get_write_connection(fresh) as conn:
        avatars.save_photo(conn, 1, b"local", False)
    init_db(fresh)
    with get_read_connection(fresh) as conn:
        assert conn.execute("SELECT jpeg FROM profile_photos WHERE user_id=1").fetchone()[0] == b"local"


def test_admin_location_and_profile_access(client):
    login(client, "buyer")
    url = "/api/v1/admin/pickup-points/1"
    point = dict(latitude=-8.745, longitude=115.167, address="Test rental desk")
    assert client.get("/admin/profil").status_code == 403
    assert client.put(url, json=point).status_code == 403
    login(client, "admin")
    assert client.get("/admin/profil").status_code == 200
    assert client.put(url, json=dict(point, latitude=91)).status_code == 422
    assert client.put(url, json=point).status_code == 200
    profile = dict(point, name="Admin Rental", phone="081234567890", bio="BaliRide", hours="09-18")
    assert client.put("/api/v1/admin/profile", json=profile).status_code == 200
    login(client, "buyer")
    assert client.get("/api/v1/portal").json()["desk"]["bio"] == profile["bio"]
    with get_read_connection() as conn:
        from app.controllers.bookings import _BOOKING_SELECT
        row = conn.execute(_BOOKING_SELECT + " WHERE b.pickup_location_id=1 LIMIT 1").fetchone()
        assert row["pickup_confirmed"] and row["pickup_latitude"] == point["latitude"]
        assert row["pickup_address"] == point["address"]
