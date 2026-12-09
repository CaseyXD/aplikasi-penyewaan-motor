"""3NF Relational Database Schema & Idempotent Placeholder Seeder for BaliRide."""

from __future__ import annotations

from pathlib import Path

from app.config import (
    DB_PATH,
    DEFAULT_BUYER_EMAIL,
    DEFAULT_BUYER_PHONE,
    DEFAULT_BUYER_USERNAME,
)
from app.database import get_write_connection
from app.security import hash_password

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    password_hash TEXT NOT NULL,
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
    year INTEGER NOT NULL CHECK (year >= 2015 AND year <= 2030),
    cc INTEGER NOT NULL CHECK (cc >= 50),
    transmission TEXT NOT NULL CHECK (transmission IN ('Automatic', 'Manual')),
    daily_rate INTEGER NOT NULL CHECK (daily_rate > 0),
    status TEXT NOT NULL DEFAULT 'Tersedia' CHECK (status IN ('Tersedia', 'Disewa', 'Perawatan')),
    specs_summary TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (category_id) REFERENCES motor_categories(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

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
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (motor_id) REFERENCES motors(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (pickup_location_id) REFERENCES pickup_locations(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NULL,
    action TEXT NOT NULL,
    target_table TEXT NOT NULL,
    target_id TEXT NOT NULL,
    ip_address TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_motors_status ON motors(status);
CREATE INDEX IF NOT EXISTS idx_motors_category ON motors(category_id);
CREATE INDEX IF NOT EXISTS idx_bookings_status ON bookings(status);
CREATE INDEX IF NOT EXISTS idx_bookings_dates ON bookings(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_bookings_user ON bookings(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
"""


def init_db(db_path: Path = DB_PATH) -> None:
    """Create 3NF tables and seed placeholder data if the database is empty."""
    with get_write_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)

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
                    hash_password("PembeliBali2026!"),
                ),
            )

        existing_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if existing_users > 1:
            return

        admin_hash = hash_password("AdminBali2026!")
        customer_hash = hash_password("Wisatawan2026!")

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
