"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const demo = document.getElementById("booking-form").dataset.demo === "1";
    const PAYMENT_METHODS = [
        {
            method: "Transfer Bank - Virtual Account",
            desc: "Verifikasi otomatis via Virtual Account bank nasional.",
            channels: ["BCA Virtual Account", "Mandiri Virtual Account", "BRI Virtual Account", "BNI Virtual Account"],
        },
        {
            method: "QRIS",
            desc: "Scan 1 kode QR untuk semua mobile banking & e-wallet Indonesia.",
            channels: ["QRIS All Payment"],
        },
        {
            method: "E-Wallet",
            desc: "Bayar instan menggunakan saldo dompet digital populer.",
            channels: ["GoPay", "OVO", "DANA", "ShopeePay"],
        },
        {
            method: "Kartu Kredit/Debit",
            desc: "Pembayaran aman dengan Visa, Mastercard, atau JCB.",
            channels: ["Visa / Mastercard / JCB"],
        },
        {
            method: "Bayar di Tempat (COD)",
            desc: "Bayar tunai atau mesin EDC saat serah terima di Hub BaliRide.",
            channels: ["Tunai / EDC Hub BaliRide"],
        },
    ].filter(group => demo || group.method === "Bayar di Tempat (COD)");

    const el = {
        form: document.getElementById("booking-form"),
        motorSelect: document.getElementById("motor-select"),
        pickupSelect: document.getElementById("pickup-select"),
        startDate: document.getElementById("start-date"),
        endDate: document.getElementById("end-date"),
        customerName: document.getElementById("customer-name"),
        customerPhone: document.getElementById("customer-phone"),
        customerEmail: document.getElementById("customer-email"),
        notes: document.getElementById("booking-notes"),
        submitBtn: document.getElementById("submit-booking-btn"),
        feedback: document.getElementById("booking-feedback"),
        conflictAlert: document.getElementById("date-conflict-alert"),
        previewThumb: document.getElementById("preview-motor-thumb"),
        previewName: document.getElementById("preview-motor-name"),
        previewSpecs: document.getElementById("preview-motor-specs"),
        previewStatus: document.getElementById("preview-motor-status"),
        previewRanges: document.getElementById("preview-booked-ranges"),
        calcSubtotal: document.getElementById("calc-subtotal-cost"),
        calcRateDuration: document.getElementById("calc-rate-duration"),
        calcTotal: document.getElementById("calc-total-cost"),
        paymentList: document.getElementById("payment-method-list"),
        summaryBuyerLine: document.getElementById("summary-buyer-line"),
        summaryPickupLine: document.getElementById("summary-pickup-line"),
    };

    const motorMap = new Map();
    const pickupMap = new Map();
    let activeBookedRanges = [];
    let defaultMotorId = 0;
    const preferred = PAYMENT_METHODS.find(group => group.method === el.form.dataset.payment) || PAYMENT_METHODS[0];
    let selectedMethod = preferred.method;
    let selectedChannel = preferred.channels[0];

    function setAlert(target, type, message) {
        target.classList.remove("hidden", "alert-error", "alert-success", "alert-info", "alert-warn");
        if (!message) {
            target.classList.add("hidden");
            target.textContent = "";
            return;
        }
        target.classList.add("alert-" + type);
        target.textContent = message;
    }

    function updateHeaderSummary() {
        const name = el.customerName.value.trim() || "-";
        const phone = el.customerPhone.value.trim() || "-";
        el.summaryBuyerLine.textContent = name + " | " + phone;
        const loc = pickupMap.get(Number(el.pickupSelect.value));
        if (loc) {
            el.summaryPickupLine.textContent = "Pengambilan: " + loc.name + " (" + loc.area + ") — " + loc.address;
        }
    }

    function renderPaymentMethods() {
        el.paymentList.replaceChildren();

        PAYMENT_METHODS.forEach((group) => {
            const isSelected = selectedMethod === group.method;
            const item = document.createElement("div");
            item.className = "payment-method-item" + (isSelected ? " selected" : "");

            const head = document.createElement("div");
            head.className = "payment-method-head";

            const radioRow = document.createElement("label");
            radioRow.className = "payment-method-radio-row";
            const radio = document.createElement("input");
            radio.type = "radio";
            radio.name = "payment_method";
            radio.value = group.method;
            radio.checked = isSelected;
            const title = document.createElement("span");
            title.textContent = group.method;
            radioRow.append(radio, title);

            head.appendChild(radioRow);

            const desc = document.createElement("div");
            desc.className = "payment-method-desc";
            desc.textContent = group.desc;

            item.append(head, desc);

            if (isSelected) {
                const pills = document.createElement("div");
                pills.className = "payment-channel-pills";
                group.channels.forEach((ch) => {
                    const btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "payment-channel-pill" + (selectedChannel === ch ? " active" : "");
                    btn.textContent = ch;
                    btn.addEventListener("click", (ev) => {
                        ev.stopPropagation();
                        selectedChannel = ch;
                        renderPaymentMethods();
                    });
                    pills.appendChild(btn);
                });
                item.appendChild(pills);
            }

            item.addEventListener("click", () => {
                if (selectedMethod !== group.method) {
                    selectedMethod = group.method;
                    selectedChannel = group.channels[0];
                    renderPaymentMethods();
                }
            });

            el.paymentList.appendChild(item);
        });
    }

    function initDatesFromQuery() {
        const qs = new URLSearchParams(window.location.search);
        const qStart = qs.get("start_date");
        const qEnd = qs.get("end_date");
        if (qStart && qEnd) {
            el.startDate.value = qStart;
            el.endDate.value = qEnd;
        }
    }

    function checkScheduleConflict() {
        const start = el.startDate.value;
        const end = el.endDate.value;
        if (start && end && end <= start) {
            setAlert(el.conflictAlert, "warn", "Mohon isi tanggal yang benar!");
            return;
        }
        if (!start || !end) {
            setAlert(el.conflictAlert, "warn", "");
            return;
        }
        const hit = activeBookedRanges.find(
            (rng) => rng.start_date <= end && rng.end_date >= start
        );
        if (hit) {
            setAlert(
                el.conflictAlert,
                "warn",
                "Perhatian: Tanggal yang dipilih bertabrakan dengan jadwal terpesan (" +
                    hit.start_date + " s/d " + hit.end_date + ", status " + hit.status + ")."
            );
        } else {
            setAlert(el.conflictAlert, "warn", "");
        }
    }

    function updateCostEstimate() {
        const motor = motorMap.get(Number(el.motorSelect.value));
        const rate = motor ? motor.daily_rate : 0;
        let days = 0;
        if (el.startDate.value && el.endDate.value) {
            const s = new Date(el.startDate.value + "T00:00:00");
            const e = new Date(el.endDate.value + "T00:00:00");
            const diff = Math.round((e - s) / 86400000);
            if (diff > 0) days = diff;
        }
        const total = days * rate;
        el.calcSubtotal.textContent = idrFormatter.format(total);
        el.calcRateDuration.textContent = idrFormatter.format(rate) + " × " + days + " hr";
        el.calcTotal.textContent = idrFormatter.format(total);
        checkScheduleConflict();
    }

    function renderThumb(coverUrl, altText) {
        el.previewThumb.replaceChildren();
        if (coverUrl) {
            const img = document.createElement("img");
            img.src = coverUrl;
            img.alt = altText;
            el.previewThumb.appendChild(img);
        } else {
            const span = document.createElement("span");
            span.textContent = "Foto Unit";
            el.previewThumb.appendChild(span);
        }
    }

    async function loadSelectedMotorDetail() {
        const motorId = Number(el.motorSelect.value);
        activeBookedRanges = [];
        el.previewRanges.replaceChildren();

        if (!motorId || !motorMap.has(motorId)) {
            renderThumb(null, "Motor");
            el.previewName.textContent = "-";
            el.previewSpecs.textContent = "-";
            el.previewStatus.textContent = "-";
            updateCostEstimate();
            return;
        }

        const motor = motorMap.get(motorId);
        const fullName = (motor.brand && motor.brand !== "-" ? motor.brand + " " : "") + motor.model;
        renderThumb(motor.cover_image, fullName);
        el.previewName.textContent = fullName + " (" + motor.plate_number + ")";
        el.previewSpecs.textContent = motor.cc + " cc • " + motor.transmission + " • " + motor.category_name;
        el.previewStatus.textContent = "Status Armada: " + motor.status;

        try {
            const res = await fetch("/api/v1/motors/" + encodeURIComponent(String(motorId)), {
                headers: { Accept: "application/json" },
            });
            if (res.ok) {
                const detail = await res.json();
                activeBookedRanges = detail.booked_ranges || [];
                if (detail.cover_image) {
                    renderThumb(detail.cover_image, fullName);
                }
            }
        } catch (_err) {
            activeBookedRanges = [];
        }

        if (!activeBookedRanges.length) {
            const item = document.createElement("div");
            item.className = "schedule-item";
            item.textContent = "Tidak ada bentrok jadwal aktif.";
            el.previewRanges.appendChild(item);
        } else {
            activeBookedRanges.forEach((rng) => {
                const item = document.createElement("div");
                item.className = "schedule-item";
                const dateText = document.createElement("span");
                dateText.textContent = rng.start_date + " s/d " + rng.end_date;
                const pill = document.createElement("span");
                pill.className = "pill pill-" + rng.status;
                pill.textContent = rng.status;
                item.append(dateText, pill);
                el.previewRanges.appendChild(item);
            });
        }

        updateCostEstimate();
    }

    async function loadFormOptions() {
        const [motorsRes, pickupRes] = await Promise.all([
            fetch("/api/v1/motors", { headers: { Accept: "application/json" } }),
            fetch("/api/v1/pickup-locations", { headers: { Accept: "application/json" } }),
        ]);

        if (motorsRes.ok) {
            const mData = await motorsRes.json();
            el.motorSelect.replaceChildren();
            const preselected = Number(el.form.dataset.preselectedMotor || 0);
            defaultMotorId = 0;

            mData.items.forEach((m) => {
                motorMap.set(m.id, m);
                const opt = document.createElement("option");
                opt.value = String(m.id);
                const mName = (m.brand && m.brand !== "-" ? m.brand + " " : "") + m.model;
                opt.textContent = mName + " — " + idrFormatter.format(m.daily_rate) + "/hr (" + m.status + ")";
                if (m.status === "Perawatan") {
                    opt.disabled = true;
                } else if (!defaultMotorId && m.status === "Tersedia") {
                    defaultMotorId = m.id;
                }
                el.motorSelect.appendChild(opt);
            });

            if (preselected && motorMap.has(preselected)) {
                el.motorSelect.value = String(preselected);
            } else if (defaultMotorId) {
                el.motorSelect.value = String(defaultMotorId);
            }
            await loadSelectedMotorDetail();
        }

        if (pickupRes.ok) {
            const pData = await pickupRes.json();
            el.pickupSelect.replaceChildren();
            pData.forEach((loc) => {
                pickupMap.set(loc.id, loc);
                const opt = document.createElement("option");
                opt.value = String(loc.id);
                opt.textContent = loc.name + " (" + loc.area + ")";
                el.pickupSelect.appendChild(opt);
            });
            if (pickupMap.has(Number(el.form.dataset.pickup))) el.pickupSelect.value = el.form.dataset.pickup;
            updateHeaderSummary();
        }
    }

    el.form.addEventListener("submit", async (e) => {
        e.preventDefault();
        setAlert(el.feedback, "info", "");

        if (!el.startDate.value || !el.endDate.value || el.endDate.value <= el.startDate.value) {
            setAlert(el.feedback, "error", "Mohon isi tanggal yang benar!");
            return;
        }

        el.submitBtn.disabled = true;

        const payload = {
            customer_name: el.customerName.value.trim(),
            customer_email: el.customerEmail.value.trim(),
            customer_phone: el.customerPhone.value.trim(),
            motor_id: Number(el.motorSelect.value),
            pickup_location_id: Number(el.pickupSelect.value),
            start_date: el.startDate.value,
            end_date: el.endDate.value,
            notes: el.notes.value.trim(),
            payment_method: selectedMethod,
            payment_channel: selectedChannel,
        };

        try {
            const res = await fetch("/api/v1/bookings", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify(payload),
            });
            const body = await res.json();
            if (res.status === 403) {
                setAlert(el.feedback, "warn", body.error.message);
                const link = document.createElement("a");
                link.href = "/dokumen";
                link.target = "_blank";
                link.rel = "noopener";
                link.textContent = "Buka dokumen";
                el.feedback.append(" ", link);
                el.feedback.scrollIntoView({block: "center"});
                el.submitBtn.disabled = false;
                return;
            }
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal membuat pemesanan.");
            }

            window.location.href = "/sewa/pembayaran/" + encodeURIComponent(body.booking.booking_code);
        } catch (err) {
            setAlert(el.feedback, "error", err.message);
            el.submitBtn.disabled = false;
        }
    });

    el.motorSelect.addEventListener("change", loadSelectedMotorDetail);
    el.startDate.addEventListener("change", updateCostEstimate);
    el.endDate.addEventListener("change", updateCostEstimate);
    el.pickupSelect.addEventListener("change", updateHeaderSummary);
    el.customerName.addEventListener("input", updateHeaderSummary);
    el.customerPhone.addEventListener("input", updateHeaderSummary);

    renderPaymentMethods();
    initDatesFromQuery();
    loadFormOptions();
})();
