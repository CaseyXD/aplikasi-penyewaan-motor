# BaliRide — Sistem Informasi Penyewaan Motor Berbasis Web di Bali

Aplikasi web berbasis **Python (FastAPI)** dan **SQLite lokal (3NF)** yang disusun mengikuti **Proposal Proyek Sistem Informasi Penyewaan Motor Berbasis Web di Bali** dan alur **Gantt Chart**.

## Evaluasi proposal

Lihat [hasil evaluasi dan panduan uji](EVALUASI.md) untuk pemetaan F-01 sampai F-10,
batas pengujian, serta cara menjalankan container dan memulihkan data.
Aplikasi berisi akun demo dan simulasi pembayaran. Gunakan di lingkungan uji tertutup.

## Portal penyewa dan admin

Pasang dependensi dengan `python -m pip install -r requirements.txt` sebelum menjalankan aplikasi.
Pillow membaca dan menyalin ulang foto unggahan. Skema portal ditambahkan saat aplikasi mulai.

- Bendera ID/EN mengganti bahasa di portal pembeli dan admin tanpa memuat ulang formulir. Pilihan berlaku untuk halaman dan tab pada alamat situs yang sama, termasuk setelah browser dibuka kembali jika penyimpanan lokal aktif. Isi chat, nama, catatan dan deskripsi dari pengguna tetap dalam bahasa aslinya.
- Pembeli membuka Chat untuk menghubungi admin. Semua admin berbagi kotak masuk dan status baca chat. Pesan masuk hanya tampil di Chat. Lonceng menampilkan perubahan status, hasil pemeriksaan dokumen dan pengingat H-1 serta hari pengembalian (WITA). Portal memeriksa pembaruan setiap 3,5 detik saat chat terbuka dan 12 detik saat panel tertutup pada tab aktif. Tidak ada pengiriman eksternal.
- Buka `/dokumen` untuk mengirim foto identitas dan izin mengemudi. Jenis ID menentukan kebutuhan alamat atau paspor dan boarding pass. Tombol debug hanya mengubah formulir.
- Admin meninjau di `/admin/dokumen` atau melalui tautan pada pesanan. Penolakan memerlukan alasan. Pengajuan ulang mengganti berkas sebelumnya. Status akun ditampilkan dalam formulir sewa dan riwayat. Validasi ini tidak memblokir pemesanan atau mengubah simulasi pembayaran.
- Gunakan data simulasi selama pengujian. Foto, alamat dan percakapan tersimpan di SQLite dan ikut masuk backup tanpa enkripsi tambahan. Batasi akses berkas, atur enkripsi dan retensi sebelum memakai data pelanggan asli.

## Foto profil, chat, dan berbagi lewat Git

Foto disimpan sebagai JPEG 384 x 384 di tabel SQLite `profile_photos`. Aplikasi memotong bagian tengah gambar dan menghapus metadata. Buka `/profil` untuk pelanggan atau `/admin/profil` untuk admin. Gunakan Pilih foto lalu Simpan foto. Avatar juga muncul di percakapan. Akun tanpa foto menggunakan inisial.

Database kerja dan backup mengandung data pribadi sehingga tetap diabaikan Git. Untuk berbagi foto contoh yang sudah diizinkan tim, gunakan langkah berikut.

1. Jalankan `python main.py` dalam mode development di localhost, masuk menggunakan akun demo dengan email bawaan. Opsi ekspor hanya tersedia untuk akses loopback langsung.
2. Pilih foto, centang **Siapkan salinan foto demo untuk Git**, lalu simpan. Aplikasi juga membuat JPEG di `app/demo_photos/`. Periksa gambar sebelum memasukkannya ke commit bersama perubahan kode. Push commit ke cabang tim.
3. Setelah pull, jalankan ulang aplikasi atau bangun ulang image dengan `docker compose up -d --build`. Saat startup, aplikasi memasukkan gambar ke SQLite berdasarkan email demo. Foto lokal yang telah dipilih atau dihapus sendiri oleh pengguna tetap diprioritaskan.
4. Hapus foto lokal hanya mengubah database perangkat tersebut. Menghapus JPEG demo dari versi terbaru repositori tidak menghapus riwayat Git atau salinan yang telah diunduh. Jangan gunakan foto identitas dari validasi dokumen.

## Lokasi kantor dan titik pengambilan

Di `/admin/profil`, pengelola mengatur nama, nomor telepon, bio, jam layanan dan alamat kantor. Pilih posisi secara manual dengan klik peta, geser pin atau ketik koordinat. Mengetik alamat saja tidak menggeser pin. Bagian Titik pengambilan motor menyimpan alamat dan posisi masing-masing hub secara terpisah. Pin awal hanya perkiraan wilayah. Periksa posisi sebelum menyimpan.

Setelah pembayaran lunas, buka detail dari Pemesanan Saya. Peta kecil, mode diperbesar dan tautan OpenStreetMap mengikuti lokasi pengambilan pesanan. Perubahan hub juga muncul pada detail pesanan lama. Leaflet 1.9.4 disertakan dengan lisensi di `static/vendor/leaflet`. Peta memerlukan internet untuk memuat gambar wilayah dari OpenStreetMap. Tinjau [ketentuan penyedia peta](https://operations.osmfoundation.org/policies/tiles/) sebelum penggunaan berskala besar.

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
