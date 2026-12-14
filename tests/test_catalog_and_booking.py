"""Automated tests for Feature 11 (Catalog & Search), Feature 12 (Booking & Rental), Notifications, and Confirmations."""

from __future__ import annotations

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


def test_booking_create_notify_and_cancel_unconfirmed():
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
                    "start_date": "2027-01-15",
                    "end_date": "2027-01-15",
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
                    "start_date": "2027-01-10",
                    "end_date": "2027-01-12",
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

            # Valid booking creation (motor 7: CRF 150L, 175000/day x 3 days = 525000)
            create_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 7,
                    "pickup_location_id": 2,
                    "start_date": "2027-01-10",
                    "end_date": "2027-01-13",
                    "notes": "Butuh 2 helm SNI",
                },
            )
            assert create_res.status_code == 201
            created = create_res.json()["booking"]
            created_code = created["booking_code"]
            assert created["total_cost"] == 525000
            assert created["status"] == "Menunggu"
            assert created["can_auto_cancel"] is True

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


def test_admin_confirm_disewa_locks_auto_cancel_and_reschedule_approval():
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
                    "start_date": "2027-04-10",
                    "end_date": "2027-04-12",
                    "notes": "Sewa awal",
                },
            )
            assert create_res.status_code == 201
            created_code = create_res.json()["booking"]["booking_code"]

            # 2. Admin confirms booking -> booking becomes Dikonfirmasi & motor 7 becomes Disewa
            _login_admin(client)
            confirm_res = client.post(f"/api/v1/admin/bookings/{created_code}/confirm")
            assert confirm_res.status_code == 200
            confirm_data = confirm_res.json()
            assert confirm_data["booking_status"] == "Dikonfirmasi"
            assert confirm_data["motor_status"] == "Disewa"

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
                    "start_date": "2027-04-10",
                    "end_date": "2027-04-14",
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

            approve_res = client.post(f"/api/v1/admin/bookings/{created_code}/change-request/approve")
            assert approve_res.status_code == 200
            assert approve_res.json()["booking_status"] == "Dikonfirmasi"
            assert approve_res.json()["motor_status"] == "Disewa"

            # Complete rental -> motor returns to Tersedia
            complete_res = client.post(f"/api/v1/admin/bookings/{created_code}/complete")
            assert complete_res.status_code == 200
            assert complete_res.json()["booking_status"] == "Selesai"
            assert complete_res.json()["motor_status"] == "Tersedia"
        finally:
            with get_write_connection() as conn:
                if created_code:
                    conn.execute("DELETE FROM bookings WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM admin_notifications WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM audit_logs WHERE details LIKE ?", (f"%{created_code}%",))
                conn.execute("UPDATE motors SET status = 'Tersedia' WHERE id IN (4, 7)")


def test_three_step_checkout_payment_and_final_summary():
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
                    "start_date": "2027-06-10",
                    "end_date": "2027-06-12",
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
            assert "Dokumen Tervalidasi (Sementara)" in step2.text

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
