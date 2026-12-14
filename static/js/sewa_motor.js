"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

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
        goOrdersLink: document.getElementById("go-orders-link"),
        feedback: document.getElementById("booking-feedback"),
        conflictAlert: document.getElementById("date-conflict-alert"),
        previewName: document.getElementById("preview-motor-name"),
        previewSpecs: document.getElementById("preview-motor-specs"),
        previewStatus: document.getElementById("preview-motor-status"),
        previewRanges: document.getElementById("preview-booked-ranges"),
        calcRate: document.getElementById("calc-daily-rate"),
        calcDuration: document.getElementById("calc-duration"),
        calcTotal: document.getElementById("calc-total-cost"),
    };

    const motorMap = new Map();
    let activeBookedRanges = [];
    let defaultMotorId = 0;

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
        el.calcRate.textContent = idrFormatter.format(rate);
        el.calcDuration.textContent = days + " hari";
        el.calcTotal.textContent = idrFormatter.format(days * rate);
        checkScheduleConflict();
    }

    async function loadSelectedMotorDetail() {
        const motorId = Number(el.motorSelect.value);
        activeBookedRanges = [];
        el.previewRanges.replaceChildren();

        if (!motorId || !motorMap.has(motorId)) {
            el.previewName.textContent = "-";
            el.previewSpecs.textContent = "-";
            el.previewStatus.textContent = "-";
            updateCostEstimate();
            return;
        }

        const motor = motorMap.get(motorId);
        el.previewName.textContent = motor.brand + " " + motor.model + " (" + motor.plate_number + ")";
        el.previewSpecs.textContent = motor.cc + " cc • " + motor.transmission + " • " + motor.category_name;
        el.previewStatus.textContent = motor.status;

        try {
            const res = await fetch("/api/v1/motors/" + encodeURIComponent(String(motorId)), {
                headers: { Accept: "application/json" },
            });
            if (res.ok) {
                const detail = await res.json();
                activeBookedRanges = detail.booked_ranges || [];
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
                opt.textContent =
                    m.brand + " " + m.model + " — " + idrFormatter.format(m.daily_rate) +
                    "/hr (" + m.status + ")";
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
                const opt = document.createElement("option");
                opt.value = String(loc.id);
                opt.textContent = loc.name + " (" + loc.area + ")";
                el.pickupSelect.appendChild(opt);
            });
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
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal membuat pemesanan.");
            }

            setAlert(
                el.feedback,
                "success",
                body.message + " Kode Booking Anda: " + body.booking.booking_code +
                    " (Total: " + idrFormatter.format(body.booking.total_cost) + ")."
            );
            el.goOrdersLink.classList.remove("hidden");

            if (defaultMotorId) {
                el.motorSelect.value = String(defaultMotorId);
            } else if (el.motorSelect.options.length > 0) {
                el.motorSelect.selectedIndex = 0;
            }
            if (el.pickupSelect.options.length > 0) {
                el.pickupSelect.selectedIndex = 0;
            }
            el.startDate.value = "";
            el.endDate.value = "";
            el.notes.value = "";
            setAlert(el.conflictAlert, "warn", "");
            await loadSelectedMotorDetail();
            window.scrollTo({ top: 0, behavior: "smooth" });
        } catch (err) {
            setAlert(el.feedback, "error", err.message);
        } finally {
            el.submitBtn.disabled = false;
        }
    });

    el.motorSelect.addEventListener("change", loadSelectedMotorDetail);
    el.startDate.addEventListener("change", updateCostEstimate);
    el.endDate.addEventListener("change", updateCostEstimate);

    initDatesFromQuery();
    loadFormOptions();
})();
