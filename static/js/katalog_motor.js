"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const el = {
        form: document.getElementById("catalog-filter-form"),
        search: document.getElementById("filter-search"),
        category: document.getElementById("filter-category"),
        transmission: document.getElementById("filter-transmission"),
        maxRate: document.getElementById("filter-max-rate"),
        startDate: document.getElementById("filter-start-date"),
        endDate: document.getElementById("filter-end-date"),
        status: document.getElementById("filter-status"),
        sort: document.getElementById("filter-sort"),
        onlyAvailable: document.getElementById("filter-only-available"),
        resetBtn: document.getElementById("reset-filters-btn"),
        alert: document.getElementById("catalog-alert"),
        badge: document.getElementById("catalog-availability-badge"),
        resultsCount: document.getElementById("results-count"),
        grid: document.getElementById("motor-grid"),
        modal: document.getElementById("motor-detail-modal"),
        modalClose: document.getElementById("modal-close-btn"),
        modalCancel: document.getElementById("modal-cancel-btn"),
        modalCategory: document.getElementById("modal-category"),
        modalTitle: document.getElementById("modal-motor-title"),
        modalPlate: document.getElementById("modal-motor-plate"),
        modalDetailList: document.getElementById("modal-detail-list"),
        modalSpecs: document.getElementById("modal-specs"),
        modalBookedRanges: document.getElementById("modal-booked-ranges"),
        modalBookLink: document.getElementById("modal-book-link"),
    };

    function showError(message) {
        if (!message) {
            el.alert.classList.add("hidden");
            el.alert.textContent = "";
            return;
        }
        el.alert.textContent = message;
        el.alert.classList.remove("hidden");
    }

    function buildBookingUrl(motorId) {
        const params = new URLSearchParams();
        params.set("motor_id", String(motorId));
        if (el.startDate.value && el.endDate.value) {
            params.set("start_date", el.startDate.value);
            params.set("end_date", el.endDate.value);
        }
        return "/pemesanan?" + params.toString();
    }

    function createSpecChip(text) {
        const span = document.createElement("span");
        span.className = "spec-chip";
        span.textContent = text;
        return span;
    }

    function createStatusPill(motor, hasDateFilter) {
        const span = document.createElement("span");
        if (hasDateFilter) {
            if (motor.status === "Perawatan") {
                span.className = "pill pill-Perawatan";
                span.textContent = "Perawatan";
            } else if (motor.available_for_dates) {
                span.className = "pill pill-Tersedia";
                span.textContent = "Tersedia di Tanggal Ini";
            } else {
                span.className = "pill pill-Disewa";
                span.textContent = "Terpesan di Tanggal Ini";
            }
            return span;
        }
        span.className = "pill pill-" + motor.status;
        span.textContent = motor.status;
        return span;
    }

    function renderMotors(data, hasDateFilter) {
        el.grid.replaceChildren();
        el.badge.textContent = data.available_count + " Unit Siap Disewa";
        el.resultsCount.textContent =
            "Menampilkan " + data.total + " unit motor (" + data.available_count + " tersedia)";

        if (!data.items.length) {
            const emptyBox = document.createElement("div");
            emptyBox.className = "panel empty-state";
            emptyBox.textContent = "Tidak ada motor yang cocok dengan kriteria pencarian Anda.";
            el.grid.appendChild(emptyBox);
            return;
        }

        data.items.forEach((motor) => {
            const card = document.createElement("article");
            card.className = "motor-card";

            const body = document.createElement("div");
            const top = document.createElement("div");
            top.className = "motor-card-top";

            const catTag = document.createElement("span");
            catTag.className = "category-tag";
            catTag.textContent = motor.category_name;

            const statusPill = createStatusPill(motor, hasDateFilter);
            top.append(catTag, statusPill);

            const title = document.createElement("h3");
            title.className = "motor-title";
            title.textContent = motor.brand + " " + motor.model;

            const plate = document.createElement("div");
            plate.className = "motor-plate";
            plate.textContent = "Plat " + motor.plate_number + " • Tahun " + motor.year;

            const chips = document.createElement("div");
            chips.className = "spec-chips";
            chips.append(
                createSpecChip(motor.cc + " cc"),
                createSpecChip(motor.transmission)
            );

            const specs = document.createElement("p");
            specs.className = "motor-specs";
            specs.textContent = motor.specs_summary;

            body.append(top, title, plate, chips, specs);

            const bottom = document.createElement("div");
            bottom.className = "motor-card-bottom";

            const priceRow = document.createElement("div");
            priceRow.className = "price-row";
            const priceVal = document.createElement("span");
            priceVal.className = "price-value";
            priceVal.textContent = idrFormatter.format(motor.daily_rate);
            const priceUnit = document.createElement("span");
            priceUnit.className = "price-unit";
            priceUnit.textContent = "per hari";
            priceRow.append(priceVal, priceUnit);

            const actions = document.createElement("div");
            actions.className = "card-actions";

            const detailBtn = document.createElement("button");
            detailBtn.type = "button";
            detailBtn.className = "btn-secondary";
            detailBtn.textContent = "Detail & Jadwal";
            detailBtn.addEventListener("click", () => openMotorDetail(motor.id));

            if (motor.status === "Perawatan") {
                const disabledBtn = document.createElement("button");
                disabledBtn.type = "button";
                disabledBtn.className = "btn-primary";
                disabledBtn.disabled = true;
                disabledBtn.textContent = "Dalam Perawatan";
                actions.append(detailBtn, disabledBtn);
            } else {
                const bookLink = document.createElement("a");
                bookLink.className = "btn-primary";
                bookLink.href = buildBookingUrl(motor.id);
                bookLink.textContent = "Sewa Motor Ini";
                actions.append(detailBtn, bookLink);
            }

            bottom.append(priceRow, actions);
            card.append(body, bottom);
            el.grid.appendChild(card);
        });
    }

    async function loadFilterOptions() {
        try {
            const res = await fetch("/api/v1/motors/filters", {
                headers: { Accept: "application/json" },
            });
            if (!res.ok) {
                return;
            }
            const data = await res.json();
            data.categories.forEach((cat) => {
                const opt = document.createElement("option");
                opt.value = String(cat.id);
                opt.textContent = cat.name;
                el.category.appendChild(opt);
            });
        } catch (_err) {
            // Keep default option if filter metadata fails
        }
    }

    async function loadMotors() {
        showError("");
        const startVal = el.startDate.value;
        const endVal = el.endDate.value;

        if ((startVal && !endVal) || (!startVal && endVal)) {
            showError("Lengkapi tanggal mulai dan tanggal selesai untuk mengecek ketersediaan jadwal.");
            return;
        }
        if (startVal && endVal && endVal <= startVal) {
            showError("Tanggal selesai harus setelah tanggal mulai.");
            return;
        }

        const params = new URLSearchParams();
        if (el.search.value.trim()) params.set("search", el.search.value.trim());
        if (el.category.value) params.set("category_id", el.category.value);
        if (el.transmission.value) params.set("transmission", el.transmission.value);
        if (el.maxRate.value) params.set("max_rate", el.maxRate.value);
        if (el.status.value) params.set("status", el.status.value);
        if (startVal && endVal) {
            params.set("start_date", startVal);
            params.set("end_date", endVal);
        }
        if (el.onlyAvailable.checked) params.set("only_available", "true");
        if (el.sort.value) params.set("sort", el.sort.value);

        const url = "/api/v1/motors" + (params.toString() ? "?" + params.toString() : "");
        try {
            const res = await fetch(url, { headers: { Accept: "application/json" } });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal memuat katalog.");
            }
            renderMotors(body, Boolean(startVal && endVal));
        } catch (err) {
            showError(err.message);
        }
    }

    async function openMotorDetail(motorId) {
        try {
            const res = await fetch("/api/v1/motors/" + encodeURIComponent(String(motorId)), {
                headers: { Accept: "application/json" },
            });
            const motor = await res.json();
            if (!res.ok) {
                throw new Error((motor.error && motor.error.message) || "Gagal memuat detail motor.");
            }

            el.modalCategory.textContent = motor.category_name;
            el.modalTitle.textContent = motor.brand + " " + motor.model;
            el.modalPlate.textContent = "Plat " + motor.plate_number + " • " + motor.category_description;
            el.modalSpecs.textContent = motor.specs_summary;

            el.modalDetailList.replaceChildren();
            const details = [
                ["Tarif Sewa", idrFormatter.format(motor.daily_rate) + " / hari"],
                ["Status Unit", motor.status],
                ["Kapasitas Mesin", motor.cc + " cc"],
                ["Transmisi", motor.transmission],
                ["Tahun Rilis", String(motor.year)],
                ["Kategori", motor.category_name],
            ];
            details.forEach(([label, val]) => {
                const wrapper = document.createElement("div");
                const dt = document.createElement("dt");
                dt.textContent = label;
                const dd = document.createElement("dd");
                dd.textContent = val;
                wrapper.append(dt, dd);
                el.modalDetailList.appendChild(wrapper);
            });

            el.modalBookedRanges.replaceChildren();
            if (!motor.booked_ranges.length) {
                const freeDiv = document.createElement("div");
                freeDiv.className = "schedule-item";
                freeDiv.textContent = "Belum ada jadwal terpesan aktif — bebas dipesan.";
                el.modalBookedRanges.appendChild(freeDiv);
            } else {
                motor.booked_ranges.forEach((rng) => {
                    const row = document.createElement("div");
                    row.className = "schedule-item";
                    const datesSpan = document.createElement("span");
                    datesSpan.textContent = rng.start_date + " s/d " + rng.end_date;
                    const pill = document.createElement("span");
                    pill.className = "pill pill-" + rng.status;
                    pill.textContent = rng.status;
                    row.append(datesSpan, pill);
                    el.modalBookedRanges.appendChild(row);
                });
            }

            if (motor.status === "Perawatan") {
                el.modalBookLink.classList.add("hidden");
            } else {
                el.modalBookLink.classList.remove("hidden");
                el.modalBookLink.href = buildBookingUrl(motor.id);
            }

            el.modal.classList.remove("hidden");
        } catch (err) {
            showError(err.message);
        }
    }

    function closeModal() {
        el.modal.classList.add("hidden");
    }

    el.form.addEventListener("submit", (e) => {
        e.preventDefault();
        loadMotors();
    });

    let searchTimer = null;
    el.search.addEventListener("input", () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(loadMotors, 250);
    });

    [el.category, el.transmission, el.maxRate, el.status, el.sort, el.onlyAvailable].forEach((ctrl) => {
        ctrl.addEventListener("change", loadMotors);
    });

    [el.startDate, el.endDate].forEach((ctrl) => {
        ctrl.addEventListener("change", () => {
            if ((el.startDate.value && el.endDate.value) || (!el.startDate.value && !el.endDate.value)) {
                loadMotors();
            }
        });
    });

    el.resetBtn.addEventListener("click", () => {
        el.form.reset();
        loadMotors();
    });

    el.modalClose.addEventListener("click", closeModal);
    el.modalCancel.addEventListener("click", closeModal);
    el.modal.addEventListener("click", (e) => {
        if (e.target === el.modal) closeModal();
    });

    loadFilterOptions().then(loadMotors);
})();
