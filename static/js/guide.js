"use strict";

(() => {
    const guide = document.getElementById("page-guide");
    const main = guide.closest("main");
    const page = guide.dataset.topic;
    const title = document.getElementById("guide-title");
    const text = document.getElementById("guide-text");
    const link = guide.querySelector("a");
    const key = "baliride.dismissedGuide";
    const preferenceKey = "baliride.guides." + (guide.dataset.owner || "guest");
    let enabled = guide.dataset.enabled === "1";
    const tips = {
        settings: {
            id: ["Sesuaikan BaliRide", "Buka Keamanan & Akun untuk memeriksa riwayat masuk. Matikan Pesan bantuan untuk menyembunyikan panduan di semua halaman."],
            en: ["Make BaliRide yours", "Open Account & security to review your sign-ins. Turn off Help messages to hide tips on every page."],
        },
        login: {
            id: ["Mulai di BaliRide", "Masuk dengan email dan kata sandi Anda. Belum punya akun? Pilih Daftar Pembeli Baru."],
            en: ["Getting started", "Sign in with your email and password. New here? Select Create an account."],
        },
        register: {
            id: ["Buat akun untuk menyewa", "Gunakan email dan nomor WhatsApp aktif. Setelah mendaftar, Anda bisa langsung mencari motor di katalog."],
            en: ["Create a rental account", "Use an active email address and WhatsApp number. Once you sign up, you can browse the catalog right away."],
        },
        catalog: {
            id: ["Cari dan sewa motor", "Ketik merek atau model, lalu gunakan filter tarif dan ketersediaan. Buka Detail & Jadwal untuk mengecek tanggal atau pilih Sewa Motor Ini untuk mengisi formulir."],
            en: ["Find and rent a motorcycle", "Search by brand or model, then filter by daily rate and availability. Choose Details & dates to check the schedule or Rent this motorcycle to start booking."],
        },
        noResults: {
            id: ["Coba pencarian lain", "Periksa ejaan merek atau model. Pilih Reset untuk menghapus semua filter, lalu coba lagi."],
            en: ["Try another search", "Check the spelling of the brand or model. Select Reset to clear all filters and try again."],
        },
        detail: {
            id: ["Cek jadwal sebelum menyewa", "Ketuk foto untuk memperbesar. Hindari tanggal di Jadwal Terpesan, lalu pilih Sewa Motor Ini untuk menentukan tanggal dan lokasi pengambilan."],
            en: ["Check dates before you book", "Tap a photo to enlarge it. Avoid the dates listed under Booked dates, then select Rent this motorcycle to choose your dates and pickup location."],
        },
        maintenance: {
            id: ["Motor sedang dalam perawatan", "Pilih motor lain di katalog. Centang Hanya yang tersedia untuk melihat motor yang siap disewa.", "Buka katalog"],
            en: ["This motorcycle is under maintenance", "Choose another motorcycle from the catalog. Select Available only to see motorcycles ready to rent.", "Browse motorcycles"],
            href: "/katalog",
        },
        checkout: {
            id: ["Atur jadwal dan biaya sewa", "Pilih motor, tanggal, dan lokasi pengambilan. Total dihitung dari tarif harian × lama sewa. Pilih metode pembayaran dan cek kontak Anda sebelum memesan."],
            en: ["Plan your rental", "Choose a motorcycle, dates and pickup location. Your total is the daily rate times the number of days. Choose how to pay and check your contact details before booking."],
        },
        verification: {
            id: ["Sebelum memesan", "Pilih motor, tanggal, dan lokasi pengambilan. Dokumen Anda harus disetujui sebelum Anda bisa melanjutkan ke pembayaran.", "Cek status dokumen"],
            en: ["Before you book", "Choose a motorcycle, dates and a pickup location. Your documents must be approved before you can proceed to payment.", "Check document status"],
            href: "/dokumen",
        },
        unverified: {
            id: ["Verifikasi dokumen sebelum memesan", "Pilih tanggal dan lokasi pengambilan, lalu cek total sebelum memilih cara bayar. Admin perlu menyetujui dokumen Anda sebelum pesanan bisa dikirim.", "Verifikasi dokumen"],
            en: ["Verify your documents before booking", "Choose dates and a pickup location, then check the total before choosing how to pay. Our team must approve your documents before you can book.", "Verify documents"],
            href: "/dokumen",
        },
        pending: {
            id: ["Dokumen sedang diperiksa", "Anda bisa memilih tanggal, lokasi, dan metode pembayaran sekarang. Tunggu pemberitahuan persetujuan sebelum mengirim pesanan.", "Cek status dokumen"],
            en: ["Your documents are under review", "You can choose dates, a pickup location and a payment method now. Wait for the approval notification before submitting your booking.", "Check document status"],
            href: "/dokumen",
        },
        rejected: {
            id: ["Perbaiki dokumen sebelum memesan", "Baca catatan admin dan kirim ulang berkas yang diminta. Setelah disetujui, kembali ke formulir ini untuk melanjutkan pesanan.", "Perbaiki dokumen"],
            en: ["Update your documents before booking", "Read the review note and resubmit your documents. Once approved, return to this form to finish booking.", "Update documents"],
            href: "/dokumen",
        },
        local: {
            id: ["Ajukan verifikasi untuk menyewa", "Unggah foto diri sambil memegang KTP dan foto SIM secara terpisah. Isi alamat rumah, lalu pilih Ajukan validasi. Cek hasilnya di Notifikasi."],
            en: ["Get verified to rent", "Upload a photo of yourself holding your Indonesian ID (KTP) and a separate photo of your driving licence. Enter your home address and select Submit for review. Check Notifications for the result."],
        },
        foreign: {
            id: ["Lengkapi dokumen luar negeri", "Unggah foto diri sambil memegang ID luar negeri. Sertakan foto izin mengemudi, paspor, dan boarding pass di kolom masing-masing. Cek hasilnya di Notifikasi."],
            en: ["Using a foreign ID", "Upload a photo of yourself holding your foreign ID. Add separate photos of your driving licence, passport and boarding pass. Check Notifications for the result."],
        },
        review: {
            id: ["Tunggu hasil verifikasi", "Cek Notifikasi untuk hasil pemeriksaan. Anda tidak perlu mengirim ulang selama dokumen diperiksa. Jika ada pertanyaan, hubungi admin lewat Chat."],
            en: ["Waiting for approval", "Check Notifications for the result. You don’t need to resubmit while the review is in progress. Use Chat to contact our team if you have questions."],
        },
        resubmit: {
            id: ["Periksa catatan admin", "Perbaiki bagian yang ditolak, lalu unggah kembali semua berkas dan pilih Kirim ulang. Pengajuan baru menggantikan berkas sebelumnya."],
            en: ["Check the review note", "Correct the issue in the review note, upload all required files again and select Resubmit. This replaces your previous submission."],
        },
        approved: {
            id: ["Dokumen sudah disetujui", "Kembali ke tab formulir sewa untuk melanjutkan pesanan, atau pilih motor dari katalog. Anda tidak perlu mengunggah ulang dokumen.", "Buka katalog"],
            en: ["Your documents are approved", "Return to your booking tab to continue or choose a motorcycle from the catalog. You don’t need to upload your documents again.", "Browse motorcycles"],
            href: "/katalog",
        },
        payment: {
            id: ["Periksa rincian pembayaran", "Cocokkan total dan metode pembayaran dengan ringkasan pesanan. Ikuti langkah pembayaran di bawah. Tombol Debug hanya untuk simulasi."],
            en: ["Check your payment details", "Check the total and payment method against the booking summary. Follow the steps below. The Debug button only simulates payment."],
        },
        paid: {
            id: ["Pembayaran sudah tercatat", "Tidak perlu membayar lagi. Buka ringkasan akhir untuk melihat lokasi pengambilan dan menyimpan bukti sewa.", "Lihat ringkasan"],
            en: ["Payment received", "You don’t need to pay again. Open the final summary to see the pickup location and save your receipt.", "View summary"],
            href: "/sewa/selesai/",
        },
        cancelled: {
            id: ["Pesanan sudah dibatalkan", "Jangan lanjutkan pembayaran. Untuk memilih jadwal baru, buka Pemesanan Saya dan pilih Sewa Lagi.", "Pemesanan Saya"],
            en: ["Booking cancelled", "Do not continue to payment. To choose new dates, open My bookings and select Rent again.", "My bookings"],
            href: "/pemesanan",
        },
        summary: {
            id: ["Siapkan pengambilan motor", "Simpan kode booking dan bukti sewa. Cek alamat pengambilan dan pantau konfirmasi admin di Pemesanan Saya.", "Pemesanan Saya"],
            en: ["Prepare for pickup", "Save your booking code and receipt. Check the pickup address and track confirmation in My bookings.", "My bookings"],
            href: "/pemesanan",
        },
        unpaid: {
            id: ["Pesanan belum lunas", "Periksa jadwal dan total sewa. Lanjutkan ke halaman pembayaran untuk melihat petunjuk sesuai metode yang Anda pilih.", "Lanjutkan Bayar"],
            en: ["Payment pending", "Review your dates and rental total. Continue to payment for instructions specific to your selected method.", "Continue to payment"],
            href: "/sewa/pembayaran/",
        },
        orders: {
            id: ["Lacak dan kelola pesanan", "Cari berdasarkan kode booking, motor, atau status. Pilihan untuk membayar, mengubah jadwal, atau membatalkan bergantung pada status pesanan. Butuh bantuan? Buka Chat."],
            en: ["Track and manage your bookings", "Search by booking code or motorcycle, or select a status tab. Payment, date changes and cancellation depend on booking status. Need help? Open Chat."],
        },
        empty: {
            id: ["Belum ada pesanan", "Pilih motor dari katalog untuk membuat pesanan pertama. Setelah memesan, Anda bisa melacak statusnya di sini.", "Buka katalog"],
            en: ["No bookings yet", "Choose a motorcycle from the catalog to make your first booking. You can track it here once you’ve booked.", "Browse motorcycles"],
            href: "/katalog",
        },
        profile: {
            id: ["Perbarui data akun", "Ubah nama, email, atau nomor telepon, lalu pilih Simpan. Kosongkan kolom kata sandi jika tidak ingin mengubahnya. Ketuk status dokumen untuk melihat hasil verifikasi."],
            en: ["Update your account", "Edit your name, email or phone number and select Save. Leave the password field blank to keep your current password. Select your document status to see the review result."],
        },
        changed: {
            id: ["Status dokumen berubah", "Muat ulang halaman ini untuk melihat hasil pemeriksaan dan catatan terbaru dari admin.", "Muat ulang halaman"],
            en: ["Your document status has changed", "Reload this page to see the latest review result and any notes from our team.", "Reload page"],
            href: "/dokumen",
        },
        completed: {
            id: ["Simpan bukti sewa", "Salin kode booking atau cetak bukti sewa. Untuk memesan motor yang sama, buka Pemesanan Saya dan pilih Sewa Lagi.", "Pemesanan Saya"],
            en: ["Keep your receipt", "Copy your booking code or print your receipt. To book the same motorcycle again, open My bookings and select Rent again.", "My bookings"],
            href: "/pemesanan",
        },
    };

    // Keep a dismissal through refreshes and query changes, until a different page opens.
    let dismissed = false;
    function restore() {
        try {
            const path = sessionStorage.getItem(key);
            dismissed = path === location.pathname;
            if (path && !dismissed) sessionStorage.removeItem(key);
        } catch {
            dismissed = !!history.state?.guideDismissed;
        }
        render();
    }
    guide.querySelector("button").addEventListener("click", () => {
        dismissed = true;
        guide.hidden = true;
        try { sessionStorage.setItem(key, location.pathname); }
        catch { history.replaceState({...history.state, guideDismissed: true}, ""); }
    });
    window.addEventListener("pageshow", event => {
        if (event.persisted) {
            readPreference();
            restore();
        }
    });
    function readPreference() {
        try {
            const stored = localStorage.getItem(preferenceKey);
            if (stored !== null) {
                enabled = stored === "1";
                const toggle = document.querySelector('[name="guides_enabled"]');
                if (toggle) toggle.defaultChecked = toggle.checked = enabled;
            }
        } catch { /* Keep the server preference when storage is unavailable. */ }
    }
    window.addEventListener("storage", event => {
        if (event.key !== preferenceKey) return;
        readPreference();
        render();
    });
    document.addEventListener("guides-changed", event => {
        enabled = event.detail;
        try {
            localStorage.setItem(preferenceKey, enabled ? "1" : "0");
            localStorage.setItem("baliride.guides.guest", enabled ? "1" : "0");
        } catch { /* The account setting is already saved on the server. */ }
        render();
    });

    const panel = document.getElementById("ride-panel");
    const kind = document.querySelector("#doc-upload [name=kind]");
    function currentTopic() {
        if (page === "login") {
            return document.getElementById("tab-register").getAttribute("aria-selected") === "true" ? "register" : "login";
        }
        if (page === "checkout") {
            const status = panel.dataset.document;
            if (status === "Menunggu Validasi") return "pending";
            if (status === "Ditolak") return "rejected";
            if (status === "Belum diajukan") return "unverified";
            return status === "Valid" ? "checkout" : "verification";
        }
        if (page === "documents") {
            const status = document.querySelector(".doc-status").dataset.status;
            if (panel.dataset.document && panel.dataset.document !== status) return "changed";
            if (status === "Valid") return "approved";
            if (status === "Menunggu Validasi") return "review";
            if (status === "Ditolak") return "resubmit";
            return kind.value;
        }
        // Wait for booking or motorcycle data before recommending an action.
        if (["detail", "payment", "summary", "orders"].includes(page)) return main.dataset.guide;
        return main.dataset.guide || page;
    }

    // Updating a tip never reopens it after dismissal.
    let lastTopic, lastLanguage;
    function render() {
        const topic = currentTopic();
        const tip = tips[topic];
        guide.hidden = !enabled || dismissed || !tip;
        if (guide.hidden) return;
        const lang = document.documentElement.lang === "en" ? "en" : "id";
        if (topic === lastTopic && lang === lastLanguage) return;
        lastTopic = topic;
        lastLanguage = lang;
        const [heading, body, action] = tip[lang];
        title.textContent = heading;
        text.textContent = body;
        link.hidden = !action;
        link.textContent = action || "";
        if (action) {
            if (page === "checkout") link.textContent += lang === "en" ? " (new tab)" : " (tab baru)";
            link.href = tip.href;
            if (topic === "paid" || topic === "unpaid") {
                link.href += encodeURIComponent(main.dataset.bookingCode);
            }
        }
    }

    const observer = new MutationObserver(render);
    observer.observe(document.documentElement, {attributeFilter: ["lang"]});
    observer.observe(main, {attributeFilter: ["data-guide"]});
    if (page === "login") {
        observer.observe(document.getElementById("tab-register"), {attributeFilter: ["aria-selected"]});
    }
    if (page === "checkout" || page === "documents") {
        observer.observe(panel, {attributeFilter: ["data-document"]});
    }
    kind?.addEventListener("change", render);
    if (!guide.dataset.owner) readPreference();
    restore();
})();
