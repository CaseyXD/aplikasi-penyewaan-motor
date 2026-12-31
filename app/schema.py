"""3NF Relational Database Schema & Idempotent Placeholder Seeder for BaliRide."""

from __future__ import annotations

import json
import hashlib
import os
from pathlib import Path

from app.config import (
    DB_PATH,
    DEMO_MODE,
    SECRET_KEY,
    DEFAULT_BUYER_EMAIL,
    DEFAULT_BUYER_PHONE,
    DEFAULT_BUYER_USERNAME,
)
from app.database import get_write_connection
from app.schemas import LoginRequest
from app.security import hash_password

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS revoked_sessions (
    sid TEXT PRIMARY KEY,
    expires INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    session_version INTEGER NOT NULL DEFAULT 0,
    role TEXT NOT NULL CHECK (role IN ('admin', 'customer')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS motor_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS motors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    plate_number TEXT NOT NULL UNIQUE,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    year INTEGER NOT NULL CHECK (year > 0),
    cc INTEGER NOT NULL CHECK (cc >= 50),
    transmission TEXT NOT NULL CHECK (transmission IN ('Automatic', 'Manual')),
    daily_rate INTEGER NOT NULL CHECK (daily_rate > 0),
    status TEXT NOT NULL DEFAULT 'Tersedia' CHECK (status IN ('Tersedia', 'Disewa', 'Perawatan')),
    specs_summary TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (category_id) REFERENCES motor_categories(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS motor_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    motor_id INTEGER NOT NULL,
    image_url TEXT NOT NULL,
    content_type TEXT NOT NULL DEFAULT 'image/jpeg',
    image_data BLOB NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (motor_id) REFERENCES motors(id) ON UPDATE CASCADE ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_motor_images_motor ON motor_images(motor_id);

CREATE TABLE IF NOT EXISTS pickup_locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    area TEXT NOT NULL,
    address TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_code TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL,
    motor_id INTEGER NOT NULL,
    pickup_location_id INTEGER NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    duration_days INTEGER NOT NULL CHECK (duration_days >= 1),
    daily_rate_snapshot INTEGER NOT NULL CHECK (daily_rate_snapshot > 0),
    total_cost INTEGER NOT NULL CHECK (total_cost > 0),
    status TEXT NOT NULL DEFAULT 'Menunggu'
        CHECK (status IN ('Menunggu', 'Dikonfirmasi', 'Berjalan', 'Selesai', 'Dibatalkan')),
    notes TEXT NOT NULL DEFAULT '',
    payment_method TEXT NOT NULL DEFAULT 'Transfer Bank - Virtual Account',
    payment_channel TEXT NOT NULL DEFAULT 'BCA Virtual Account',
    payment_status TEXT NOT NULL DEFAULT 'Menunggu Pembayaran'
        CHECK (payment_status IN ('Menunggu Pembayaran', 'Lunas')),
    payment_reference TEXT NOT NULL DEFAULT '',
    paid_at TEXT NULL,
    document_status TEXT NOT NULL DEFAULT 'Valid'
        CHECK (document_status IN ('Valid', 'Menunggu Validasi', 'Ditolak')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (motor_id) REFERENCES motors(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (pickup_location_id) REFERENCES pickup_locations(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS buyer_settings (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    guides_enabled INTEGER NOT NULL DEFAULT 1,
    verify_changes INTEGER NOT NULL DEFAULT 0,
    address TEXT NOT NULL DEFAULT '',
    payment_method TEXT NOT NULL DEFAULT 'Transfer Bank - Virtual Account',
    pickup_id INTEGER REFERENCES pickup_locations(id) ON DELETE SET NULL,
    send_enter INTEGER NOT NULL DEFAULT 1,
    show_badges INTEGER NOT NULL DEFAULT 1,
    hide_name INTEGER NOT NULL DEFAULT 0,
    block_chat INTEGER NOT NULL DEFAULT 0,
    rating INTEGER CHECK (rating BETWEEN 1 AND 5)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NULL,
    action TEXT NOT NULL,
    target_table TEXT NOT NULL,
    target_id TEXT NOT NULL,
    ip_address TEXT NOT NULL,
    device TEXT NOT NULL DEFAULT '',
    details TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS admin_notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL CHECK (event_type IN ('PESANAN_BARU', 'PEMBATALAN', 'UBAH_JADWAL')),
    booking_code TEXT NOT NULL,
    user_id INTEGER NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS booking_change_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL,
    requested_by_user_id INTEGER NOT NULL,
    previous_status TEXT NOT NULL CHECK (previous_status IN ('Menunggu', 'Dikonfirmasi')),
    requested_motor_id INTEGER NOT NULL,
    requested_pickup_location_id INTEGER NOT NULL,
    requested_start_date TEXT NOT NULL,
    requested_end_date TEXT NOT NULL,
    requested_duration_days INTEGER NOT NULL CHECK (requested_duration_days >= 1),
    requested_daily_rate_snapshot INTEGER NOT NULL CHECK (requested_daily_rate_snapshot > 0),
    requested_total_cost INTEGER NOT NULL CHECK (requested_total_cost > 0),
    requested_notes TEXT NOT NULL DEFAULT '',
    request_status TEXT NOT NULL DEFAULT 'Menunggu Konfirmasi'
        CHECK (request_status IN ('Menunggu Konfirmasi', 'Disetujui', 'Ditolak')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    resolved_at TEXT NULL,
    FOREIGN KEY (booking_id) REFERENCES bookings(id) ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (requested_by_user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (requested_motor_id) REFERENCES motors(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (requested_pickup_location_id) REFERENCES pickup_locations(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_motors_status ON motors(status);
CREATE TABLE IF NOT EXISTS profile_photos (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    jpeg BLOB NOT NULL,
    version TEXT NOT NULL,
    from_seed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS admin_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    bio TEXT NOT NULL,
    hours TEXT NOT NULL,
    address TEXT NOT NULL,
    latitude REAL NOT NULL CHECK(latitude BETWEEN -85 AND 85),
    longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180)
);
CREATE TABLE IF NOT EXISTS pickup_points (
    location_id INTEGER PRIMARY KEY REFERENCES pickup_locations(id) ON DELETE CASCADE,
    latitude REAL NOT NULL CHECK(latitude BETWEEN -85 AND 85),
    longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180),
    confirmed INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS website_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    search INTEGER NOT NULL CHECK(search BETWEEN 1 AND 5),
    information INTEGER NOT NULL CHECK(information BETWEEN 1 AND 5),
    speed INTEGER NOT NULL CHECK(speed BETWEEN 1 AND 5),
    booking INTEGER CHECK(booking BETWEEN 1 AND 5),
    overall INTEGER NOT NULL CHECK(overall BETWEEN 1 AND 5),
    category TEXT,
    description TEXT,
    created TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK ((category IS NULL) = (description IS NULL))
);
CREATE INDEX IF NOT EXISTS feedback_owner ON website_feedback(customer);

CREATE TABLE IF NOT EXISTS portal_notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    target TEXT NOT NULL DEFAULT '/pemesanan',
    feedback_id INTEGER REFERENCES website_feedback(id) ON DELETE CASCADE,
    is_read INTEGER NOT NULL DEFAULT 0,
    created TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS notices_owner ON portal_notices(user_id, id);
CREATE TRIGGER IF NOT EXISTS booking_status_notice
AFTER UPDATE OF status ON bookings
WHEN OLD.status <> NEW.status AND NEW.status IN ('Dikonfirmasi','Berjalan','Dibatalkan','Selesai')
BEGIN
    INSERT INTO portal_notices(user_id, message)
    VALUES (NEW.user_id, 'Sewa ' || NEW.booking_code || ' - ' || NEW.status || ' (' || NEW.start_date || ' s/d ' || NEW.end_date || ')');
END;

CREATE TABLE IF NOT EXISTS reminder_reads (
    booking_id INTEGER REFERENCES bookings(id) ON DELETE CASCADE,
    due TEXT NOT NULL,
    day TEXT NOT NULL,
    PRIMARY KEY (booking_id, due, day)
);
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    sender INTEGER REFERENCES users(id) ON DELETE SET NULL,
    from_admin INTEGER NOT NULL,
    body TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS chat_owner ON chat_messages(customer, id);

CREATE TABLE IF NOT EXISTS rental_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer INTEGER UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK(kind IN ('local','foreign')),
    licence TEXT NOT NULL CHECK(licence IN ('SIM C','Internasional')),
    address TEXT NOT NULL,
    identity_photo BLOB NOT NULL,
    licence_photo BLOB NOT NULL,
    passport BLOB,
    boarding BLOB,
    status TEXT NOT NULL DEFAULT 'Menunggu Validasi',
    note TEXT NOT NULL DEFAULT '',
    submitted TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_motors_category ON motors(category_id);
CREATE INDEX IF NOT EXISTS idx_bookings_status ON bookings(status);
CREATE INDEX IF NOT EXISTS idx_bookings_dates ON bookings(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_bookings_user ON bookings(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_owner ON audit_logs(user_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_admin_notif_read ON admin_notifications(is_read, id DESC);
CREATE INDEX IF NOT EXISTS idx_change_req_booking ON booking_change_requests(booking_id, request_status);
"""


def _create_admin(conn):
    try:
        admin = LoginRequest(email=os.getenv("ADMIN_EMAIL", ""), password=os.getenv("ADMIN_PASSWORD", ""))
    except ValueError:
        raise RuntimeError("Isi ADMIN_EMAIL dan ADMIN_PASSWORD untuk inisialisasi database.") from None
    password = admin.password
    if (len(password.strip()) < 16 or len(set(password)) < 8 or password == SECRET_KEY
            or password in DEMO_PASSWORDS):
        raise RuntimeError("Gunakan ADMIN_PASSWORD unik sepanjang 16–128 karakter.")
    conn.execute("""INSERT INTO users (full_name, email, phone, password_hash, role)
                    VALUES ('Admin BaliRide', ?, '', ?, 'admin')""",
                 (admin.email, hash_password(password)))


DEMO_PASSWORDS = ("AdminBali2026!", "PembeliBali2026!", "Wisatawan2026!")


def init_db(db_path: Path = DB_PATH) -> None:
    """Create 3NF tables and seed placeholder data if the database is empty."""
    with get_write_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        if "session_version" not in {r["name"] for r in conn.execute("PRAGMA table_info(users)")}:
            conn.execute("ALTER TABLE users ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0")
        if "feedback_id" not in {r["name"] for r in conn.execute("PRAGMA table_info(portal_notices)")}:
            conn.execute("ALTER TABLE portal_notices ADD COLUMN feedback_id INTEGER REFERENCES website_feedback(id) ON DELETE CASCADE")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS notice_feedback ON portal_notices(feedback_id, user_id)")
        if "device" not in {r["name"] for r in conn.execute("PRAGMA table_info(audit_logs)")}:
            conn.execute("ALTER TABLE audit_logs ADD COLUMN device TEXT NOT NULL DEFAULT ''")
        if "sender" not in {r["name"] for r in conn.execute("PRAGMA table_info(chat_messages)")}:
            conn.execute("ALTER TABLE chat_messages ADD COLUMN sender INTEGER REFERENCES users(id) ON DELETE SET NULL")

        # Safe idempotent migration for existing databases missing motors.description
        motor_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(motors)").fetchall()
        }
        if "description" not in motor_cols:
            conn.execute("ALTER TABLE motors ADD COLUMN description TEXT NOT NULL DEFAULT ''")

        img_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(motor_images)").fetchall()
        }
        if "content_type" not in img_cols:
            conn.execute("ALTER TABLE motor_images ADD COLUMN content_type TEXT NOT NULL DEFAULT 'image/jpeg'")
        if "image_data" not in img_cols:
            conn.execute("ALTER TABLE motor_images ADD COLUMN image_data BLOB NULL")

        _migrate_motors_year_constraint(conn)
        ensure_english_description(conn)
        _migrate_bookings_payment_columns(conn)

        # Never open a legacy demo database on a public server, or seed a live one in development.
        conn.execute("CREATE TABLE IF NOT EXISTS deployment (id INTEGER PRIMARY KEY CHECK(id=1), mode TEXT NOT NULL)")
        mode = "development" if DEMO_MODE else "production"
        previous = conn.execute("SELECT mode FROM deployment").fetchone()
        has_users = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        if (previous and previous["mode"] != mode) or (not previous and has_users and not DEMO_MODE):
            raise RuntimeError("Database berbeda lingkungan. Pilih DB_PATH baru untuk hosting.")
        conn.execute("INSERT OR IGNORE INTO deployment VALUES (1, ?)", (mode,))
        if not DEMO_MODE:
            if has_users:
                return
            _create_admin(conn)
        else:
            admin_password, buyer_password, customer_password = DEMO_PASSWORDS
            buyer_exists = conn.execute(
                "SELECT 1 FROM users WHERE LOWER(email) = LOWER(?)",
                (DEFAULT_BUYER_EMAIL,),
            ).fetchone()
            if buyer_exists is None:
                conn.execute(
                    """
                    INSERT INTO users (full_name, email, phone, password_hash, role, is_active)
                    VALUES (?, ?, ?, ?, 'customer', 1)
                    """,
                    (
                        DEFAULT_BUYER_USERNAME,
                        DEFAULT_BUYER_EMAIL,
                        DEFAULT_BUYER_PHONE,
                        hash_password(buyer_password),
                    ),
                )

            existing_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
            if existing_users > 1:
                _seed_extended_fleet(conn)
                _seed_initial_notifications_if_empty(conn)
                _seed_portal(conn)
                return

            admin_hash = hash_password(admin_password)
            customer_hash = hash_password(customer_password)

            conn.executemany(
                """
                INSERT INTO users (full_name, email, phone, password_hash, role, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    ("Krishna Kanhaiya (Pengelola)", "admin@baliride.id", "081234567890", admin_hash, "admin", 1),
                    ("Made Wijaya", "made.wijaya@example.com", "081987654321", customer_hash, "customer", 1),
                    ("Sarah Jenkins", "sarah.j@example.com", "081223344556", customer_hash, "customer", 1),
                    ("Putu Mahendra", "putu.mahendra@example.com", "081334455667", customer_hash, "customer", 1),
                    ("Lukas Weber", "lukas.weber@example.com", "081556677889", customer_hash, "customer", 1),
                ],
            )

        conn.executemany(
            "INSERT INTO motor_categories (name, description) VALUES (?, ?)",
            [
                ("Skutik Harian", "Motor matic ringan dan irit untuk mobilitas perkotaan & pantai."),
                ("Maxi Scooter", "Skutik bongsor nyaman untuk perjalanan jarak jauh keliling Bali."),
                ("Classic & Lifestyle", "Motor bergaya retro modern untuk wisata santai."),
                ("Trail & Adventure", "Motor dual-purpose untuk medan Ubud, Kintamani, dan perbukitan."),
            ],
        )

        conn.executemany(
            """
            INSERT INTO pickup_locations (name, area, address, is_active)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("Bandara Ngurah Rai", "Tuban / Kuta", "Area Parkir Kedatangan Domestik & Internasional", 1),
                ("Hub Kuta & Seminyak", "Kuta", "Jl. Raya Kuta No. 88, Badung", 1),
                ("Hub Canggu", "Canggu", "Jl. Pantai Berawa No. 45, Kuta Utara", 1),
                ("Hub Ubud", "Ubud", "Jl. Hanoman No. 19, Gianyar", 1),
            ],
        )

        conn.executemany(
            """
            INSERT INTO motors (
                category_id, plate_number, brand, model, year, cc,
                transmission, daily_rate, status, specs_summary
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (1, "DK 4120 AB", "Honda", "Vario 160 ABS", 2024, 160, "Automatic", 110000, "Disewa", "160cc eSP+, Keyless, 2 Helm SNI, Jas Hujan"),
                (1, "DK 5589 CD", "Honda", "Scoopy Prestige", 2024, 110, "Automatic", 85000, "Tersedia", "110cc eSP, USB Charger, 2 Helm SNI"),
                (2, "DK 2091 EF", "Yamaha", "NMAX 155 Connected", 2024, 155, "Automatic", 145000, "Disewa", "155cc VVA, ABS, Phone Holder, Bagasi Luas"),
                (2, "DK 7734 GH", "Yamaha", "XMAX 250", 2023, 250, "Automatic", 250000, "Tersedia", "250cc Blue Core, Windshield Adjustable, Touring Ready"),
                (3, "DK 3318 IJ", "Vespa", "Sprint 150 i-get", 2024, 150, "Automatic", 220000, "Tersedia", "150cc i-get, ABS, Desain Klasik Italia"),
                (1, "DK 6102 KL", "Honda", "PCX 160", 2024, 160, "Automatic", 140000, "Perawatan", "Servis berkala rem & oli mesin"),
                (4, "DK 8845 MN", "Honda", "CRF 150L", 2023, 150, "Manual", 175000, "Tersedia", "150cc PGM-FI, Ban Dual Purpose, Suspensi Upside Down"),
                (1, "DK 9901 OP", "Honda", "Beat Street", 2024, 110, "Automatic", 75000, "Disewa", "110cc Irit BBM, Ringan, 2 Helm SNI"),
            ],
        )

        if not DEMO_MODE:
            conn.execute("UPDATE motors SET status='Tersedia' WHERE status='Disewa'")
        else:
            conn.executemany(
                """
                INSERT INTO bookings (
                    booking_code, user_id, motor_id, pickup_location_id,
                    start_date, end_date, duration_days, daily_rate_snapshot,
                    total_cost, status, notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    ("BR-20261201-001", 2, 1, 1, "2026-12-01", "2026-12-04", 3, 110000, 330000, "Berjalan", "Pengambilan di terminal kedatangan domestik."),
                    ("BR-20261201-002", 3, 3, 3, "2026-12-01", "2026-12-05", 4, 145000, 580000, "Berjalan", "Tambah phone holder dan 2 jas hujan."),
                    ("BR-20261201-003", 4, 2, 2, "2026-12-02", "2026-12-04", 2, 85000, 170000, "Menunggu", "Menunggu verifikasi KTP/SIM C."),
                    ("BR-20261201-004", 5, 5, 4, "2026-12-03", "2026-12-06", 3, 220000, 660000, "Dikonfirmasi", "Antar ke penginapan area Ubud Center."),
                    ("BR-20261128-005", 2, 4, 1, "2026-11-28", "2026-11-30", 2, 250000, 500000, "Selesai", "Unit kembali tepat waktu dalam kondisi baik."),
                    ("BR-20261129-006", 3, 7, 4, "2026-11-29", "2026-12-01", 2, 175000, 350000, "Dibatalkan", "Pelanggan mengubah jadwal penerbangan."),
                    ("BR-20261201-007", 4, 8, 2, "2026-12-01", "2026-12-03", 2, 75000, 150000, "Berjalan", "Sewa harian area Kuta."),
                    ("BR-20261202-008", 5, 4, 3, "2026-12-04", "2026-12-07", 3, 250000, 750000, "Menunggu", "Permintaan helm ukuran L dan M."),
                ],
            )

            conn.execute(
                """
                INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (1, "INIT_DATABASE", "system", "0", "127.0.0.1", "Inisialisasi skema 3NF dan data placeholder awal."),
            )
        _seed_extended_fleet(conn)
        _seed_initial_notifications_if_empty(conn)
        _seed_portal(conn)


def _seed_portal(conn):
    from app.avatars import import_shared_photos

    if DEMO_MODE:
        import_shared_photos(conn)
    # Approximate demo areas only. Admin pins take precedence on subsequent starts.
    conn.executemany(
        """INSERT OR IGNORE INTO pickup_points(location_id,latitude,longitude)
           SELECT id,?,? FROM pickup_locations WHERE name=?""",
        [(-8.7462, 115.1675, "Bandara Ngurah Rai"),
         (-8.7210, 115.1790, "Hub Kuta & Seminyak"),
         (-8.6623, 115.1422, "Hub Canggu"),
         (-8.5148, 115.2644, "Hub Ubud")],
    )


def _seed_initial_notifications_if_empty(conn) -> None:
    """Seed admin notifications for existing pending bookings if notification table is empty."""
    notif_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM admin_notifications").fetchone()["cnt"]
    if notif_cnt > 0:
        return

    pending_rows = conn.execute(
        """
        SELECT b.booking_code, b.user_id, b.start_date, b.end_date,
               u.full_name, m.brand, m.model
        FROM bookings b
        INNER JOIN users u ON b.user_id = u.id
        INNER JOIN motors m ON b.motor_id = m.id
        WHERE b.status = 'Menunggu'
        ORDER BY b.id DESC
        """
    ).fetchall()

    for row in pending_rows:
        conn.execute(
            """
            INSERT INTO admin_notifications (event_type, booking_code, user_id, title, message, is_read)
            VALUES ('PESANAN_BARU', ?, ?, ?, ?, 0)
            """,
            (
                row["booking_code"],
                row["user_id"],
                f"Pesanan Baru Menunggu Konfirmasi ({row['booking_code']})",
                f"Pembeli {row['full_name']} memesan {row['brand']} {row['model']} ({row['start_date']} s/d {row['end_date']}).",
            ),
        )


def _migrate_motors_year_constraint(conn) -> None:
    """Remove legacy 2015..2030 CHECK constraint on motors.year if present."""
    ddl_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'motors'"
    ).fetchone()
    if ddl_row is None or not ddl_row["sql"] or "year >= 2015" not in ddl_row["sql"]:
        return

    conn.execute("PRAGMA foreign_keys = OFF;")
    conn.execute(
        """
        CREATE TABLE motors_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            plate_number TEXT NOT NULL UNIQUE,
            brand TEXT NOT NULL,
            model TEXT NOT NULL,
            year INTEGER NOT NULL CHECK (year > 0),
            cc INTEGER NOT NULL CHECK (cc >= 50),
            transmission TEXT NOT NULL CHECK (transmission IN ('Automatic', 'Manual')),
            daily_rate INTEGER NOT NULL CHECK (daily_rate > 0),
            status TEXT NOT NULL DEFAULT 'Tersedia' CHECK (status IN ('Tersedia', 'Disewa', 'Perawatan')),
            specs_summary TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (category_id) REFERENCES motor_categories(id) ON UPDATE CASCADE ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        """
        INSERT INTO motors_new (
            id, category_id, plate_number, brand, model, year, cc,
            transmission, daily_rate, status, specs_summary, description,
            created_at, updated_at
        )
        SELECT
            id, category_id, plate_number, brand, model, year, cc,
            transmission, daily_rate, status, specs_summary, description,
            created_at, updated_at
        FROM motors
        """
    )
    conn.execute("DROP TABLE motors")
    conn.execute("ALTER TABLE motors_new RENAME TO motors")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_motors_status ON motors(status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_motors_category ON motors(category_id)")
    conn.execute("PRAGMA foreign_keys = ON;")


def _migrate_bookings_payment_columns(conn) -> None:
    """Idempotently add payment and document validation columns to existing bookings tables."""
    booking_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(bookings)").fetchall()
    }
    alter_stmts = [
        ("payment_method", "ALTER TABLE bookings ADD COLUMN payment_method TEXT NOT NULL DEFAULT 'Transfer Bank - Virtual Account'"),
        ("payment_channel", "ALTER TABLE bookings ADD COLUMN payment_channel TEXT NOT NULL DEFAULT 'BCA Virtual Account'"),
        ("payment_status", "ALTER TABLE bookings ADD COLUMN payment_status TEXT NOT NULL DEFAULT 'Menunggu Pembayaran'"),
        ("payment_reference", "ALTER TABLE bookings ADD COLUMN payment_reference TEXT NOT NULL DEFAULT ''"),
        ("paid_at", "ALTER TABLE bookings ADD COLUMN paid_at TEXT NULL"),
        ("document_status", "ALTER TABLE bookings ADD COLUMN document_status TEXT NOT NULL DEFAULT 'Valid'"),
    ]
    for col_name, stmt in alter_stmts:
        if col_name not in booking_cols:
            conn.execute(stmt)


def ensure_english_description(conn):
    if "description_en" not in {r["name"] for r in conn.execute("PRAGMA table_info(motors)")}:
        conn.execute("ALTER TABLE motors ADD COLUMN description_en TEXT")


def fill_fleet_descriptions(conn):
    """Fill missing descriptions without replacing edits made by rental staff."""
    source = Path(__file__).with_name("fleet_descriptions.json")
    fleet = json.loads(source.read_text(encoding="utf-8"))
    updated = conn.executemany(
        """UPDATE motors SET description = ?
           WHERE plate_number = ? AND brand = ? AND model = ?
             AND TRIM(COALESCE(description, '')) = ''""",
        [(item["description"], plate, item["brand"], item["model"])
         for plate, item in fleet.items()],
    ).rowcount
    # NULL means not yet translated. An empty string is an intentional admin edit.
    updated += conn.executemany(
        """UPDATE motors SET description_en = ?
           WHERE plate_number = ? AND brand = ? AND model = ?
             AND description = ? AND description_en IS NULL""",
        [(item["description_en"], plate, item["brand"], item["model"], item["description"])
         for plate, item in fleet.items()],
    ).rowcount
    return updated


def _seed_extended_fleet(conn) -> None:
    """Idempotently seed the 3 extra categories and 20 Bali rental fleet units (IDs 9..28)."""
    extra_categories = [
        ("Skutik Harian", "Motor matic ringan dan irit untuk mobilitas perkotaan & pantai."),
        ("Maxi Scooter", "Skutik bongsor nyaman untuk perjalanan jarak jauh keliling Bali."),
        ("Classic & Lifestyle", "Motor bergaya retro modern untuk wisata santai."),
        ("Trail & Adventure", "Motor dual-purpose untuk medan Ubud, Kintamani, dan perbukitan."),
        ("Cruiser & Custom", "Motor cruiser bertenaga besar untuk touring jarak jauh."),
        ("Sport & Naked", "Motor sport dan naked bike responsif untuk pengendara berpengalaman."),
        ("Bebek / Cub", "Motor bebek tangguh dan hemat bahan bakar."),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO motor_categories (name, description) VALUES (?, ?)",
        extra_categories,
    )

    cat_map = {
        row["name"]: int(row["id"])
        for row in conn.execute("SELECT id, name FROM motor_categories").fetchall()
    }

    fleet_rows = [
        (9, "Honda", "Stylo 160 ABS", "Automatic", 160, "Classic & Lifestyle", 135000, "DK 4821 QR", "160 cc • Otomatis (CVT)"),
        (10, "Yamaha", "Fazzio Hybrid-Connected", "Automatic", 125, "Classic & Lifestyle", 95000, "DK 6390 ST", "125 cc • Otomatis (CVT)"),
        (11, "Yamaha", "Grand Filano Hybrid", "Automatic", 125, "Classic & Lifestyle", 110000, "DK 2714 UV", "125 cc • Otomatis (CVT)"),
        (12, "Yamaha", "NMAX Turbo", "Automatic", 155, "Maxi Scooter", 165000, "DK 5109 WX", "155 cc • Otomatis (CVT)"),
        (13, "Honda", "Vario 125 CBS-ISS", "Automatic", 125, "Skutik Harian", 95000, "DK 3942 YZ", "125 cc • Otomatis (CVT)"),
        (14, "Honda", "ADV 160 ABS", "Automatic", 160, "Maxi Scooter", 165000, "DK 7285 AA", "160 cc • Otomatis (CVT)"),
        (15, "Honda", "PCX 160 ABS", "Automatic", 160, "Maxi Scooter", 145000, "DK 8412 BB", "160 cc • Otomatis (CVT)"),
        (16, "Yamaha", "Lexi LX 155", "Automatic", 155, "Maxi Scooter", 125000, "DK 2956 CC", "155 cc • Otomatis (CVT)"),
        (17, "Honda", "Genio CBS-ISS", "Automatic", 110, "Skutik Harian", 75000, "DK 6043 DD", "110 cc • Otomatis (CVT)"),
        (18, "Yamaha", "Gear 125", "Automatic", 125, "Skutik Harian", 80000, "DK 9137 EE", "125 cc • Otomatis (CVT)"),
        (19, "Harley-Davidson", "Sportster 1200", "Manual", 1200, "Cruiser & Custom", 2250000, "DK 3578 FF", "1200 cc • Manual (5-Speed)"),
        (20, "Suzuki", "Burgman Street 125EX", "Automatic", 125, "Skutik Harian", 115000, "DK 4620 GG", "125 cc • Otomatis (CVT)"),
        (21, "Triumph", "Bonneville T100", "Manual", 900, "Classic & Lifestyle", 2100000, "DK 7891 HH", "900 cc • Manual (5-Speed)"),
        (22, "Honda", "CB150R StreetFire", "Manual", 150, "Sport & Naked", 165000, "DK 5234 JJ", "150 cc • Manual (6-Speed)"),
        (23, "Honda", "CB150X", "Manual", 150, "Trail & Adventure", 190000, "DK 6719 KK", "150 cc • Manual (6-Speed)"),
        (24, "Yamaha", "XSR 155", "Manual", 155, "Sport & Naked", 175000, "DK 8304 LL", "155 cc • Manual (6-Speed)"),
        (25, "Kawasaki", "W175 SE", "Manual", 177, "Classic & Lifestyle", 160000, "DK 2168 MM", "177 cc • Manual (5-Speed)"),
        (26, "Benelli", "Patagonian Eagle 250", "Manual", 250, "Cruiser & Custom", 275000, "DK 4950 NN", "250 cc • Manual (5-Speed)"),
        (27, "Royal Enfield", "Classic 350", "Manual", 350, "Cruiser & Custom", 600000, "DK 3182 PP", "350 cc • Manual (5-Speed)"),
        (28, "Honda", "Supra GTR 150", "Manual", 150, "Bebek / Cub", 90000, "DK 7406 QQ", "150 cc • Manual (6-Speed)"),
    ]

    for motor_id, brand, model, transmission, cc, cat_name, daily_rate, plate, specs in fleet_rows:
        exists = conn.execute(
            "SELECT 1 FROM motors WHERE plate_number = ?",
            (plate,),
        ).fetchone()
        if exists is not None:
            continue
        cat_id = cat_map.get(cat_name)
        if cat_id is None:
            continue
        id_taken = conn.execute("SELECT 1 FROM motors WHERE id = ?", (motor_id,)).fetchone()
        if id_taken is None:
            conn.execute(
                """
                INSERT INTO motors (
                    id, category_id, plate_number, brand, model, year, cc,
                    transmission, daily_rate, status, specs_summary, description
                )
                VALUES (?, ?, ?, ?, ?, 2024, ?, ?, ?, 'Tersedia', ?, '')
                """,
                (motor_id, cat_id, plate, brand, model, cc, transmission, daily_rate, specs),
            )
        else:
            conn.execute(
                """
                INSERT INTO motors (
                    category_id, plate_number, brand, model, year, cc,
                    transmission, daily_rate, status, specs_summary, description
                )
                VALUES (?, ?, ?, ?, 2024, ?, ?, ?, 'Tersedia', ?, '')
                """,
                (cat_id, plate, brand, model, cc, transmission, daily_rate, specs),
            )

    fill_fleet_descriptions(conn)
    seed_fleet_photos(conn)


def seed_fleet_photos(conn):
    """Install bundled galleries once, preserving staff uploads and later deletions."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fleet_photo_imports (
            motor_id INTEGER PRIMARY KEY REFERENCES motors(id) ON DELETE CASCADE
        )
    """)
    source = Path(__file__).with_name("fleet_photos.json")
    for plate, gallery in json.loads(source.read_text(encoding="utf-8")).items():
        motor = conn.execute(
            "SELECT id FROM motors WHERE plate_number = ? AND brand = ? AND model = ?",
            (plate, gallery["brand"], gallery["model"]),
        ).fetchone()
        if not motor:
            continue
        motor_id = motor[0]
        if not conn.execute(
            "INSERT OR IGNORE INTO fleet_photo_imports VALUES (?)", (motor_id,)
        ).rowcount:
            continue

        existing = conn.execute(
            "SELECT id, image_data FROM motor_images WHERE motor_id = ?", (motor_id,)
        ).fetchall()
        photos = gallery["photos"]
        if existing:
            # Only replace the original complete Harley gallery, byte for byte.
            originals = {hashlib.sha256(data).hexdigest(): key for key, data in existing if data}
            if len(existing) != len(photos) or set(originals) != {p["sha256"] for p in photos}:
                continue
            for photo in photos:
                path = source.parent.parent / photo["url"].lstrip("/")
                if hashlib.sha256(path.read_bytes()).hexdigest() != photo["sha256"]:
                    raise ValueError(f"Foto armada rusak: {path}")

        for position, photo in enumerate(photos):
            values = (photo["url"], photo["type"], position)
            if existing:
                conn.execute(
                    """UPDATE motor_images SET image_url=?, content_type=?, sort_order=?,
                       image_data=NULL WHERE id=?""",
                    (*values, originals[photo["sha256"]]),
                )
            else:
                conn.execute(
                    """INSERT INTO motor_images (image_url, content_type, sort_order, motor_id)
                       VALUES (?, ?, ?, ?)""", (*values, motor_id),
                )
