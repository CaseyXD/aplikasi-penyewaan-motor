"""Settings, verification and private history on the temporary test database."""
import pytest
from fastapi.testclient import TestClient

from app.database import get_write_connection
from main import app

SETTINGS = "/api/v1/settings"
PASSWORD = "TestSettings2026!"
PROFILE = {"full_name": "Test Settings", "email": "prefs@example.com", "phone": "081234567888"}


@pytest.fixture
def customer(monkeypatch):
    monkeypatch.setattr(app, "middleware_stack", None)
    with TestClient(app) as client:
        response = client.post("/api/v1/auth/register", json={**PROFILE, "password": PASSWORD},
                               headers={"User-Agent": "Mozilla/5.0 (Android 12) Chrome/100"})
        assert response.status_code == 201
        uid = response.json()["user"]["id"]
        try:
            yield client, uid
        finally:
            with get_write_connection() as db:
                db.execute("DELETE FROM users WHERE id=?", (uid,))


def test_only_buyers_have_settings():
    with TestClient(app) as client:
        assert client.get("/pengaturan", follow_redirects=False).headers["location"] == "/login"
        assert client.patch(SETTINGS, json={"guides_enabled": False}).status_code == 401
        assert client.get(SETTINGS + "/history/activity").status_code == 401
        client.post("/api/v1/auth/login", json={"email": "admin@baliride.id", "password": "AdminBali2026!"})
        assert client.get("/pengaturan").status_code == 403
        assert client.patch(SETTINGS, json={"guides_enabled": False}).status_code == 403
        assert client.get(SETTINGS + "/history/logins").status_code == 403


def test_preferences_are_persistent_and_private(customer):
    client, uid = customer
    page = client.get("/pengaturan")
    assert "no-store" in page.headers["cache-control"]
    security = page.text.split('data-view="security"')[1].split("</section>")[0]
    assert security.count('class="setting-row"') == 3
    assert all(label in security for label in ("Metode Verifikasi", "Periksa Aktivitas Akun", "Riwayat Log In"))
    assert 'data-enabled="1"' in client.get("/katalog").text
    address = "Jalan Contoh 21, Denpasar"
    assert client.patch(SETTINGS, json={"guides_enabled": False, "payment_method": "QRIS", "pickup_id": 2,
                                        "address": address, "show_badges": False}).is_success
    assert client.patch(SETTINGS, json={"hide_name": True}).is_success
    for invalid in ({"user_id": uid}, {"card_number": "123"}, {"address": "short"}, {"pickup_id": 999999},
                    {"guides_enabled": "yes"}, {"payment_method": "other"}, {"rating": 6}):
        assert client.patch(SETTINGS, json=invalid).status_code == 422
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={"email": PROFILE["email"], "password": PASSWORD})
    form = client.get("/sewa").text
    assert 'data-enabled="0"' in form and 'data-payment="QRIS"' in form and 'data-pickup="2"' in form
    assert 'data-badges="0"' in form and 'data-hide-name="1"' in form
    assert address in client.get("/dokumen").text
    client.post("/api/v1/auth/login", json={"email": "made.wijaya@example.com", "password": "Wisatawan2026!"})
    assert 'data-enabled="1"' in client.get("/sewa").text
    assert address not in client.get("/pengaturan").text
    assert address not in client.get("/dokumen").text


def test_verification_checks_password_at_save_and_delete(customer):
    client, _ = customer
    assert client.patch(SETTINGS, json={"verify_changes": True}).status_code == 403
    assert client.patch(SETTINGS, json={"verify_changes": True, "current_password": PASSWORD}).is_success
    assert 'id="profile-current-password"' in client.get("/profil").text
    assert client.patch(SETTINGS, json={"verify_changes": False, "current_password": "wrong"}).status_code == 403
    assert client.put("/api/v1/profile", json=PROFILE).status_code == 403
    assert client.request("DELETE", "/api/v1/profile", json={"confirmation": "HAPUS"}).status_code == 403
    assert client.put("/api/v1/profile", json={**PROFILE, "current_password": PASSWORD}).is_success
    assert client.patch(SETTINGS, json={"verify_changes": False, "current_password": PASSWORD}).is_success
    assert 'id="profile-current-password"' not in client.get("/profil").text


def test_account_history_scope_age_devices_and_pagination(customer):
    client, uid = customer
    assert client.post("/api/v1/auth/login", json={"email": PROFILE["email"], "password": "wrong-pass"}).status_code == 401
    with get_write_connection() as db:
        db.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address,details,created_at)
                      VALUES (?, 'LOGIN_SUCCESS','users','1','example','private',datetime('now','-31 days'))""", (uid,))
        db.executemany("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address)
                          VALUES (?, 'UPDATE_PROFILE','users','1','example')""", [(uid,)] * 20)
    first = client.get(SETTINGS + "/history/activity").json()
    assert first["more"] and len(first["items"]) == 20
    last = client.get(SETTINGS + "/history/activity", params={"before": first["items"][-1]["id"]}).json()
    assert not last["more"]
    assert [item["action"] for item in last["items"]] == ["LOGIN_FAILED", "REGISTER_BUYER"]
    logins = client.get(SETTINGS + "/history/logins").json()["items"]
    assert [item["device"] for item in logins] == ["", "Chrome · Android"]
    assert all(set(item) == {"id", "action", "time_wita", "device"} for item in logins)


def test_chat_block_is_reversible(customer):
    client, uid = customer
    assert client.patch(SETTINGS, json={"block_chat": True}).is_success
    assert client.post("/api/v1/portal/chat", json={"body": "Hello"}).status_code == 403
    client.post("/api/v1/auth/login", json={"email": "admin@baliride.id", "password": "AdminBali2026!"})
    assert client.post("/api/v1/portal/chat", json={"customer": uid, "body": "Hello"}).status_code == 403
    client.post("/api/v1/auth/login", json={"email": PROFILE["email"], "password": PASSWORD})
    assert client.patch(SETTINGS, json={"block_chat": False}).is_success
    assert client.post("/api/v1/portal/chat", json={"body": "Hello"}).status_code == 201


FEEDBACK = SETTINGS + "/feedback"
SURVEY = {"search": 4, "information": 3, "speed": 2, "booking": None, "overall": 5}
REPORT = {"category": "Gangguan teknis", "description": "  Pencarian <lambat> di ponsel.  "}


def test_survey_and_report_reach_only_admins(customer):
    client, _ = customer
    assert client.get("/admin/masukan").status_code == 403
    assert 'id="feedback-form"' in client.get("/pengaturan").text
    for patch in ({"overall": 0}, {"booking": 6}, {"search": True}, {"speed": 2.5}, {"user_id": 1},
                  {"report": {"category": "invalid", "description": "test"}},
                  {"report": {**REPORT, "description": "   "}}, {"report": {**REPORT, "description": "x" * 2001}}):
        assert client.post(FEEDBACK, json={**SURVEY, **patch}).status_code == 422
    response = client.post(FEEDBACK, json={**SURVEY, "report": REPORT})
    assert response.status_code == 201
    target = f"/admin/masukan?feedback_id={response.json()['id']}"
    assert target not in client.get("/api/v1/portal?alerts=true").text
    client.post("/api/v1/auth/login", json={"email": "admin@baliride.id", "password": "AdminBali2026!"})
    assert client.post(FEEDBACK, json=SURVEY).status_code == 403
    notices = client.get("/api/v1/portal?alerts=true&category=FEEDBACK").json()["notices"]
    assert len(notices) == 1 and notices[0]["target"] == target
    assert notices[0]["kind"] == "FEEDBACK" and not notices[0]["is_read"]
    assert target not in client.get("/api/v1/portal?alerts=true&category=DOCUMENT").text
    page = client.get(target)
    assert page.status_code == 200 and "no-store" in page.headers["cache-control"]
    assert "Test Settings" in page.text and "Belum mencoba" in page.text
    assert "Gangguan teknis" in page.text and "Pencarian &lt;lambat&gt; di ponsel." in page.text
    assert "<lambat>" not in page.text
    assert "Test Settings" in client.get("/admin/masukan?reports=1").text
    client.post("/api/v1/auth/logout")
    assert client.post(FEEDBACK, json=SURVEY).status_code == 401


def test_optional_followup_is_private_and_updates_one_notice(customer):
    client, _ = customer
    response = client.post(FEEDBACK, json={**SURVEY, "booking": 4})
    assert response.status_code == 201
    report_url = f"{FEEDBACK}/{response.json()['id']}/report"
    portal = "/api/v1/portal"
    inbox = portal + "?alerts=true&category=FEEDBACK&state=unread"
    admin = {"email": "admin@baliride.id", "password": "AdminBali2026!"}
    client.post("/api/v1/auth/login", json=admin)
    first = client.get(inbox).json()["notices"][0]
    assert "Test Settings" not in client.get("/admin/masukan?reports=1").text
    assert client.post(f"{portal}/read/notice/{first['id']}").is_success
    assert not client.get(inbox).json()["notices"]
    client.post("/api/v1/auth/login", json={"email": "made.wijaya@example.com", "password": "Wisatawan2026!"})
    assert client.post(report_url, json=REPORT).status_code == 409
    assert client.get(first["target"]).status_code == 403
    client.post("/api/v1/auth/login", json={"email": PROFILE["email"], "password": PASSWORD})
    assert client.post(report_url, json=REPORT).is_success
    assert client.post(report_url, json={**REPORT, "description": "overwrite"}).status_code == 409
    client.post("/api/v1/auth/login", json=admin)
    latest = client.get(inbox).json()["notices"]
    assert len(latest) == 1 and latest[0]["id"] == first["id"]
    assert "Pencarian &lt;lambat&gt;" in client.get(first["target"]).text
