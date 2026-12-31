"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const root = document.getElementById("payment-root");
    const bookingCode = root.dataset.bookingCode;

    const el = {
        error: document.getElementById("payment-error"),
        content: document.getElementById("payment-content"),
        statusBanner: document.getElementById("payment-status-banner"),
        waitTitle: document.getElementById("wait-banner-title"),
        waitSub: document.getElementById("wait-banner-sub"),
        countdown: document.getElementById("payment-countdown"),
        docBadge: document.getElementById("doc-status-badge"),
        payMethodHeading: document.getElementById("pay-method-heading"),
        payChannelSub: document.getElementById("pay-channel-sub"),
        payStatusPill: document.getElementById("pay-status-pill"),
        refLabel: document.getElementById("ref-label"),
        refCode: document.getElementById("payment-ref-code"),
        copyRefBtn: document.getElementById("copy-ref-btn"),
        qrisBox: document.getElementById("qris-preview-box"),
        guideSteps: document.getElementById("payment-guide-steps"),
        debugPayBox: document.getElementById("debug-pay-box"),
        debugPayBtn: document.getElementById("debug-pay-btn"),
        alreadyPaidBox: document.getElementById("already-paid-box"),
        summaryThumb: document.getElementById("summary-motor-thumb"),
        summaryMotorName: document.getElementById("summary-motor-name"),
        summaryMotorMeta: document.getElementById("summary-motor-meta"),
        summaryCustomer: document.getElementById("summary-customer"),
        summaryDates: document.getElementById("summary-dates"),
        summaryPickup: document.getElementById("summary-pickup"),
        summaryRateDays: document.getElementById("summary-rate-days"),
        summaryTotal: document.getElementById("summary-total"),
    };

    let countdownSeconds = 24 * 60 * 60 - 1;

    function startCountdown() {
        function renderClock() {
            const hrs = String(Math.floor(countdownSeconds / 3600)).padStart(2, "0");
            const mins = String(Math.floor((countdownSeconds % 3600) / 60)).padStart(2, "0");
            const secs = String(countdownSeconds % 60).padStart(2, "0");
            el.countdown.textContent = hrs + ":" + mins + ":" + secs;
            if (countdownSeconds > 0) countdownSeconds -= 1;
        }
        renderClock();
        setInterval(renderClock, 1000);
    }

    function getGuideSteps(method, channel, totalStr, refCode) {
        if (method === "Transfer Bank - Virtual Account") {
            return [
                "Buka aplikasi Mobile Banking atau ATM sesuai channel (" + channel + ").",
                "Pilih menu Transfer > Virtual Account Billing.",
                "Masukkan nomor Virtual Account " + refCode + ".",
                "Pastikan nama merchant BaliRide dan nominal " + totalStr + " sudah sesuai, lalu konfirmasi PIN.",
            ];
        }
        if (method === "QRIS") {
            return [
                "Buka aplikasi pembayaran (GoPay, OVO, DANA, ShopeePay, atau Mobile Banking berlogo QRIS).",
                "Pilih menu Scan / Bayar QR.",
                "Arahkan kamera ke kode QRIS BaliRide Official di atas.",
                "Periksa nominal " + totalStr + " lalu masukkan PIN untuk menyelesaikan pembayaran.",
            ];
        }
        if (method === "E-Wallet") {
            return [
                "Buka aplikasi " + channel + " di ponsel Anda.",
                "Pilih menu Bayar / Transfer ke Merchant BaliRide dengan kode referensi " + refCode + ".",
                "Periksa nominal tagihan sebesar " + totalStr + ".",
                "Konfirmasi pembayaran dengan PIN / biometrik e-wallet Anda.",
            ];
        }
        if (method === "Kartu Kredit/Debit") {
            return [
                "Pastikan kartu Visa / Mastercard / JCB Anda aktif untuk transaksi online (3D Secure).",
                "Periksa kode transaksi " + refCode + " dan total tagihan " + totalStr + ".",
                "Lanjutkan otorisasi OTP bank penerbit kartu.",
            ];
        }
        return [
            "Datang ke lokasi pengambilan unit sesuai jadwal sewa.",
            "Tunjukkan kode booking " + bookingCode + " beserta KTP & SIM C asli ke petugas Hub BaliRide.",
            "Lakukan pembayaran sebesar " + totalStr + " secara tunai atau melalui mesin EDC.",
        ];
    }

    function renderBooking(b) {
        const valid = b.document_status === "Valid";
        el.docBadge.dataset.status = b.document_status;
        el.docBadge.textContent = valid ? "✓ Terverifikasi" : b.document_status;
        const title = document.getElementById("doc-valid-title");
        title.closest(".doc-valid-card").dataset.status = b.document_status;
        title.textContent = valid ? "Dokumen Anda valid" : "Dokumen Anda belum valid";
        el.payMethodHeading.textContent = "Cara Bayar: " + b.payment_method;
        el.payChannelSub.textContent = "Channel: " + b.payment_channel;
        el.refCode.textContent = b.payment_reference || b.booking_code;

        if (b.payment_method === "QRIS") {
            el.refLabel.textContent = "ID Transaksi QRIS";
            el.qrisBox.classList.remove("hidden");
        } else if (b.payment_method === "Bayar di Tempat (COD)") {
            el.refLabel.textContent = "Kode Pembayaran di Hub";
            el.qrisBox.classList.add("hidden");
        } else {
            el.refLabel.textContent = "Nomor Referensi / Virtual Account";
            el.qrisBox.classList.add("hidden");
        }

        const totalStr = idrFormatter.format(b.total_cost);
        el.guideSteps.replaceChildren();
        getGuideSteps(b.payment_method, b.payment_channel, totalStr, b.payment_reference || b.booking_code)
            .forEach((stepText) => {
                const li = document.createElement("li");
                li.textContent = stepText;
                el.guideSteps.appendChild(li);
            });

        el.summaryThumb.replaceChildren();
        if (b.motor_cover_image) {
            const img = document.createElement("img");
            img.src = b.motor_cover_image;
            img.alt = b.motor_name;
            el.summaryThumb.appendChild(img);
        } else {
            const span = document.createElement("span");
            span.textContent = "Foto Unit";
            el.summaryThumb.appendChild(span);
        }

        el.summaryMotorName.textContent = b.motor_name;
        el.summaryMotorMeta.textContent = b.category_name + " • Plat " + b.plate_number;
        el.summaryCustomer.textContent = b.customer_name;
        el.summaryDates.textContent = b.start_date + " s/d " + b.end_date;
        el.summaryPickup.textContent = b.pickup_location;
        el.summaryRateDays.textContent = idrFormatter.format(b.daily_rate_snapshot) + " × " + b.duration_days + " hr";
        el.summaryTotal.textContent = totalStr;

        if (b.payment_status === "Lunas") {
            el.payStatusPill.className = "pill pill-paid";
            el.payStatusPill.textContent = "Lunas";
            el.waitTitle.textContent = "Pembayaran Sudah Lunas";
            el.waitSub.textContent = "Kode Booking " + b.booking_code + " sudah terbayar. Anda dapat melihat ringkasan akhir.";
            el.countdown.textContent = "LUNAS";
            el.debugPayBox?.classList.add("hidden");
            el.alreadyPaidBox.classList.remove("hidden");
        } else {
            el.payStatusPill.className = "pill pill-unpaid";
            el.payStatusPill.textContent = "Menunggu Pembayaran";
        }
    }

    async function loadBooking() {
        try {
            const res = await fetch("/api/v1/bookings/" + encodeURIComponent(bookingCode), {
                headers: { Accept: "application/json" },
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Pesanan tidak ditemukan.");
            }
            renderBooking(body);
            root.dataset.guide = body.status === "Dibatalkan" ? "cancelled"
                : body.payment_status === "Lunas" ? "paid" : "payment";
        } catch (err) {
            el.error.textContent = err.message;
            el.error.classList.remove("hidden");
            el.content.classList.add("hidden");
            el.statusBanner.classList.add("hidden");
        }
    }

    el.copyRefBtn.addEventListener("click", async () => {
        const text = el.refCode.textContent.trim();
        if (!text) return;
        try {
            await navigator.clipboard.writeText(text);
            el.copyRefBtn.textContent = "Tersalin!";
            setTimeout(() => {
                el.copyRefBtn.textContent = "Salin Nomor";
            }, 1500);
        } catch (_err) {
            el.copyRefBtn.textContent = "Salin Manual";
        }
    });

    el.debugPayBtn?.addEventListener("click", async () => {
        el.debugPayBtn.disabled = true;
        el.debugPayBtn.textContent = "Memproses Pembayaran...";
        el.error.classList.add("hidden");

        try {
            const res = await fetch("/api/v1/bookings/" + encodeURIComponent(bookingCode) + "/debug-pay", {
                method: "POST",
                headers: { Accept: "application/json" },
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal memproses debug payment.");
            }
            window.location.href = "/sewa/selesai/" + encodeURIComponent(bookingCode);
        } catch (err) {
            el.error.textContent = err.message;
            el.error.classList.remove("hidden");
            el.debugPayBtn.disabled = false;
            el.debugPayBtn.textContent = "Debug: Pembayaran Berhasil";
        }
    });

    if (el.debugPayBtn) startCountdown();
    loadBooking();
})();
