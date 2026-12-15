import hashlib
import json
from pathlib import Path

from app.database import get_write_connection
from app.schema import init_db, seed_fleet_photos


def test_bundled_fleet_photos(tmp_path):
    db = tmp_path / "fleet.db"
    init_db(db)
    init_db(db)
    root = Path(__file__).resolve().parents[1]
    fleet = json.loads((root / "app/fleet_photos.json").read_text(encoding="utf-8"))
    assert len(fleet) == 28
    with get_write_connection(db) as conn:
        for plate, gallery in fleet.items():
            images = conn.execute(
                """SELECT image_url, image_data FROM motor_images i JOIN motors m
                   ON i.motor_id = m.id WHERE plate_number = ? ORDER BY sort_order""",
                (plate,),
            ).fetchall()
            assert len(images) == len(gallery["photos"]) >= 3
            assert len({photo["sha256"] for photo in gallery["photos"]}) == len(images)
            for (url, blob), photo in zip(images, gallery["photos"]):
                assert blob is None and url == photo["url"]
                data = (root / url.lstrip("/")).read_bytes()
                assert 0 < len(data) <= 1_000_000
                assert hashlib.sha256(data).hexdigest() == photo["sha256"]

        conn.execute("DELETE FROM motor_images")
        seed_fleet_photos(conn)
        assert not conn.execute("SELECT 1 FROM motor_images").fetchone()
