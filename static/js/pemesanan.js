"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const el = {
        cardList: document.getElementById("orders-card-list"),
        statusTabs: document.querySelectorAll(".status-tab"),
        searchForm: document.getElementById("booking-search-form"),
        searchInput: document.getElementById("booking-search-input"),
        refreshBtn: document.getElementById("refresh-bookings-btn"),
        feedback: document.getElementById("booking-feedback"),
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

    let activeStatus = "";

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

    async function loadEditOptions() {
        const [motorsRes, pickupRes] = await Promise.all([
            fetch("/api/v1/motors", { headers: { Accept: "application/json" } }),
            fetch("/api/v1/pickup-locations", { headers: { Accept: "application/json" } }),
        ]);

        if (motorsRes.ok) {
            const mData = await motorsRes.json();
            el.editMotorSelect.replaceChildren();
            mData.items.forEach((m) => {
                const opt = document.createElement("option");
                opt.value = String(m.id);
                opt.textContent =
                    m.brand + " " + m.model + " — " + idrFormatter.format(m.daily_rate) +
                    "/hr (" + m.status + ")";
                if (m.status === "Perawatan") opt.disabled = true;
                el.editMotorSelect.appendChild(opt);
            });
        }

        if (pickupRes.ok) {
            const pData = await pickupRes.json();
            el.editPickupSelect.replaceChildren();
            pData.forEach((loc) => {
                const opt = document.createElement("option");
                opt.value = String(loc.id);
                opt.textContent = loc.name + " (" + loc.area + ")";
                el.editPickupSelect.appendChild(opt);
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
        el.cancelPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function openEditPanel(booking) {
        el.cancelPanel.classList.add("hidden");
        el.editCode.value = booking.booking_code;
        el.editTargetTitle.textContent = "Ubah Jadwal Pesanan " + booking.booking_code;
        el.editMotorSelect.value = String(booking.motor_id);
        el.editPickupSelect.value = String(booking.pickup_location_id);
        el.editStartDate.value = booking.start_date;
        el.editEndDate.value = booking.end_date;
        el.editNotes.value = booking.notes || "";
        setAlert(el.editFeedback, "info", "");
        el.editPanel.classList.remove("hidden");
        el.editPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function createOrderCard(b) {
        const card = document.createElement("article");
        card.className = "order-card";

        // Header
        const header = document.createElement("div");
        header.className = "order-card-header";

        const hubInfo = document.createElement("div");
        hubInfo.className = "order-card-hub";
        const badge = document.createElement("span");
        badge.className = "brand-mark";
        badge.setAttribute("role", "img");
        badge.setAttribute("aria-label", "BaliRide");
        const hubText = document.createElement("strong");
        hubText.textContent = b.pickup_location;
        const codeSpan = document.createElement("span");
        codeSpan.className = "order-code-text";
        codeSpan.textContent = b.booking_code;
        hubInfo.append(badge, hubText, codeSpan);

        const statusLabel = document.createElement("span");
        statusLabel.className = "order-status-text order-status-" + b.status;
        statusLabel.textContent = b.status.toUpperCase();

        header.append(hubInfo, statusLabel);

        // Body
        const body = document.createElement("div");
        body.className = "order-card-body";

        const thumb = document.createElement("div");
        thumb.className = "order-thumb";
        if (b.motor_cover_image) {
            const img = document.createElement("img");
            img.alt = b.motor_name;
            img.loading = "lazy";
            img.onerror = () => { thumb.textContent = "Belum ada foto"; };
            img.src = b.motor_cover_image;
            thumb.appendChild(img);
        } else {
            thumb.textContent = "Belum ada foto";
        }

        const details = document.createElement("div");
        details.className = "order-item-details";
        const title = document.createElement("div");
        title.className = "order-item-title";
        title.textContent = b.motor_name;
        const plate = document.createElement("span");
        plate.className = "order-item-plate";
        plate.textContent = b.plate_number;
        title.appendChild(plate);
        const meta = document.createElement("div");
        meta.className = "order-item-meta";
        meta.textContent =
            b.category_name + " • " + b.start_date + " s/d " + b.end_date +
            " (" + b.duration_days + " hari)";
        details.append(title, meta);

        const payInfo = document.createElement("div");
        payInfo.className = "order-item-notes";
        payInfo.textContent =
            "Pembayaran: " + (b.payment_channel || b.payment_method || "-") +
            " (" + (b.payment_status || "Menunggu Pembayaran") + ") • Dokumen: ";
        const accountStatus = document.createElement("span");
        accountStatus.className = "order-document";
        accountStatus.textContent = document.getElementById("ride-panel")?.dataset.document || "Memuat...";
        payInfo.appendChild(accountStatus);
        details.appendChild(payInfo);

        if (b.notes) {
            const notes = document.createElement("div");
            notes.className = "order-item-notes";
            notes.textContent = "Catatan: " + b.notes;
            details.appendChild(notes);
        }

        if (b.pending_change_request) {
            const crNote = document.createElement("div");
            crNote.className = "order-cr-note";
            crNote.textContent =
                "Menunggu persetujuan perubahan jadwal: " +
                b.pending_change_request.requested_motor_name + " (" +
                b.pending_change_request.requested_start_date + " s/d " +
                b.pending_change_request.requested_end_date + ")";
            details.appendChild(crNote);
        }

        const price = document.createElement("div");
        price.className = "order-item-price";
        price.textContent = idrFormatter.format(b.daily_rate_snapshot) + " / hari";

        body.append(thumb, details, price);

        // Footer
        const footer = document.createElement("div");
        footer.className = "order-card-footer";

        const totalRow = document.createElement("div");
        totalRow.className = "order-total-row";
        const totalLabel = document.createElement("span");
        totalLabel.textContent = "Total Pesanan: ";
        const totalValue = document.createElement("strong");
        totalValue.textContent = idrFormatter.format(b.total_cost);
        totalRow.append(totalLabel, totalValue);

        const bottomBar = document.createElement("div");
        bottomBar.className = "order-bottom-bar";

        const hint = document.createElement("div");
        hint.className = "order-hint";
        if (b.status === "Menunggu") {
            hint.textContent = "Menunggu konfirmasi pengelola rental.";
        } else if (b.status === "Dikonfirmasi") {
            hint.textContent = "Pesanan terkonfirmasi. Siap diambil sesuai jadwal.";
        } else if (b.status === "Berjalan") {
            hint.textContent = "Masa sewa sedang berlangsung.";
        } else if (b.status === "Selesai") {
            hint.textContent = "Terima kasih telah menyewa di BaliRide.";
        } else {
            hint.textContent = "Pesanan telah dibatalkan.";
        }

        const actions = document.createElement("div");
        actions.className = "order-actions";

        if (b.status !== "Dibatalkan" && b.payment_status === "Menunggu Pembayaran") {
            const payLink = document.createElement("a");
            payLink.href = "/sewa/pembayaran/" + encodeURIComponent(b.booking_code);
            payLink.className = "btn-primary";
            payLink.textContent = "Lanjutkan Bayar";
            actions.appendChild(payLink);
        } else if (b.payment_status === "Lunas") {
            const receiptLink = document.createElement("a");
            receiptLink.href = "/sewa/selesai/" + encodeURIComponent(b.booking_code);
            receiptLink.className = "btn-secondary";
            receiptLink.textContent = "Ringkasan / Struk";
            actions.appendChild(receiptLink);
        }

        if (b.status === "Menunggu" || b.status === "Dikonfirmasi") {
            const editBtn = document.createElement("button");
            editBtn.type = "button";
            editBtn.className = "btn-secondary";
            editBtn.textContent = b.status === "Dikonfirmasi" ? "Ajukan Ubah Jadwal" : "Ubah Jadwal";
            editBtn.addEventListener("click", () => openEditPanel(b));
            actions.appendChild(editBtn);
        }

        if (b.status === "Menunggu" && b.can_auto_cancel !== false) {
            const cancelBtn = document.createElement("button");
            cancelBtn.type = "button";
            cancelBtn.className = "btn-danger-outline";
            cancelBtn.textContent = "Batalkan";
            cancelBtn.addEventListener("click", () => openCancelPanel(b));
            actions.appendChild(cancelBtn);
        }

        const rebookLink = document.createElement("a");
        rebookLink.href = "/sewa?motor_id=" + encodeURIComponent(String(b.motor_id));
        rebookLink.className = "btn-primary";
        rebookLink.textContent = "Sewa Lagi";
        actions.appendChild(rebookLink);

        bottomBar.append(hint, actions);
        footer.append(totalRow, bottomBar);
        card.append(header, body, footer);
        return card;
    }

    function renderBookings(items) {
        el.cardList.replaceChildren();
        if (!items.length) {
            const empty = document.createElement("div");
            empty.className = "panel empty-state";
            empty.textContent = "Belum ada pesanan yang cocok dengan filter Anda.";
            el.cardList.appendChild(empty);
            return;
        }
        items.forEach((b) => el.cardList.appendChild(createOrderCard(b)));
    }

    async function loadBookings() {
        const params = new URLSearchParams();
        if (el.searchInput.value.trim()) params.set("search", el.searchInput.value.trim());
        if (activeStatus) params.set("status", activeStatus);

        const url = "/api/v1/bookings" + (params.toString() ? "?" + params.toString() : "");
        try {
            const res = await fetch(url, { headers: { Accept: "application/json" } });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal memuat pesanan.");
            }
            renderBookings(body.items);
            el.cardList.closest("main").dataset.guide =
                !body.items.length && !params.size ? "empty" : "orders";
        } catch (err) {
            el.cardList.replaceChildren();
            const errBox = document.createElement("div");
            errBox.className = "panel empty-state";
            errBox.textContent = err.message;
            el.cardList.appendChild(errBox);
        }
    }

    el.statusTabs.forEach((tab) => {
        tab.addEventListener("click", () => {
            el.statusTabs.forEach((t) => t.classList.remove("active"));
            tab.classList.add("active");
            activeStatus = tab.dataset.status || "";
            loadBookings();
        });
    });

    el.searchForm.addEventListener("submit", (e) => {
        e.preventDefault();
        loadBookings();
    });

    el.refreshBtn.addEventListener("click", loadBookings);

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
                "success",
                "Pembaruan jadwal untuk " + body.booking_code + " berhasil diproses."
            );
            await loadBookings();
        } catch (err) {
            setAlert(el.editFeedback, "error", err.message);
        }
    });

    el.editBoxClose.addEventListener("click", () => {
        el.editPanel.classList.add("hidden");
    });

    loadEditOptions();
    loadBookings();
})();
