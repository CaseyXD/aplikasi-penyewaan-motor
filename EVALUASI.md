# Evaluasi BaliRide terhadap proposal

Acuan evaluasi adalah Tabel 2.2 halaman 3–4 serta Lampiran A halaman 19–20 dalam *Tugas Pertemuan 11*. Status ini menggambarkan versi lokal setelah perbaikan. Penerimaan akhir masih memerlukan staging dan persetujuan pengguna.

## Pemetaan kebutuhan dan panduan pengguna

ID KF berikut merupakan usulan untuk ditinjau tim. Setiap ID dipetakan ke satu fitur.

| Fitur | Prioritas | Kebutuhan dan alur uji | Hasil lokal |
|---|---|---|---|
| F-01 | Must | KF-01 melihat spesifikasi dan tarif, KF-02 melihat status di /katalog | Tersedia |
| F-02 | Must | KF-03 mencari model, KF-04 memfilter kategori, harga dan status | Batas minimum ditambahkan. API mendukung rentang harga |
| F-03 | Must | KF-05 membuka detail, KF-06 membaca persyaratan | Ditambahkan KTP, SIM C dan durasi 1–60 hari sesuai formulir dan validasi yang ada. Pengajuan dokumen akun ditinjau admin secara manual. Status simulasi pembayaran tetap terpisah |
| F-04 | Should | KF-07 memilih Indonesia atau English di navigasi | Pilihan bahasa tersimpan di browser untuk kedua portal, termasuk alur transaksi. Konten pengguna dan sebagian pesan server tetap dalam bahasa asal |
| F-05 | Must | KF-08 mengecek jadwal, KF-09 memilih lokasi dan durasi, KF-10 mengajukan pesanan | Tes memeriksa konflik, status Menunggu dan tarif harian dikali selisih tanggal. Tanggal lampau ditolak menurut WITA. Aturan lama tetap menganggap tanggal pengembalian terpakai |
| F-06 | Should | KF-11 membuka /pemesanan dan melihat status | Riwayat pembatalan mengikuti ID akun. Daftar menampilkan maksimal 50 hasil |
| F-07 | Must | KF-12 mendaftar, KF-13 masuk dan keluar, KF-14 membatasi peran | Hash dan registrasi tersedia. Tes akses 403 dan pencabutan sesi lulus. Sesi lama tanpa ID harus login ulang |
| F-08 | Must | KF-15 menambah, mengubah dan menghapus unit di /admin/armada, KF-16 mengubah harga dan status | Tes CRUD, filter dan pembaruan katalog lulus. Unggahan diperiksa ukuran dan tanda pengenal format, tanpa dekode penuh |
| F-09 | Must | KF-17 memfilter di /admin/dashboard, KF-18 mengonfirmasi, memulai, menyelesaikan atau menolak | Gunakan Mulai Sewa saat serah terima. Status Berjalan tersedia. Alur lama dari Dikonfirmasi langsung ke Selesai tetap tersedia. Pencarian menampilkan 20 hasil terbaru |
| F-10 | Should | KF-19 melihat jumlah per status | Ringkasan mencakup pembatalan pelanggan tanpa batas hitung 200 |

## Verifikasi dan operasi

Browser mengakses FastAPI yang menyajikan HTML Jinja, JavaScript dan REST API. Pengontrol memeriksa peran dan membaca atau menulis SQLite. Dalam mode pengembangan, kontrak tersedia di /docs dan /openapi.json. Saat aplikasi dimulai, init_db membuat tabel yang belum tersedia. Jalankan dari direktori proyek.

- Gunakan `python main.py` dalam lingkungan virtual. Jalankan `python -m pytest -qs -p no:cacheprovider` untuk tes dengan basis data sementara.
- Hasil lokal pada 15 Desember 2026 mencapai 20 dari 20 tes dengan FastAPI 0.115.6 maupun 0.165.0. Ada peringatan deprekasi dependensi. Respons API 100 motor sekitar 0,01 detik dengan TestClient. Ukur pemuatan gambar, tampilan seluler, bahasa dan waktu render di browser secara terpisah.
- Untuk lingkungan uji Docker gunakan `docker compose up --build`. Akses http://127.0.0.1:8000 dan periksa /api/v1/health. Volume rental terpisah dari database lokal. Gunakan APP_SECRET_KEY acak privat untuk mempertahankan sesi setelah restart. Tanpa nilai ini aplikasi membuat kunci sementara.
- Compose menjalankan backup setelah web sehat dan tiap 24 jam selama layanan berjalan. Salinan tersimpan dalam volume archives. Di luar Docker jalankan `python backup.py` untuk satu salinan di database/archives. Batasi akses, pantau ruang penyimpanan dan tetapkan retensi karena arsip berisi data pelanggan dan tidak dihapus otomatis.
- Uji pemulihan lokal menggunakan SQLite backup ke berkas baru, pemeriksaan integritas dan hitungan 100 unit. Untuk memulihkan secara manual, hentikan aplikasi, pertahankan berkas lama beserta WAL dan SHM, salin arsip ke nama baru, arahkan DB_PATH ke salinan, jalankan aplikasi dan cek health, katalog dan riwayat. Untuk kembali, hentikan aplikasi dan pulihkan DB_PATH sebelumnya.
- GitHub Actions disiapkan untuk push dan pull request. Jalankan tes sebelum mengajukan perubahan, sertakan hasil dan minta tinjauan satu rekan. Belum ada bukti eksekusi CI atau build Docker di mesin ini.

## Syarat penerimaan yang masih terbuka

1. Periksa rancangan, ERD, contoh OpenAPI, persetujuan kebutuhan, cabang Git, dan laporan akhir bersama tim. Bukti lengkap belum tersedia di repositori.
2. Uji di staging terpisah dengan HTTPS, pengawasan uptime dan notifikasi, pembatasan akses server, backup terjadwal dan uji rollback. Deployment otomatis dan produksi publik belum dilakukan. Jangan mengekspos konfigurasi pengujian ini ke internet.
3. Minta sedikitnya tiga responden menjalankan alur cari–pesan, kelola armada dan kelola pesanan. Catat peran, tanggal, hasil aktual, kendala, tindakan koreksi serta persetujuan tertulis pengelola.
4. Tombol login debug telah dihapus. Simulasi pembayaran hanya tersedia di mode pengembangan. Uji kembali konfigurasi HTTPS, kamera perangkat, dan penyimpanan privat pada hosting.
