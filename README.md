# BaliRide — Penyewaan Motor di Bali

**v1.3 · Rilis 16 Desember 2026**

BaliRide membantu pembeli mencari motor, mengajukan dokumen, dan memesan motor. Admin dapat memeriksa dokumen, mengelola armada, serta memantau penyewaan sampai motor dikembalikan.

> **Untuk demo.** Pembayaran masih berupa simulasi. Gunakan akun dan dokumen contoh karena foto, alamat, dan percakapan tersimpan di database lokal serta cadangannya.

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
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Buka [BaliRide](http://127.0.0.1:8000), lalu pilih **Debug Pembeli** atau **Debug Admin** untuk mengisi data login.

1. **Pembeli** membuka menu **Dokumen** dan memilih **Debug lokal** atau **Debug asing** untuk mengirim dokumen contoh.
2. **Admin** membuka ikon **Dokumen**, memeriksa pengajuan, lalu memilih **Setujui**.
3. **Pembeli** memilih motor, tanggal sewa, dan lokasi pengambilan, lalu menyelesaikan simulasi pembayaran.
4. **Admin** mengonfirmasi pesanan dan memilih **Mulai Sewa** saat motor diserahkan.

Untuk mengulang pengujian, **Debug reset** menghapus berkas pengajuan pembeli dan mengembalikan status ke **Belum diajukan**.

## Panduan teknis

BaliRide menggunakan FastAPI dan SQLite. Database dibuat otomatis di `database/rental_motor_bali.db`. Jalankan tes dengan `.\.venv\Scripts\python.exe -m pytest -q`.

Lihat [panduan pengujian, Docker, dan pemulihan data](EVALUASI.md) atau [dokumentasi API lokal](http://127.0.0.1:8000/docs).
