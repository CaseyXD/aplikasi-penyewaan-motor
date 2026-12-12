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
        feedback: document.getElementById("booking-feedback"),
        conflictAlert: document.getElementById("date-conflict-alert"),
        previewName: document.getElementById("preview-motor-name"),
        previewSpecs: document.getElementById("preview-motor-specs"),
        previewStatus: document.getElementById("preview-motor-status"),
        previewRanges: document.getElementById("preview-booked-ranges"),
        calcRate: document.getElementById("calc-daily-rate"),
        calcDuration: document.getElementById("calc-duration"),
        calcTotal: document.getElementById("calc-total-cost"),
        bookingsTbody: document.getElementById("customer-bookings-tbody"),
        searchForm: document.getElementById("booking-search-form"),
        searchInput: document.getElementById("booking-search-input"),
        statusFilter: document.getElementById("booking-status-filter"),
        refreshBtn: document.getElementById("refresh-bookings-btn"),
        cancelPanel: document.getElementById("cancel-panel"),
        cancelTargetTitle: document.getElementById("cancel-target-title"),
        cancelBoxClose: document.getElementById("cancel-box-close"),
        cancelForm: document.getElementById("cancel-booking-form"),
        cancelCode: document.getElementById("cancel-booking-code"),
        cancelEmail: document.getElementById("cancel-email-input"),
        cancelReason: document.getElementById("cancel-reason-input"),
        cancelFeedback: document.getElementById("cancel-feedback"),
        editPanel: document.getElementById("edit-panel"),
        editTargetTitle: document.getElementById("edit-target-title"),
        editBoxClose: document.getElementById("edit-box-close"),
        editForm: document.getElementById("edit-booking-form"),
        editCode: document.getElementById("edit-booking-code"),
        editMotorSelect: document.getElementById("edit-motor-select"),
        editPickupSelect: document.getElementById("edit-pickup-select"),
        editStartDate: document.getElementById("edit-start-date"),
        editEndDate: document.getElementById("edit-end-date"),
        editNotes: document.getElementById("edit-notes-input"),
        editFeedback: document.getElementById("edit-feedback"),
    };

    const motorMap = new Map();
    let activeBookedRanges = [];
    let defaultMotorId = 0;

    function toIsoDate(d) {
        const y = d.getFullYear();
        const m = String(d.getMonth() + 1).padStart(2, "0");
        const day = String(d.getDate()).padStart(2, "0");
        return y + "-" + m + "-" + day;
    }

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

    function initDefaultDates() {
        const qs = new URLSearchParams(window.location.search);
        const qStart = qs.get("start_date");
        const qEnd = qs.get("end_date");
        if (qStart && qEnd) {
            el.startDate.value = qStart;
            el.endDate.value = qEnd;
            return;
        }
        const today = new Date();
        const twoDays = new Date(today);
        twoDays.setDate(today.getDate() + 2);
        el.startDate.value = toIsoDate(today);
        el.endDate.value = toIsoDate(twoDays);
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
            el.editMotorSelect.replaceChildren();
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
                el.editMotorSelect.appendChild(opt.cloneNode(true));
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
            el.editPickupSelect.replaceChildren();
            pData.forEach((loc) => {
                const opt = document.createElement("option");
                opt.value = String(loc.id);
                opt.textContent = loc.name + " (" + loc.area + ")";
                el.pickupSelect.appendChild(opt);
                el.editPickupSelect.appendChild(opt.cloneNode(true));
            });
        }
    }

    function openCancelPanel(booking) {
        el.editPanel.classList.add("hidden");
        el.cancelCode.value = booking.booking_code;
        el.cancelTargetTitle.textContent = "Batalkan Pesanan " + booking.booking_code;
        el.cancelEmail.value = booking.customer_email || "";
        el.cancelReason.value = "";
        setAlert(el.cancelFeedback, "info", "");
        el.cancelPanel.classList.remove("hidden");
        el.cancelEmail.focus();
    }

    function openEditPanel(booking) {
        el.cancelPanel.classList.add("hidden");
        el.editCode.value = booking.booking_code;
        el.editTargetTitle.textContent = "Ubah Pesanan " + booking.booking_code;
        el.editMotorSelect.value = String(booking.motor_id);
        el.editPickupSelect.value = String(booking.pickup_location_id);
        el.editStartDate.value = booking.start_date;
        el.editEndDate.value = booking.end_date;
        el.editNotes.value = booking.notes || "";
        setAlert(el.editFeedback, "info", "");
        el.editPanel.classList.remove("hidden");
        el.editMotorSelect.focus();
    }

    function renderBookings(items) {
        el.bookingsTbody.replaceChildren();
        if (!items.length) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 4;
            td.className = "empty-state";
            td.textContent = "Belum ada riwayat pemesanan yang cocok.";
            tr.appendChild(td);
            el.bookingsTbody.appendChild(tr);
            return;
        }

        items.forEach((b) => {
            const tr = document.createElement("tr");

            const colCode = document.createElement("td");
            const codeStrong = document.createElement("strong");
            codeStrong.textContent = b.booking_code;
            const custDiv = document.createElement("div");
            custDiv.style.fontSize = "0.78rem";
            custDiv.style.color = "var(--muted)";
            custDiv.textContent = b.customer_name + " • " + b.start_date + " s/d " + b.end_date;
            colCode.append(codeStrong, custDiv);

            const colUnit = document.createElement("td");
            const unitDiv = document.createElement("div");
            unitDiv.textContent = b.motor_name + " (" + b.plate_number + ")";
            const locDiv = document.createElement("div");
            locDiv.style.fontSize = "0.78rem";
            locDiv.style.color = "var(--muted)";
            locDiv.textContent = b.pickup_location + " • " + b.duration_days + " hari";
            colUnit.append(unitDiv, locDiv);

            const colTotal = document.createElement("td");
            colTotal.textContent = idrFormatter.format(b.total_cost);

            const colStatus = document.createElement("td");
            const pill = document.createElement("span");
            pill.className = "pill pill-" + b.status;
            if (b.pending_change_request) {
                pill.textContent = "Menunggu Konfirmasi";
            } else if (b.status === "Dikonfirmasi") {
                pill.textContent = "Dikonfirmasi (Disewa)";
            } else {
                pill.textContent = b.status;
            }
            colStatus.appendChild(pill);

            if (b.pending_change_request) {
                const cr = b.pending_change_request;
                const crNote = document.createElement("div");
                crNote.style.fontSize = "0.75rem";
                crNote.style.color = "var(--info-text)";
                crNote.style.marginTop = "0.35rem";
                crNote.textContent =
                    "Ajuan ubah menunggu admin: " + cr.requested_motor_name +
                    " (" + cr.requested_start_date + " s/d " + cr.requested_end_date + ")";
                colStatus.appendChild(crNote);
            } else if (b.status === "Menunggu" || b.status === "Dikonfirmasi") {
                const actionWrap = document.createElement("div");
                actionWrap.className = "action-row";

                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "btn-edit-outline";
                editBtn.textContent = "Ubah Jadwal";
                editBtn.addEventListener("click", () => openEditPanel(b));
                actionWrap.appendChild(editBtn);

                if (b.can_auto_cancel) {
                    const cancelBtn = document.createElement("button");
                    cancelBtn.type = "button";
                    cancelBtn.className = "btn-danger-outline";
                    cancelBtn.textContent = "Batalkan";
                    cancelBtn.addEventListener("click", () => openCancelPanel(b));
                    actionWrap.appendChild(cancelBtn);
                } else if (b.status === "Dikonfirmasi") {
                    const lockedNote = document.createElement("span");
                    lockedNote.style.fontSize = "0.73rem";
                    lockedNote.style.color = "var(--muted)";
                    lockedNote.textContent = "Unit Disewa • Tidak dapat dibatalkan otomatis";
                    actionWrap.appendChild(lockedNote);
                }

                colStatus.appendChild(actionWrap);
            }

            tr.append(colCode, colUnit, colTotal, colStatus);
            el.bookingsTbody.appendChild(tr);
        });
    }

    async function loadBookings() {
        const params = new URLSearchParams();
        if (el.searchInput.value.trim()) params.set("search", el.searchInput.value.trim());
        if (el.statusFilter.value) params.set("status", el.statusFilter.value);

        const url = "/api/v1/bookings" + (params.toString() ? "?" + params.toString() : "");
        try {
            const res = await fetch(url, { headers: { Accept: "application/json" } });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal memuat riwayat.");
            }
            renderBookings(body.items);
        } catch (err) {
            el.bookingsTbody.replaceChildren();
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 4;
            td.className = "empty-state";
            td.textContent = err.message;
            tr.appendChild(td);
            el.bookingsTbody.appendChild(tr);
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
            el.customerName.value = el.customerName.defaultValue;
            el.customerPhone.value = el.customerPhone.defaultValue;
            el.customerEmail.value = el.customerEmail.defaultValue;
            el.notes.value = "";
            el.searchInput.value = "";
            el.statusFilter.value = "";
            setAlert(el.conflictAlert, "warn", "");
            await loadSelectedMotorDetail();
            await loadBookings();
        } catch (err) {
            setAlert(el.feedback, "error", err.message);
        } finally {
            el.submitBtn.disabled = false;
        }
    });

    el.cancelForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const code = el.cancelCode.value;
        setAlert(el.cancelFeedback, "info", "");

        try {
            const res = await fetch("/api/v1/bookings/" + encodeURIComponent(code) + "/cancel", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify({
                    customer_email: el.cancelEmail.value.trim(),
                    reason: el.cancelReason.value.trim(),
                }),
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal membatalkan pesanan.");
            }
            el.cancelPanel.classList.add("hidden");
            setAlert(el.feedback, "info", "Pesanan " + body.booking_code + " berhasil dibatalkan.");
            await loadSelectedMotorDetail();
            await loadBookings();
        } catch (err) {
            setAlert(el.cancelFeedback, "error", err.message);
        }
    });

    el.cancelBoxClose.addEventListener("click", () => {
        el.cancelPanel.classList.add("hidden");
    });

    el.editForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const code = el.editCode.value;
        setAlert(el.editFeedback, "info", "");

        if (!el.editStartDate.value || !el.editEndDate.value || el.editEndDate.value <= el.editStartDate.value) {
            setAlert(el.editFeedback, "error", "Mohon isi tanggal yang benar!");
            return;
        }

        try {
            const res = await fetch("/api/v1/bookings/" + encodeURIComponent(code), {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify({
                    motor_id: Number(el.editMotorSelect.value),
                    pickup_location_id: Number(el.editPickupSelect.value),
                    start_date: el.editStartDate.value,
                    end_date: el.editEndDate.value,
                    notes: el.editNotes.value.trim(),
                }),
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal memperbarui pesanan.");
            }
            el.editPanel.classList.add("hidden");
            setAlert(
                el.feedback,
                "info",
                body.message ||
                    ("Permintaan perubahan " + body.booking.booking_code +
                        " menunggu konfirmasi admin.")
            );
            await loadSelectedMotorDetail();
            await loadBookings();
        } catch (err) {
            setAlert(el.editFeedback, "error", err.message);
        }
    });

    el.editBoxClose.addEventListener("click", () => {
        el.editPanel.classList.add("hidden");
    });

    el.motorSelect.addEventListener("change", loadSelectedMotorDetail);
    el.startDate.addEventListener("change", updateCostEstimate);
    el.endDate.addEventListener("change", updateCostEstimate);
    el.searchForm.addEventListener("submit", (e) => {
        e.preventDefault();
        loadBookings();
    });
    el.refreshBtn.addEventListener("click", loadBookings);

    initDefaultDates();
    loadFormOptions();
    loadBookings();
})();
