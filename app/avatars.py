"""Only explicitly shared demo portraits travel with the Git checkout."""
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from app.config import DEFAULT_BUYER_EMAIL, ENVIRONMENT

DIRECTORY = Path(__file__).parent / "demo_photos"
DEMO = {
    DEFAULT_BUYER_EMAIL: "buyer.jpg",
    "admin@baliride.id": "admin.jpg",
    "made.wijaya@example.com": "made.jpg",
    "sarah.j@example.com": "sarah.jpg",
    "putu.mahendra@example.com": "putu.jpg",
    "lukas.weber@example.com": "lukas.jpg",
}


def can_share(request, user):
    return (ENVIRONMENT == "development" and user.email in DEMO
            and request.client and request.client.host in {"127.0.0.1", "::1"}
            and request.url.hostname in {"localhost", "127.0.0.1", "::1"})


def publish_demo(email, jpeg):
    DIRECTORY.mkdir(exist_ok=True)
    target = DIRECTORY / DEMO[email]
    with NamedTemporaryFile(dir=DIRECTORY, delete=False) as temp:
        temp.write(jpeg)
    try:
        os.replace(temp.name, target)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def save_photo(conn, uid, jpeg, shared):
    version = hashlib.sha256(jpeg).hexdigest()[:20] if jpeg else ""
    conn.execute("""INSERT INTO profile_photos(user_id,jpeg,version,from_seed) VALUES (?,?,?,?)
                    ON CONFLICT(user_id) DO UPDATE SET jpeg=excluded.jpeg,
                    version=excluded.version, from_seed=excluded.from_seed""",
                 (uid, jpeg, version, shared))
    return version


def import_shared_photos(conn):
    for email, filename in DEMO.items():
        user = conn.execute("""SELECT u.id, p.from_seed FROM users u
                               LEFT JOIN profile_photos p ON p.user_id=u.id WHERE u.email=?""",
                            (email,)).fetchone()
        if not user or user["from_seed"] == 0:
            continue
        path = DIRECTORY / filename
        if path.is_file():
            save_photo(conn, user["id"], path.read_bytes(), True)
        elif user["from_seed"]:
            conn.execute("DELETE FROM profile_photos WHERE user_id=?", (user["id"],))
