"""Automated tests for Feature 11 (Catalog & Search) and Feature 12 (Booking & Rental)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.database import get_write_connection
from main import app


def test_catalog_and_booking_pages_render_with_security_headers():
    with TestClient(app) as client:
        cat_res = client.get("/katalog")
        assert cat_res.status_code == 200
        assert "Katalog &amp; Pencarian Armada Motor" in cat_res.text
        assert cat_res.headers.get("X-Content-Type-Options") == "nosniff"
        assert cat_res.headers.get("X-Frame-Options") == "DENY"
        assert "Content-Security-Policy" in cat_res.headers

        book_res = client.get("/pemesanan", params={"motor_id": 2})
        assert book_res.status_code == 200
        assert "Pemesanan &amp; Penyewaan Motor" in book_res.text
        assert 'data-preselected-motor="2"' in book_res.text
        assert book_res.headers.get("X-Frame-Options") == "DENY"


def test_catalog_search_filters_and_date_availability():
    with TestClient(app) as client:
        filters_res = client.get("/api/v1/motors/filters")
        assert filters_res.status_code == 200
        filters_data = filters_res.json()
        assert len(filters_data["categories"]) >= 4
        assert filters_data["min_daily_rate"] > 0

        # Search by keyword
        vario_res = client.get("/api/v1/motors", params={"search": "Vario"})
        assert vario_res.status_code == 200
        vario_data = vario_res.json()
        assert vario_data["total"] >= 1
        assert any("Vario" in m["model"] for m in vario_data["items"])

        # Filter by transmission Manual
        manual_res = client.get("/api/v1/motors", params={"transmission": "Manual"})
        assert manual_res.status_code == 200
        manual_items = manual_res.json()["items"]
        assert len(manual_items) >= 1
        assert all(m["transmission"] == "Manual" for m in manual_items)

        # SQL injection attempt must safely yield 0 matches
        sqli_res = client.get("/api/v1/motors", params={"search": "' OR '1'='1'; DROP TABLE motors; --"})
        assert sqli_res.status_code == 200
        assert sqli_res.json()["total"] == 0

        # Date overlap check: Motor 1 has Berjalan booking 2026-12-01..2026-12-04
        date_res = client.get(
            "/api/v1/motors",
            params={"start_date": "2026-12-02", "end_date": "2026-12-03"},
        )
        assert date_res.status_code == 200
        motor_1 = next(m for m in date_res.json()["items"] if m["id"] == 1)
        assert motor_1["available_for_dates"] is False

        # Detail endpoint
        detail_res = client.get("/api/v1/motors/1")
        assert detail_res.status_code == 200
        assert len(detail_res.json()["booked_ranges"]) >= 1

        not_found_res = client.get("/api/v1/motors/999999")
        assert not_found_res.status_code == 404


def test_booking_validation_conflict_creation_and_cancellation():
    test_email = "pytest.wisatawan@example.com"
    created_code = None

    with TestClient(app) as client:
        try:
            # Pickup locations available
            loc_res = client.get("/api/v1/pickup-locations")
            assert loc_res.status_code == 200
            assert len(loc_res.json()) >= 4

            # Invalid date range (end <= start) -> 422
            bad_dates = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Budi Santoso",
                    "customer_email": test_email,
                    "customer_phone": "081234567899",
                    "motor_id": 7,
                    "pickup_location_id": 1,
                    "start_date": "2027-01-15",
                    "end_date": "2027-01-15",
                },
            )
            assert bad_dates.status_code == 422
            assert bad_dates.json()["error"]["code"] == "VALIDATION_ERROR"

            # Motor in maintenance (id=6, PCX 160) -> 409
            maint_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Budi Santoso",
                    "customer_email": test_email,
                    "customer_phone": "081234567899",
                    "motor_id": 6,
                    "pickup_location_id": 1,
                    "start_date": "2027-01-10",
                    "end_date": "2027-01-12",
                },
            )
            assert maint_res.status_code == 409

            # Conflict with existing booking on motor 2 (2026-12-02..2026-12-04) -> 409
            conflict_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Budi Santoso",
                    "customer_email": test_email,
                    "customer_phone": "081234567899",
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
                    "customer_name": "Budi Santoso",
                    "customer_email": test_email,
                    "customer_phone": "081234567899",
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
            assert created["duration_days"] == 3
            assert created["daily_rate_snapshot"] == 175000
            assert created["total_cost"] == 525000
            assert created["status"] == "Menunggu"

            # Verify visible in booking lookup and admin dashboard
            lookup_res = client.get(f"/api/v1/bookings/{created_code}")
            assert lookup_res.status_code == 200
            assert lookup_res.json()["customer_email"] == test_email

            dash_res = client.get("/api/v1/admin/dashboard", params={"search": created_code})
            assert dash_res.status_code == 200
            assert len(dash_res.json()["recent_bookings"]) == 1

            # Wrong email cannot cancel -> 403
            wrong_cancel = client.post(
                f"/api/v1/bookings/{created_code}/cancel",
                json={"customer_email": "orang.lain@example.com"},
            )
            assert wrong_cancel.status_code == 403

            # Correct email cancels -> 200
            ok_cancel = client.post(
                f"/api/v1/bookings/{created_code}/cancel",
                json={"customer_email": test_email, "reason": "Ubah rencana"},
            )
            assert ok_cancel.status_code == 200
            assert ok_cancel.json()["status"] == "Dibatalkan"
        finally:
            # Keep local data/rental_motor_bali.db clean of test artifacts
            with get_write_connection() as conn:
                if created_code:
                    conn.execute("DELETE FROM bookings WHERE booking_code = ?", (created_code,))
                user_row = conn.execute(
                    "SELECT id FROM users WHERE email = ?", (test_email,)
                ).fetchone()
                if user_row is not None:
                    uid = user_row["id"]
                    conn.execute("DELETE FROM audit_logs WHERE user_id = ?", (uid,))
                    conn.execute("DELETE FROM users WHERE id = ?", (uid,))


def test_buyer_navbar_krishna_kc_and_booking_update_delete():
    created_code = None
    with TestClient(app) as client:
        cat_html = client.get("/katalog").text
        assert "Krishna_KC" in cat_html
        assert "/pemesanan" in cat_html
        assert "/admin/dashboard" not in cat_html

        book_html = client.get("/pemesanan").text
        assert "Krishna_KC" in book_html
        assert "/katalog" in book_html
        assert "/admin/dashboard" not in book_html

        try:
            # 1. Create booking as Krishna_KC
            create_res = client.post(
                "/api/v1/bookings",
                json={
                    "customer_name": "Krishna_KC",
                    "customer_email": "krishna_kc@baliride.id",
                    "customer_phone": "081234567891",
                    "motor_id": 2,
                    "pickup_location_id": 1,
                    "start_date": "2027-03-10",
                    "end_date": "2027-03-12",
                    "notes": "Demo awal",
                },
            )
            assert create_res.status_code == 201
            created_code = create_res.json()["booking"]["booking_code"]

            # 2. Update booking (change motor & duration -> cost recalculated)
            update_res = client.put(
                f"/api/v1/bookings/{created_code}",
                json={
                    "motor_id": 7,
                    "pickup_location_id": 2,
                    "start_date": "2027-03-10",
                    "end_date": "2027-03-14",
                    "notes": "Diubah ke CRF 4 hari",
                },
            )
            assert update_res.status_code == 200
            updated = update_res.json()
            assert updated["motor_id"] == 7
            assert updated["duration_days"] == 4
            assert updated["total_cost"] == 4 * 175000
            assert updated["notes"] == "Diubah ke CRF 4 hari"

            # 3. Cancel booking (deletes from DB, returns Dibatalkan snapshot for UI history)
            cancel_res = client.post(
                f"/api/v1/bookings/{created_code}/cancel",
                json={"customer_email": "krishna_kc@baliride.id", "reason": "Batal demo"},
            )
            assert cancel_res.status_code == 200
            assert cancel_res.json()["status"] == "Dibatalkan"

            # Verify it is deleted from bookings table (direct lookup returns 404)
            get_after = client.get(f"/api/v1/bookings/{created_code}")
            assert get_after.status_code == 404

            # Verify it STILL appears as Dibatalkan history in both buyer list & admin dashboard
            buyer_hist = client.get("/api/v1/bookings", params={"search": created_code})
            assert buyer_hist.status_code == 200
            assert any(b["booking_code"] == created_code and b["status"] == "Dibatalkan" for b in buyer_hist.json()["items"])

            admin_hist = client.get("/api/v1/admin/dashboard", params={"search": created_code})
            assert admin_hist.status_code == 200
            assert any(b["booking_code"] == created_code and b["status"] == "Dibatalkan" for b in admin_hist.json()["recent_bookings"])
        finally:
            if created_code:
                with get_write_connection() as conn:
                    conn.execute("DELETE FROM bookings WHERE booking_code = ?", (created_code,))
                    conn.execute("DELETE FROM audit_logs WHERE details LIKE ?", (f"%{created_code}%",))
