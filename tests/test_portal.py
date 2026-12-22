"""Exercise both roles using the isolated SQLite database set by conftest."""
from datetime import date
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.database import get_read_connection, get_write_connection
from main import app


@pytest.fixture(autouse=True)
def independent_client_window(monkeypatch):
    # Each scenario has a fresh IP rate-limit window with the production limit.
    monkeypatch.setattr(app, "middleware_stack", None)


def login(client, role):
    email, password = {
        "buyer": ("krishna_kc@baliride.id", "PembeliBali2026!"),
        "other": ("made.wijaya@example.com", "Wisatawan2026!"),
        "admin": ("admin@baliride.id", "AdminBali2026!"),
    }[role]
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text


def test_admin_activity_and_document_notifications():
    url = "/api/v1/portal"
    with TestClient(app) as client:
        login(client, "admin")
        inbox = client.get(url).json()
        with get_write_connection() as conn:
            conn.execute("""INSERT INTO portal_notices(id,user_id,message,target)
                            VALUES (90001,?,'Test document','/admin/dokumen')""", (inbox["account"],))
            conn.execute("""INSERT INTO admin_notifications(id,event_type,booking_code,title,message)
                            VALUES (90001,'UBAH_JADWAL','TEST-INBOX','Test change','Test booking')""")
        try:
            params = dict(alerts=True, state="unread", period="24h")
            result = client.get(url, params=dict(params, category="UBAH_JADWAL")).json()
            assert result["unread"] == inbox["unread"] + 2
            assert result["notices"][0]["booking_code"] == "TEST-INBOX"
            assert client.post(url + "/read/activity/90001").status_code == 200
            docs = client.get(url, params=dict(params, category="DOCUMENT")).json()
            assert docs["unread"] == inbox["unread"] + 1
            assert docs["notices"][0]["message"] == "Test document"
            assert client.post(url + "/read/notice/90001").status_code == 200
            assert client.get(url).json()["unread"] == inbox["unread"]
            login(client, "buyer")
            assert client.post(url + "/read/activity/90001").status_code == 403
            assert "TEST-INBOX" not in client.get(url, params={"alerts": True}).text
        finally:
            with get_write_connection() as conn:
                conn.execute("DELETE FROM portal_notices WHERE id=90001")
                conn.execute("DELETE FROM admin_notifications WHERE id=90001")


def test_private_chat_and_read_receipts():
    url = "/api/v1/portal"
    with TestClient(app) as client:
        assert client.get(url).status_code == 401
        login(client, "buyer")
        assert client.post(url + "/chat", json={"body": "  "}).status_code == 400
        assert client.post(url + "/chat", json={"body": "Apakah helm tersedia?"}).status_code == 201
        login(client, "admin")
        thread = client.get(url).json()["threads"][0]
        assert thread["unread"] == 1
        customer = thread["customer"]
        messages = client.get(url, params={"customer": customer, "chat": True}).json()["messages"]
        assert messages[-1]["body"] == "Apakah helm tersedia?"
        client.post(url + "/chat/read", params={"customer": customer, "through": messages[-1]["id"]})
        assert client.get(url).json()["threads"][0]["unread"] == 0
        assert client.post(url + "/chat", json={"customer": customer, "body": "Ya."}).status_code == 201
        login(client, "other")
        assert client.get(url, params={"customer": customer, "chat": True}).status_code == 403
        assert client.post(url + "/chat", json={"customer": customer, "body": "Tes"}).status_code == 403
        assert not client.get(url).json()["threads"]
        login(client, "buyer")
        inbox = client.get(url + "?chat=true").json()
        assert inbox["messages"][-1]["body"] == "Ya."
        assert inbox["threads"][0]["unread"] == 1


def test_private_documents_and_manual_review():
    buf = BytesIO()
    Image.new("RGB", (40, 40), "orange").save(buf, "PNG")
    photo = ("sample.png", buf.getvalue(), "image/png")
    files = {"identity_photo": photo, "licence_photo": photo}
    url = "/api/v1/documents"
    with TestClient(app) as client:
        login(client, "buyer")
        upload = client.get("/dokumen")
        assert upload.status_code == 200
        assert "Foto diri memegang KTP" in upload.text
        assert "Foto kartu saja akan ditolak" in upload.text
        assert client.get("/admin/dokumen").status_code == 403
        panel = "/api/v1/admin/documents/review-panel"
        assert client.get(panel).status_code == 403
        fields = {"kind": "local", "licence": "SIM C"}
        assert client.post(url, data=fields, files=files).status_code == 422
        fields["address"] = "Jalan Contoh 10, Denpasar, Bali"
        assert client.post(url, data=fields, files=dict(files, identity_photo=("a.png", b"bad"))).status_code == 422
        assert client.post(url, data=fields, files=files).status_code == 200
        with get_read_connection() as conn:
            old = conn.execute("SELECT id FROM rental_documents").fetchone()[0]
        fields.update(kind="foreign", licence="Internasional")
        assert client.post(url, data=fields, files=files).status_code == 422
        assert client.post(url, data=fields, files=dict(files, passport=photo, boarding=photo)).status_code == 200
        assert "Foto diri memegang ID luar negeri" in client.get("/dokumen").text
        with get_read_connection() as conn:
            doc = conn.execute("SELECT id,address FROM rental_documents").fetchone()
            assert not doc["address"]
        item = "/api/v1/admin/documents/" + str(doc["id"])
        pending = "/api/v1/admin/documents/pending"
        assert client.get(pending).status_code == 403
        assert client.get(item + "/passport").status_code == 403
        login(client, "admin")
        queue = client.get(pending).json()
        assert [r["id"] for r in queue] == [doc["id"]]
        assert queue[0]["kind"] == "foreign" and queue[0]["submitted_wita"]
        assert client.post("/api/v1/admin/notifications/read-all").status_code == 200
        assert client.get(pending).json() == queue
        assert client.get("/admin/dokumen").url.path == "/admin/dashboard"
        assert client.get("/api/v1/portal").json()["pending_documents"] == 1
        review_html = client.get(panel).text
        assert "Foto diri memegang ID luar negeri" in review_html
        assert item + "/passport" in review_html and item + "/boarding" in review_html
        assert "<html" not in review_html
        assert client.get(item + "/passport").content.startswith(b"\xff\xd8")
        assert client.post(f"/api/v1/admin/documents/{old}", json={"status": "Valid"}).status_code == 409
        assert client.post(item, json={"status": "Ditolak"}).status_code == 422
        assert client.post(item, json={"status": "Ditolak", "note": "Foto buram"}).status_code == 200
        assert client.get(pending).json() == []
        login(client, "buyer")
        assert "Foto buram" in client.get("/dokumen").text
        assert client.get("/api/v1/portal").json()["document"] == "Ditolak"
        fields.update(kind="local", licence="SIM C")
        assert client.post(url, data=fields, files=files).status_code == 200
        with get_read_connection() as conn:
            new_id = conn.execute("SELECT id FROM rental_documents").fetchone()[0]
        login(client, "admin")
        assert "Foto diri memegang KTP" in client.get(panel).text
        reviewed = client.post(f"/api/v1/admin/documents/{new_id}", json={"status": "Valid"})
        assert reviewed.status_code == 200
        assert client.get("/api/v1/portal").json()["pending_documents"] == 0
        assert client.get(pending).json() == []
        login(client, "buyer")
        inbox = client.get("/api/v1/portal").json()
        assert inbox["document"] == "Valid"
        assert client.post("/api/v1/portal/chat", json={"body": "Cek verifikasi"}).status_code == 201
        assert client.get("/api/v1/portal").json()["threads"][0]["verified"]
        assert 'id="account-document"' in client.get("/profil").text
        year = date.today().year + 2
        result = client.post("/api/v1/bookings", json={
            "customer_name": "Krishna_KC", "customer_email": "krishna_kc@baliride.id",
            "customer_phone": "081234567891", "motor_id": 2, "pickup_location_id": 1,
            "start_date": f"{year}-06-10", "end_date": f"{year}-06-12",
            "payment_method": "E-Wallet", "payment_channel": "GoPay",
        })
        assert result.status_code == 201, result.text
        assert result.json()["booking"]["document_status"] == "Valid"
        login(client, "admin")
        assert client.get("/api/v1/portal").json()["threads"][0]["verified"]
        assert any(n["message"] == "Dokumen Anda Valid." for n in inbox["notices"])
        reset = f"{url}/{new_id}/debug-reset"
        login(client, "other")
        assert client.post(reset).status_code == 409
        login(client, "buyer")
        assert reset in client.get("/dokumen").text
        assert client.post(reset).json() == {"status": "Belum diajukan"}
        assert client.post(reset).status_code == 409
        assert reset not in client.get("/dokumen").text
        after = client.get("/api/v1/portal").json()
        assert after["document"] == "Belum diajukan"
        assert not after["threads"][0]["verified"]
        with get_read_connection() as conn:
            assert not conn.execute("SELECT 1 FROM rental_documents WHERE customer=?", (after["account"],)).fetchone()
        login(client, "admin")
        assert not client.get("/api/v1/portal").json()["threads"][0]["verified"]
        assert client.get(f"/api/v1/admin/documents/{new_id}/identity_photo").status_code == 404
        login(client, "buyer")
        assert client.post(url, data=fields, files=files).status_code == 200
        assert client.post(reset).status_code == 409
        assert client.get("/api/v1/portal").json()["document"] == "Menunggu Validasi"
        with get_read_connection() as conn:
            latest = conn.execute("SELECT id FROM rental_documents WHERE customer=?", (after["account"],)).fetchone()[0]
        assert client.post(f"{url}/{latest}/debug-reset").status_code == 200
        login(client, "admin")
        assert client.get(pending).json() == []


def test_status_and_return_reminders():
    with TestClient(app) as client:
        login(client, "buyer")
        with get_write_connection() as conn:
            conn.execute("""INSERT INTO bookings(booking_code,user_id,motor_id,pickup_location_id,
                         start_date,end_date,duration_days,daily_rate_snapshot,total_cost,status)
                         SELECT 'PORTAL-TEST',id,1,1,date('now','+8 hours'),date('now','+8 hours','+1 day'),
                         1,100000,100000,'Menunggu' FROM users WHERE email='krishna_kc@baliride.id'""")
        try:
            for status in ("Dikonfirmasi", "Berjalan", "Dibatalkan"):
                with get_write_connection() as conn:
                    conn.execute("UPDATE bookings SET status=? WHERE booking_code='PORTAL-TEST'", (status,))
                notices = client.get("/api/v1/portal").json()["notices"]
                assert any(status in n["message"] and "PORTAL-TEST" in n["message"] for n in notices)
                assert any("PORTAL-TEST" in n["message"] and "besok" in n["message"]
                           for n in notices) == (status != "Dibatalkan")
                assert client.post("/api/v1/portal/read").status_code == 200
                assert client.get("/api/v1/portal").json()["unread"] == 0
        finally:
            with get_write_connection() as conn:
                conn.execute("DELETE FROM bookings WHERE booking_code='PORTAL-TEST'")


def test_language_picker_is_shared_but_only_visitors_and_buyers_get_guides():
    routes = {
        "visitor": ("/login",),
        "buyer": ("/katalog", "/katalog/1", "/pemesanan", "/profil", "/dokumen", "/pengaturan",
                  "/sewa?motor_id=2", "/sewa/pembayaran/BR-20261201-001", "/sewa/selesai/BR-20261201-001"),
        "admin": ("/admin/dashboard", "/admin/masukan", "/admin/armada", "/admin/armada/tambah",
                  "/admin/armada/1/edit", "/admin/dokumen", "/admin/profil"),
    }
    with TestClient(app) as client:
        for role, paths in routes.items():
            if role != "visitor":
                login(client, role)
            for path in paths:
                page = client.get(path)
                assert page.status_code == 200, path
                assert page.text.count('id="catalog-language"') == 1, path
                assert page.text.count('/static/js/i18n_labels.js') == 1, path
                assert page.text.count('/static/js/catalog_language.js') == 1, path
                expected_guides = 0 if role == "admin" else 1
                assert page.text.count('id="page-guide"') == expected_guides, path
                assert page.text.count('/static/js/guide.js') == expected_guides, path
                assert page.text.count('id="ride-settings"') == int(role == "buyer"), path
