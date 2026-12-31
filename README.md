# BaliRide — Penyewaan Motor di Bali

**v1.3 · Rilis 16 Desember 2026**

BaliRide membantu pembeli mencari motor, mengajukan dokumen, dan memesan motor. Admin dapat memeriksa dokumen, mengelola armada, serta memantau penyewaan sampai motor dikembalikan.

> **Gunakan data fiktif untuk demo.** SQLite dan cadangan menyimpan foto, alamat, serta percakapan. Aplikasi belum mengenkripsi isi database. Di hosting, pilih penyimpanan privat yang persisten dan terenkripsi sebelum menerima data identitas asli.

## Yang baru di v1.3

- **Dashboard admin** menampilkan antrean verifikasi, status pesanan, dan ringkasan operasional dengan pilihan periode.
- **Perlu Tindakan Admin** mengumpulkan konfirmasi pesanan, perubahan jadwal, dan serah terima. Admin bisa mengurutkan atau menyembunyikan daftar. Setiap halaman memuat maksimal empat tindakan.
- **Daftar Pesanan** memiliki halaman sendiri dengan pencarian, filter, dan rincian pembayaran. Dashboard menampilkan tiga penyewaan berjalan dan sepuluh unit armada per halaman.
- **Notifikasi, chat, dan validasi dokumen** bisa dibuka dari panel samping di desktop atau menu bawah di ponsel. Admin bisa memperbesar foto dokumen dan melihat jumlah pengajuan yang menunggu.
- **Katalog motor** menampilkan foto dengan ukuran seragam. Detail motor menunjukkan berapa kali unit sudah disewa, dihitung dari pesanan lunas yang sudah mulai berjalan.

## Riwayat versi sebelumnya

| Versi | Perubahan utama |
| --- | --- |
| **v1.2 Beta** | Dokumen harus disetujui sebelum memesan. Sewa baru bisa dimulai setelah pesanan dikonfirmasi dan lunas. Ditambahkan tanda verifikasi, antrean dokumen, dan unggahan contoh untuk demo. Galat pemesanan akibat riwayat pembatalan lama diperbaiki. |
| **v1.1.1 Beta** | Tampilan login dan pilihan akun demo disederhanakan. |
| **v1.1 Beta** | Ditambahkan chat, notifikasi, pengingat pengembalian, pemeriksaan dokumen, foto profil, peta lokasi pengambilan, dan pilihan bahasa Indonesia atau Inggris. |
| **v1.0 Beta** | Admin dapat mencatat awal penyewaan. Ditambahkan pencadangan, pemulihan data, dan dukungan Docker. |
| **v0.4** | Ditambahkan pilihan metode pembayaran, petunjuk pembayaran, dan ringkasan akhir pesanan. |
| **v0.3.3** | Filter dan pengurutan katalog diperbarui. Pembeli dapat membuka halaman detail motor. |
| **v0.3.2** | Formulir armada diperbarui agar admin lebih leluasa mengisi tahun motor dan tarif harian. |
| **v0.3.1** | Foto yang tidak muncul saat admin menambah motor diperbaiki. |
| **v0.3** | Admin dapat mengelola armada dan foto motor. Pembeli mendapat halaman profil dan formulir sewa. |
| **v0.2.1** | Struktur folder aplikasi dirapikan. Cara penggunaan tetap sama. |
| **v0.2** | Ditambahkan login dengan akses terpisah untuk admin dan pembeli. Admin dapat mengonfirmasi pesanan dan meninjau perubahan jadwal. |
| **v0.1.2** | Pembeli dapat mengubah pesanan dan melihat riwayat pembatalan. Biaya dihitung ulang saat motor atau durasi berubah. |
| **v0.1** | Pembeli dapat mencari motor, mengecek ketersediaan, memesan, dan membatalkan sewa. |
| **Versi awal** | Dashboard admin dan database lokal mulai tersedia. |

## Menjalankan demo

Dari folder proyek, jalankan perintah berikut di PowerShell.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Buka [BaliRide](http://127.0.0.1:8000) dan ketik kredensial akun lokal. Mode ini memerlukan `APP_ENV=development`. Akun contoh di kode dan riwayat Git bersifat publik. Jangan gunakan kata sandi tersebut di hosting.

1. **Pembeli** membuka menu **Dokumen** dan memilih **Debug lokal** atau **Debug asing** untuk mengirim dokumen contoh.
2. **Admin** membuka ikon **Dokumen**, memeriksa pengajuan, lalu memilih **Setujui**.
3. **Pembeli** memilih motor, tanggal sewa, dan lokasi pengambilan, lalu menyelesaikan simulasi pembayaran.
4. **Admin** mengonfirmasi pesanan dan memilih **Mulai Sewa** saat motor diserahkan.

Untuk mengulang pengujian, **Debug reset** menghapus berkas pengajuan pembeli dan mengembalikan status ke **Belum diajukan**.

## Kamera verifikasi

Di **Dokumen**, pilih **Buka kamera**, izinkan akses, lalu tekan **Ambil foto**. Kamera depan diutamakan untuk foto diri, kamera belakang untuk SIM, paspor, dan boarding pass. Gunakan **Ganti kamera** bila tersedia. Tekan **Buka kamera** lagi untuk mengulang foto. Foto dikirim saat Anda mengajukan validasi. Anda juga bisa memilih berkas JPG, PNG atau WebP hingga 5 MB.

Buka alamat HTTPS langsung di browser HP atau laptop. Untuk pengujian lokal di laptop, gunakan localhost atau 127.0.0.1. HTTP melalui IP jaringan laptop di HP tidak memenuhi [syarat akses kamera browser](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia). Pemeriksaan dokumen tetap dilakukan oleh admin.

## Hosting FastAPI

Pilih layanan yang mendukung Python 3.13 atau Docker, HTTPS dan disk privat persisten dengan dukungan SQLite WAL. Gunakan satu instans. Jika disk hilang setiap redeploy, akun, foto dan transaksi ikut hilang. Gunakan data fiktif pada layanan seperti itu.

1. Deploy dari Git dengan **Dockerfile** atau instal dengan `python -m pip install -r requirements.txt` dan jalankan `python main.py`. Aplikasi membaca `PORT` dari hosting. Gunakan `/api/v1/health` untuk pemeriksaan kesehatan. `compose.yaml` ditujukan untuk demo lokal.
2. Atur variabel berikut di panel konfigurasi atau [pengelola rahasia](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) hosting. Simpan rahasia di luar Git. Jangan unggah direktori proyek sebagai situs statis, berkas `.env`, database lokal, atau cadangan.

| Variabel | Nilai |
| --- | --- |
| `APP_ENV` | `production` (bawaan jika tidak ada `.env`) |
| `APP_ORIGIN` | URL HTTPS publik persis seperti di browser, misalnya `https://sewa.example.com`, tanpa path |
| `APP_SECRET_KEY` | Hasil baru dari `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Pertahankan saat restart. |
| `ADMIN_EMAIL` | Email admin untuk database baru |
| `ADMIN_PASSWORD` | Kata sandi unik 16–128 karakter dari pengelola kata sandi, berbeda dari kunci sesi dan sandi demo |
| `DB_PATH` | Berkas SQLite baru di volume privat yang bisa ditulis, misalnya `/data/rental_motor_bali.db` jika volume dipasang di `/data` |

3. Aktifkan pengalihan HTTP ke HTTPS di hosting. Pastikan proxy meneruskan `Host` dan `Origin` asli, serta membatasi ukuran permintaan. Terapkan pembatasan trafik di proxy jika tersedia. Pembatasan aplikasi berlaku per IP dalam satu proses. Hanya percaya header IP dari proxy hosting yang dikenal.
4. Saat database baru dibuat, hanya satu akun admin yang ditambahkan. Setelah berhasil masuk dan memastikan disk persisten, Anda bisa menghapus `ADMIN_PASSWORD` dari panel. Mengubah variabel ini tidak mengganti sandi akun yang sudah ada. Daftarkan pembeli melalui **Daftar Pembeli Baru** dengan sandi baru. Periksa contoh armada dan lokasi sebelum membuka layanan.
5. Uji login, kamera, persetujuan dokumen, dan pemesanan dengan data contoh. Mode produksi menonaktifkan API dokumentasi, reset simulasi dan pembayaran debug. Pembayaran di tempat tersedia tanpa gateway. Setelah mengonfirmasi pesanan dan menerima pembayaran, admin membuka **Daftar Pesanan → Catat pembayaran → Mulai Sewa**.
6. Batasi akses ke database dan cadangan. Tentukan masa simpan dan penghapusan dokumen, jadwalkan backup privat dan uji pemulihan. Periksa `git status` sebelum push. Jika rahasia pernah masuk ke riwayat Git, ganti rahasia tersebut.

## Panduan teknis

BaliRide menggunakan FastAPI dan SQLite. Database dibuat otomatis di `database/rental_motor_bali.db`. Jalankan tes dengan `.\.venv\Scripts\python.exe -m pytest -q`.

Lihat [panduan pengujian, Docker, dan pemulihan data](EVALUASI.md) atau [dokumentasi API lokal](http://127.0.0.1:8000/docs).
