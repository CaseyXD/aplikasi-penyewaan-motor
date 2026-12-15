# BaliRide — Sistem Informasi Penyewaan Motor Berbasis Web di Bali

Aplikasi web berbasis **Python (FastAPI)** dan **SQLite lokal (3NF)** yang disusun mengikuti **Proposal Proyek Sistem Informasi Penyewaan Motor Berbasis Web di Bali** dan alur **Gantt Chart**.

## Evaluasi proposal

Lihat [hasil evaluasi dan panduan uji](EVALUASI.md) untuk pemetaan F-01 sampai F-10,
batas pengujian, serta cara menjalankan container dan memulihkan data.
Aplikasi berisi akun demo dan simulasi pembayaran. Gunakan di lingkungan uji tertutup.

## Struktur Basis Data Lokal (3NF)
File database disimpan secara lokal di `database/rental_motor_bali.db` (otomatis dibuat saat aplikasi dijalankan, dan diabaikan oleh `.gitignore`):
- `users` — Data pengguna (`admin` & `customer`) dengan `password_hash` (`scrypt`)
- `motor_categories` — Kategori motor (Skutik Harian, Maxi Scooter, Classic, Trail)
- `motors` — Data armada motor, tarif harian, dan status (`Tersedia`, `Disewa`, `Perawatan`)
- `pickup_locations` — Lokasi pengambilan di Bali (Ngurah Rai, Kuta, Canggu, Ubud)
- `bookings` — Data penyewaan & status (`Menunggu`, `Dikonfirmasi`, `Berjalan`, `Selesai`, `Dibatalkan`)
- `audit_logs` — Jejak audit keamanan sistem

## Lapisan Keamanan Basis Data & Aplikasi
1. **Anti-SQL Injection**: Seluruh kueri menggunakan *parameterized queries* (`?` placeholders) dan validasi input ketat dengan Pydantic v2.
2. **Least-Privilege Read-Only Query**: Seluruh pembacaan data Dashboard (`GET /api/v1/admin/dashboard`) menggunakan koneksi SQLite `mode=ro` + `PRAGMA query_only = ON`, sehingga mustahil memodifikasi database dari kueri dashboard.
3. **Hardening SQLite**: `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, dan `PRAGMA secure_delete = ON`.
4. **Isolasi File DB**: Folder `database/` tidak pernah di-*mount* ke HTTP static server.
5. **Security Headers & Anti-XSS**: CSP (`script-src 'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, serta rendering DOM aman (`textContent` tanpa `innerHTML`).
6. **Rate Limiting & Safe Errors**: *Sliding-window rate limiter* per IP serta *exception handler* seragam tanpa membocorkan *stack trace* atau detail internal SQLite.

## Cara Menjalankan Sekarang

```powershell
# 1. Jalankan aplikasi (otomatis membuat & mengisi database lokal database/rental_motor_bali.db)
.\.venv\Scripts\python.exe main.py
```

Kemudian buka di browser:
- **Admin Home / Dashboard**: `http://127.0.0.1:8000`
- **Dokumentasi API (Swagger / OpenAPI)**: `http://127.0.0.1:8000/docs`

## Menjalankan Pengujian Otomatis

```powershell
.\.venv\Scripts\pytest.exe -v
```
