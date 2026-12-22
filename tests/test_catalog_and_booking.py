"""Automated tests for Feature 11 (Catalog & Search), Feature 12 (Booking & Rental), Notifications, and Confirmations."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.database import get_write_connection
from main import app


def _login_buyer(client: TestClient) -> None:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "krishna_kc@baliride.id", "password": "PembeliBali2026!"},
    )
    assert res.status_code == 200, res.text


def _login_admin(client: TestClient) -> None:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@baliride.id", "password": "AdminBali2026!"},
    )
    assert res.status_code == 200, res.text


def test_catalog_and_booking_pages_render_with_security_headers():
    with TestClient(app) as client:
        _login_buyer(client)

        cat_res = client.get("/katalog")
        assert cat_res.status_code == 200
        assert "Katalog &amp; Pencarian Armada Motor" in cat_res.text
        assert "Krishna_KC" in cat_res.text
        assert "/admin/dashboard" not in cat_res.text
        assert cat_res.headers.get("X-Content-Type-Options") == "nosniff"
        assert cat_res.headers.get("X-Frame-Options") == "DENY"
        assert "Content-Security-Policy" in cat_res.headers

        book_res = client.get("/pemesanan")
        assert book_res.status_code == 200
        assert "Pemesanan Saya" in book_res.text
        assert "orders-card-list" in book_res.text
        assert "/admin/dashboard" not in book_res.text
        assert book_res.headers.get("X-Frame-Options") == "DENY"

        checkout_res = client.get("/sewa", params={"motor_id": 2})
        assert checkout_res.status_code == 200
        assert "1. Detail Unit &amp; Jadwal Penyewaan" in checkout_res.text
        assert 'data-preselected-motor="2"' in checkout_res.text
        assert "/admin/dashboard" not in checkout_res.text

        profile_res = client.get("/profil")
        assert profile_res.status_code == 200
        assert "Profil Saya" in profile_res.text
        assert "Krishna_KC" in profile_res.text
        assert "/admin/dashboard" not in profile_res.text


def test_catalog_search_filters_and_date_availability():
    with TestClient(app) as client:
        _login_buyer(client)

        fleet = client.get("/api/v1/motors").json()["items"]
        assert len(fleet) >= 28
        for motor in fleet:
            assert motor["description_en"] and motor["description_en"] != motor["description"]
        detail = client.get("/api/v1/motors/19").json()
        assert "collector condition" in detail["description_en"]
        assert "kondisi kolektor" in detail["description"]

        filters_res = client.get("/api/v1/motors/filters")
        assert filters_res.status_code == 200
        filters_data = filters_res.json()
        assert len(filters_data["categories"]) >= 4
        assert filters_data["min_daily_rate"] > 0

        vario_res = client.get("/api/v1/motors", params={"search": "Vario"})
        assert vario_res.status_code == 200
        assert vario_res.json()["total"] >= 1
        assert any("Vario" in m["model"] for m in vario_res.json()["items"])

        manual_res = client.get("/api/v1/motors", params={"transmission": "Manual"})
        assert manual_res.status_code == 200
        manual_items = manual_res.json()["items"]
        assert len(manual_items) >= 1
        assert all(m["transmission"] == "Manual" for m in manual_items)

        sqli_res = client.get("/api/v1/motors", params={"search": "' OR '1'='1'; DROP TABLE motors; --"})
        assert sqli_res.status_code == 200
        assert sqli_res.json()["total"] == 0

        date_res = client.get(
            "/api/v1/motors",
            params={"start_date": "2026-12-02", "end_date": "2026-12-03"},
        )
        assert date_res.status_code == 200
        motor_1 = next(m for m in date_res.json()["items"] if m["id"] == 1)
        assert motor_1["available_for_dates"] is False

        detail_res = client.get("/api/v1/motors/1")
        assert detail_res.status_code == 200
        assert len(detail_res.json()["booked_ranges"]) >= 1

        assert client.get("/api/v1/motors/999999").status_code == 404


@pytest.fixture
def verified_buyer():
    with TestClient(app) as client:
        _login_buyer(client)
        uid = client.get("/api/v1/portal").json()["account"]
        with get_write_connection() as conn:
            doc_id = conn.execute("""INSERT INTO rental_documents
                (customer,kind,licence,address,identity_photo,licence_photo,status)
                VALUES (?, 'local', 'SIM C', 'Denpasar', X'01', X'02', 'Valid')""", (uid,)).lastrowid
        try:
            yield doc_id
        finally:
            with get_write_connection() as conn:
                conn.execute("DELETE FROM rental_documents WHERE id=?", (doc_id,))


def test_booking_requires_approved_documents(verified_buyer):
    with TestClient(app) as client:
        _login_buyer(client)
        payload = dict(customer_name="Krishna_KC", customer_email="krishna_kc@baliride.id",
                       customer_phone="081234567891", motor_id=7, pickup_location_id=1,
                       start_date=f"{date.today().year + 1}-01-15", end_date=f"{date.today().year + 1}-01-17")
        for status, warning in [("Menunggu Validasi", "diperiksa"), ("Ditolak", "ditolak"), (None, "Ajukan")]:
            with get_write_connection() as conn:
                if status:
                    conn.execute("UPDATE rental_documents SET status=? WHERE id=?", (status, verified_buyer))
                else:
                    conn.execute("DELETE FROM rental_documents WHERE id=?", (verified_buyer,))
                count = conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
            response = client.post("/api/v1/bookings", json=payload)
            assert response.status_code == 403, response.text
            assert warning in response.json()["error"]["message"]
            with get_write_connection() as conn:
                assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == count


def test_booking_create_notify_and_cancel_unconfirmed(verified_buyer):
    created_code = None

    with TestClient(app) as client:
        try:
            _login_buyer(client)

            loc_res = client.get("/api/v1/pickup-locations")
            assert loc_res.status_code == 200
            assert len(loc_res.json()) >= 4

            bad_dates = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 7,
                    "pickup_location_id": 1,
                    "start_date": f"{date.today().year + 1}-01-15",
                    "end_date": f"{date.today().year + 1}-01-15",
                },
            )
            assert bad_dates.status_code == 422
            assert bad_dates.json()["error"]["code"] == "VALIDATION_ERROR"

            maint_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 6,
                    "pickup_location_id": 1,
                    "start_date": f"{date.today().year + 1}-01-10",
                    "end_date": f"{date.today().year + 1}-01-12",
                },
            )
            assert maint_res.status_code == 409

            conflict_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 2,
                    "pickup_location_id": 1,
                    "start_date": "2026-12-03",
                    "end_date": "2026-12-05",
                },
            )
            assert conflict_res.status_code == 409
            assert "BR-" not in conflict_res.text

            # Valid booking creation (motor 7: CRF 150L, 175000/day x 3 days = 525000)
            create_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 7,
                    "pickup_location_id": 2,
                    "start_date": f"{date.today().year + 1}-01-10",
                    "end_date": f"{date.today().year + 1}-01-13",
                    "notes": "Butuh 2 helm SNI",
                },
            )
            assert create_res.status_code == 201
            created = create_res.json()["booking"]
            created_code = created["booking_code"]
            assert created["total_cost"] == 525000
            assert created["status"] == "Menunggu"
            assert created["can_auto_cancel"] is True

            assert client.request(
                "DELETE", "/api/v1/profile", json={"confirmation": "HAPUS"}
            ).status_code == 409

            # Wrong email cannot cancel -> 403
            wrong_cancel = client.post(
                f"/api/v1/bookings/{created_code}/cancel",
                json={"customer_email": "orang.lain@example.com"},
            )
            assert wrong_cancel.status_code == 403

            # Unconfirmed booking CAN be cancelled -> emits PEMBATALAN notification for admin
            ok_cancel = client.post(
                f"/api/v1/bookings/{created_code}/cancel",
                json={"customer_email": "krishna_kc@baliride.id", "reason": "Ubah rencana"},
            )
            assert ok_cancel.status_code == 200
            assert ok_cancel.json()["status"] == "Dibatalkan"

            from app.controllers.bookings import _generate_booking_code
            with get_write_connection() as conn:
                # Simulate a cancellation recorded before the fleet had photos.
                conn.execute("""UPDATE audit_logs SET details = json_set(details, '$.motor_cover_image', NULL)
                                WHERE action = 'CANCEL_AND_DELETE_BOOKING' AND details LIKE ?""",
                             (f"%{created_code}%",))
                conn.execute("""INSERT INTO audit_logs(action, target_table, target_id, ip_address, details)
                                VALUES ('CANCEL_AND_DELETE_BOOKING', 'bookings', '1', 'test', 'Pembatalan lama')""")
                assert _generate_booking_code(conn) != created_code
            history = client.get("/api/v1/bookings").json()["items"]
            archived = next(b for b in history if b["booking_code"] == created_code)
            assert archived["motor_cover_image"] == created["motor_cover_image"]
            assert client.get(archived["motor_cover_image"]).status_code == 200

            # Verify admin receives both PESANAN_BARU and PEMBATALAN alerts
            _login_admin(client)
            dash_res = client.get("/api/v1/admin/dashboard", params={"search": created_code})
            assert dash_res.status_code == 200
            dash_data = dash_res.json()
            assert any(b["booking_code"] == created_code and b["status"] == "Dibatalkan" for b in dash_data["recent_bookings"])
            notif_types = {n["event_type"] for n in dash_data["notifications"] if n["booking_code"] == created_code}
            assert "PESANAN_BARU" in notif_types
            assert "PEMBATALAN" in notif_types
        finally:
            if created_code:
                with get_write_connection() as conn:
                    conn.execute("DELETE FROM bookings WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM admin_notifications WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM audit_logs WHERE details LIKE ?", (f"%{created_code}%",))


def test_admin_confirm_disewa_locks_auto_cancel_and_reschedule_approval(verified_buyer, monkeypatch):
    # Isolate this multi-role scenario from other tests' rate-limit windows.
    monkeypatch.setattr(app, "middleware_stack", None)
    created_code = None

    with TestClient(app) as client:
        try:
            # 1. Buyer creates booking on motor 7 (Tersedia)
            _login_buyer(client)
            create_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 7,
                    "pickup_location_id": 1,
                    "start_date": f"{date.today().year + 1}-04-10",
                    "end_date": f"{date.today().year + 1}-04-12",
                    "notes": "Sewa awal",
                },
            )
            assert create_res.status_code == 201
            created_code = create_res.json()["booking"]["booking_code"]

            # 2. Admin confirms booking -> booking becomes Dikonfirmasi & motor 7 becomes Disewa
            _login_admin(client)
            def queued():
                response = client.get("/api/v1/admin/action-queue")
                assert response.status_code == 200
                return next((b for b in response.json() if b["booking_code"] == created_code), None)

            assert queued()["status"] == "Menunggu"
            confirm_res = client.post(f"/api/v1/admin/bookings/{created_code}/confirm")
            assert confirm_res.status_code == 200
            confirm_data = confirm_res.json()
            assert confirm_data["booking_status"] == "Dikonfirmasi"
            assert confirm_data["motor_status"] == "Disewa"
            assert queued() is None

            # 3. Buyer CANNOT auto-cancel confirmed booking (status Disewa)
            _login_buyer(client)
            blocked_cancel = client.post(
                f"/api/v1/bookings/{created_code}/cancel",
                json={"customer_email": "krishna_kc@baliride.id", "reason": "Ingin batal"},
            )
            assert blocked_cancel.status_code == 409

            # 4. Buyer requests schedule/unit change -> enters Menunggu Konfirmasi
            change_res = client.put(
                f"/api/v1/bookings/{created_code}",
                json={
                    "motor_id": 4,
                    "pickup_location_id": 2,
                    "start_date": f"{date.today().year + 1}-04-10",
                    "end_date": f"{date.today().year + 1}-04-14",
                    "notes": "Pindah ke XMAX 4 hari",
                },
            )
            assert change_res.status_code == 200
            changed_booking = change_res.json()["booking"]
            assert changed_booking["status"] == "Menunggu"
            assert changed_booking["can_auto_cancel"] is False
            assert changed_booking["pending_change_request"] is not None
            assert changed_booking["pending_change_request"]["request_status"] == "Menunggu Konfirmasi"
            assert changed_booking["pending_change_request"]["requested_motor_id"] == 4

            # Even while pending change confirmation, previously confirmed booking cannot be auto-cancelled
            still_blocked = client.post(
                f"/api/v1/bookings/{created_code}/cancel",
                json={"customer_email": "krishna_kc@baliride.id"},
            )
            assert still_blocked.status_code == 409

            # 5. Admin sees UBAH_JADWAL warning notification and approves the change
            _login_admin(client)
            dash = client.get("/api/v1/admin/dashboard", params={"search": created_code}).json()
            assert any(
                n["booking_code"] == created_code and n["event_type"] == "UBAH_JADWAL"
                for n in dash["notifications"]
            )

            assert queued()["pending_change_request"]["requested_motor_id"] == 4
            approve_res = client.post(f"/api/v1/admin/bookings/{created_code}/change-request/approve")
            assert approve_res.status_code == 200
            assert approve_res.json()["booking_status"] == "Dikonfirmasi"
            assert approve_res.json()["motor_status"] == "Disewa"

            start_url = f"/api/v1/admin/bookings/{created_code}/start"
            assert dash["recent_bookings"][0]["payment_status"] == "Menunggu Pembayaran"
            assert client.post(start_url).status_code == 409
            _login_buyer(client)

            def rental_count():
                return client.get("/api/v1/motors/4").json()["rental_count"]

            before = rental_count()
            assert client.post(f"/api/v1/bookings/{created_code}/debug-pay").status_code == 200
            assert rental_count() == before
            _login_admin(client)
            paid = client.get("/api/v1/admin/dashboard", params={"search": created_code}).json()
            assert paid["recent_bookings"][0]["payment_status"] == "Lunas"
            assert client.post(start_url).json()["booking_status"] == "Berjalan"
            assert client.post(start_url).status_code == 409
            _login_buyer(client)
            assert rental_count() == before + 1
            _login_admin(client)
            complete_res = client.post(f"/api/v1/admin/bookings/{created_code}/complete")
            assert complete_res.status_code == 200
            assert complete_res.json()["booking_status"] == "Selesai"
            assert complete_res.json()["motor_status"] == "Tersedia"
            _login_buyer(client)
            assert rental_count() == before + 1
        finally:
            with get_write_connection() as conn:
                if created_code:
                    conn.execute("DELETE FROM bookings WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM admin_notifications WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM audit_logs WHERE details LIKE ?", (f"%{created_code}%",))
                conn.execute("UPDATE motors SET status = 'Tersedia' WHERE id IN (4, 7)")


def test_three_step_checkout_payment_and_final_summary(verified_buyer):
    created_code = None

    with TestClient(app) as client:
        try:
            _login_buyer(client)

            # Step 1 page (/sewa) has 3-step progress bar
            step1 = client.get("/sewa", params={"motor_id": 2})
            assert step1.status_code == 200
            assert "Formulir &amp; Metode Bayar" in step1.text
            assert "Pembayaran &amp; Validasi" in step1.text
            assert "Finalisasi &amp; Ringkasan" in step1.text

            # Submit booking with Indonesian E-Wallet (GoPay)
            create_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 2,
                    "pickup_location_id": 1,
                    "start_date": f"{date.today().year + 1}-06-10",
                    "end_date": f"{date.today().year + 1}-06-12",
                    "notes": "Pembayaran via GoPay",
                    "payment_method": "E-Wallet",
                    "payment_channel": "GoPay",
                },
            )
            assert create_res.status_code == 201
            booking = create_res.json()["booking"]
            created_code = booking["booking_code"]
            assert booking["payment_method"] == "E-Wallet"
            assert booking["payment_channel"] == "GoPay"
            assert booking["payment_status"] == "Menunggu Pembayaran"
            assert booking["document_status"] == "Valid"
            assert booking["payment_reference"].startswith("GOPAY-")

            # Step 2 page (/sewa/pembayaran/{code}) renders payment guide & debug button
            step2 = client.get(f"/sewa/pembayaran/{created_code}")
            assert step2.status_code == 200
            assert "debug-pay-btn" in step2.text
            assert "Validasi dokumen sewa" in step2.text

            # Trigger debug payment -> payment_status becomes Lunas
            pay_res = client.post(f"/api/v1/bookings/{created_code}/debug-pay")
            assert pay_res.status_code == 200
            paid_booking = pay_res.json()["booking"]
            assert paid_booking["payment_status"] == "Lunas"
            assert paid_booking["paid_at"] is not None
            assert paid_booking["document_status"] == "Valid"

            # Step 3 page (/sewa/selesai/{code}) renders final e-commerce receipt
            step3 = client.get(f"/sewa/selesai/{created_code}")
            assert step3.status_code == 200
            assert "E-Struk Pembayaran" in step3.text
            assert "Status Perjalanan Pesanan" in step3.text

            # Admin cannot access buyer payment or debug-pay endpoint
            _login_admin(client)
            assert client.get(f"/sewa/pembayaran/{created_code}").status_code == 403
            assert client.post(f"/api/v1/bookings/{created_code}/debug-pay").status_code == 403
        finally:
            if created_code:
                with get_write_connection() as conn:
                    conn.execute("DELETE FROM bookings WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM admin_notifications WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM audit_logs WHERE details LIKE ?", (f"%{created_code}%",))


def test_admin_orders_access_and_logout_revocation():
    with TestClient(app) as client:
        url = "/api/v1/admin/orders"
        _login_buyer(client)
        assert client.get(url).status_code == 403
        _login_admin(client)
        assert client.get(url).status_code == 200
        cookie = client.cookies["baliride_session"]
        assert client.post("/api/v1/auth/logout").status_code == 200
        client.cookies.set("baliride_session", cookie)
        assert client.get(url).status_code == 401


def test_fleet_crud_catalog_and_upload_validation():
    with TestClient(app) as client:
        url = "/api/v1/admin/motors"
        fields = dict(model="Test scooter", daily_rate=123456, status="Tersedia", description="Test")
        _login_buyer(client)
        assert client.post(url, data=fields).status_code == 403
        _login_admin(client)
        invalid = {"images": ("test.png", b"invalid", "image/png")}
        assert client.post(url, data=fields, files=invalid).status_code == 400
        created = client.post(url, data=fields)
        assert created.status_code == 201, created.text
        motor_id = created.json()["motor"]["id"]
        endpoint = f"{url}/{motor_id}"
        assert client.put(endpoint, data=dict(fields, category_id=999999)).status_code == 404
        fields.update(daily_rate=123457, status="Perawatan", description_en="English listing")
        assert client.put(endpoint, data=fields).status_code == 200
        _login_buyer(client)
        data = client.get("/api/v1/motors?min_rate=123457&max_rate=123457").json()
        assert any(m["id"] == motor_id and m["status"] == "Perawatan" for m in data["items"])
        assert client.get(f"/api/v1/motors/{motor_id}").json()["description_en"] == "English listing"
        detail = client.get(f"/katalog/{motor_id}").text
        assert "Persyaratan Sewa" in detail and "catalog-language" in detail
        _login_admin(client)
        assert client.delete(endpoint).status_code == 200
        assert client.get(endpoint).status_code == 404

def test_backup_restore_and_catalog_100(tmp_path):
    import sqlite3
    from contextlib import closing
    from time import perf_counter

    from app.config import DB_PATH
    from backup import backup

    with TestClient(app) as client:
        _login_buyer(client)
        with get_write_connection() as conn:
            count = conn.execute("SELECT COUNT(*) FROM motors").fetchone()[0]
            conn.executemany(
                """INSERT INTO motors (category_id, plate_number, brand, model, year, cc, transmission, daily_rate)
                   SELECT category_id, ?, brand, model, year, cc, transmission, daily_rate FROM motors LIMIT 1""",
                [(f"TEST-{i}",) for i in range(count, 100)],
            )
        try:
            start = perf_counter()
            result = client.get("/api/v1/motors")
            assert len(result.json()["items"]) == 100
            elapsed = perf_counter() - start
            print(f"100 motors API: {elapsed:.3f}s")
            assert elapsed < 3
            archive = backup(DB_PATH, tmp_path / "archives")
            restored = tmp_path / "restored.db"
            with closing(sqlite3.connect(archive)) as src, closing(sqlite3.connect(restored)) as dst:
                src.backup(dst)
                assert dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                assert dst.execute("SELECT COUNT(*) FROM motors").fetchone()[0] == 100
        finally:
            with get_write_connection() as conn:
                conn.execute("DELETE FROM motors WHERE plate_number LIKE 'TEST-%'")
