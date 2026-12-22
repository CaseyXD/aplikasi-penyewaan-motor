"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const root = document.getElementById("summary-root");
    const bookingCode = root.dataset.bookingCode;

    const el = {
        error: document.getElementById("summary-error"),
        hero: document.getElementById("receipt-hero"),
        timelinePanel: document.getElementById("timeline-panel"),
        content: document.getElementById("receipt-content"),
        headline: document.getElementById("receipt-headline"),
        subline: document.getElementById("receipt-subline"),
        badgeCode: document.getElementById("badge-booking-code"),
        badgePay: document.getElementById("badge-payment-status"),
        badgeDoc: document.getElementById("badge-doc-status"),
        badgeOrder: document.getElementById("badge-order-status"),
        copyCodeBtn: document.getElementById("copy-code-btn"),
        timeline: document.getElementById("order-timeline"),
        motorThumb: document.getElementById("final-motor-thumb"),
        motorName: document.getElementById("final-motor-name"),
        motorSpecs: document.getElementById("final-motor-specs"),
        rentalDl: document.getElementById("final-rental-dl"),
        pickupDl: document.getElementById("final-pickup-dl"),
        payMethod: document.getElementById("final-pay-method"),
        payChannel: document.getElementById("final-pay-channel"),
        payRef: document.getElementById("final-pay-ref"),
        paidAt: document.getElementById("final-paid-at"),
        subtotal: document.getElementById("final-subtotal"),
        total: document.getElementById("final-total"),
        printBtn: document.getElementById("print-receipt-btn"),
    };

    function populateDl(container, entries) {
        container.replaceChildren();
        entries.forEach(([label, val]) => {
            const box = document.createElement("div");
            const dt = document.createElement("dt");
            dt.textContent = label;
            const dd = document.createElement("dd");
            dd.textContent = val;
            box.append(dt, dd);
            container.appendChild(box);
        });
    }

    function renderTimeline(b) {
        el.timeline.replaceChildren();
        const isPaid = b.payment_status === "Lunas";
        const isConfirmed = b.status === "Dikonfirmasi" || b.status === "Berjalan" || b.status === "Selesai";
        const isDone = b.status === "Selesai";

        const steps = [
            {
                title: isPaid ? "1. Pembayaran Lunas" : "1. Menunggu Pembayaran",
                sub: isPaid ? (b.payment_channel + " • Lunas") : "Selesaikan pembayaran di tahap 2",
                state: isPaid ? "is-done" : "is-current",
            },
            {
                title: "2. Validasi Dokumen",
                sub: "Dokumen: " + b.document_status,
                state: b.document_status === "Valid" ? "is-done" : "is-current",
            },
            {
                title: isConfirmed ? "3. Unit Dikonfirmasi" : "3. Konfirmasi Admin",
                sub: isConfirmed ? "Status unit Disewa & siap dipakai" : "Menunggu konfirmasi pengelola BaliRide",
                state: isConfirmed ? "is-done" : (isPaid ? "is-current" : ""),
            },
            {
                title: isDone ? "4. Sewa Selesai" : "4. Ambil Unit di Hub",
                sub: b.pickup_location + " (" + b.start_date + ")",
                state: isDone ? "is-done" : (isConfirmed ? "is-current" : ""),
            },
        ];

        steps.forEach((s) => {
            const card = document.createElement("div");
            card.className = "timeline-item" + (s.state ? " " + s.state : "");
            const title = document.createElement("div");
            title.className = "timeline-title";
            title.textContent = s.title;
            const sub = document.createElement("div");
            sub.className = "timeline-sub";
            sub.textContent = s.sub;
            card.append(title, sub);
            el.timeline.appendChild(card);
        });
    }

    function renderSummary(b) {
        el.badgeCode.textContent = "Kode: " + b.booking_code;
        el.badgePay.textContent = "Pembayaran: " + b.payment_status;
        el.badgeDoc.dataset.status = b.document_status;
        el.badgeDoc.textContent = b.document_status === "Valid" ? "✓ Terverifikasi" : "Dokumen: " + b.document_status;
        el.badgeOrder.textContent = "Status Pesanan: " + b.status;

        if (b.payment_status !== "Lunas") {
            el.headline.textContent = "Pesanan Tersimpan — Menunggu Pembayaran";
            el.subline.textContent = "Selesaikan pembayaran Anda agar pesanan dapat segera diproses admin.";
        }

        renderTimeline(b);

        el.motorThumb.replaceChildren();
        if (b.motor_cover_image) {
            const img = document.createElement("img");
            img.src = b.motor_cover_image;
            img.alt = b.motor_name;
            el.motorThumb.appendChild(img);
        } else {
            const span = document.createElement("span");
            span.textContent = "Foto Unit";
            el.motorThumb.appendChild(span);
        }

        el.motorName.textContent = b.motor_name;
        el.motorSpecs.textContent =
            b.category_name +
            (b.motor_cc ? " • " + b.motor_cc + " cc" : "") +
            (b.motor_transmission ? " • " + b.motor_transmission : "") +
            " • Plat " + b.plate_number;

        populateDl(el.rentalDl, [
            ["Kode Booking", b.booking_code],
            ["Tanggal Sewa", b.start_date + " s/d " + b.end_date],
            ["Durasi Sewa", b.duration_days + " hari"],
            ["Tarif Harian", idrFormatter.format(b.daily_rate_snapshot) + " / hari"],
            ["Catatan Penyewa", b.notes || "-"],
            ["Status Pesanan", b.status],
        ]);

        populateDl(el.pickupDl, [
            ["Nama Penyewa", b.customer_name],
            ["Email / Telepon", b.customer_email + " • " + b.customer_phone],
            ["Hub Pengambilan", b.pickup_location + " (" + b.pickup_area + ")"],
            ["Alamat Hub", b.pickup_address || "-"],
            ["Status Validasi KTP/SIM", b.document_status],
        ]);

        if (b.payment_status === "Lunas") window.showPickup(b);
        el.payMethod.textContent = b.payment_method;
        el.payChannel.textContent = b.payment_channel;
        el.payRef.textContent = b.payment_reference || b.booking_code;
        el.paidAt.textContent = b.paid_at || (b.payment_status === "Lunas" ? "Baru saja" : "Belum lunas");
        el.subtotal.textContent = idrFormatter.format(b.total_cost);
        el.total.textContent = idrFormatter.format(b.total_cost);
    }

    async function loadSummary() {
        try {
            const res = await fetch("/api/v1/bookings/" + encodeURIComponent(bookingCode), {
                headers: { Accept: "application/json" },
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Ringkasan pesanan tidak ditemukan.");
            }
            renderSummary(body);
            root.dataset.guide = body.status === "Dibatalkan" ? "cancelled"
                : body.status === "Selesai" ? "completed"
                : body.payment_status === "Lunas" ? "summary" : "unpaid";
        } catch (err) {
            el.error.textContent = err.message;
            el.error.classList.remove("hidden");
            el.hero.classList.add("hidden");
            el.timelinePanel.classList.add("hidden");
            el.content.classList.add("hidden");
        }
    }

    el.copyCodeBtn.addEventListener("click", async () => {
        try {
            await navigator.clipboard.writeText(bookingCode);
            el.copyCodeBtn.textContent = "Tersalin!";
            setTimeout(() => {
                el.copyCodeBtn.textContent = "Salin Kode Booking";
            }, 1500);
        } catch (_err) {
            el.copyCodeBtn.textContent = bookingCode;
        }
    });

    el.printBtn.addEventListener("click", () => window.print());

    loadSummary();
})();
