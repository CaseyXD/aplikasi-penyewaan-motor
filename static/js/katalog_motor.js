"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const el = {
        shell: document.getElementById("catalog-shell"),
        sidebar: document.getElementById("filter-sidebar"),
        toggleSidebarBtn: document.getElementById("toggle-sidebar-btn"),
        searchForm: document.getElementById("catalog-search-form"),
        search: document.getElementById("filter-search"),
        category: document.getElementById("filter-category"),
        transmission: document.getElementById("filter-transmission"),
        minRate: document.getElementById("filter-min-rate"),
        maxRate: document.getElementById("filter-max-rate"),
        status: document.getElementById("filter-status"),
        onlyAvailable: document.getElementById("filter-only-available"),
        resetBtn: document.getElementById("reset-filters-btn"),
        alert: document.getElementById("catalog-alert"),
        heading: document.getElementById("catalog-heading"),
        bcLabel: document.getElementById("catalog-bc-label"),
        resultsCount: document.getElementById("results-count"),
        grid: document.getElementById("motor-grid"),
        sortTrigger: document.getElementById("sort-trigger-btn"),
        sortPopover: document.getElementById("sort-popover"),
        sortOptions: document.querySelectorAll(".sort-option"),
        accToggles: document.querySelectorAll(".filter-acc-toggle"),
        modal: document.getElementById("motor-detail-modal"),
        modalClose: document.getElementById("modal-close-btn"),
        modalCancel: document.getElementById("modal-cancel-btn"),
        modalCategory: document.getElementById("modal-category"),
        modalTitle: document.getElementById("modal-motor-title"),
        modalPlate: document.getElementById("modal-motor-plate"),
        modalDetailList: document.getElementById("modal-detail-list"),
        modalDescription: document.getElementById("modal-description"),
        modalSpecs: document.getElementById("modal-specs"),
        modalBookedRanges: document.getElementById("modal-booked-ranges"),
        modalBookLink: document.getElementById("modal-book-link"),
    };

    let activeSort = "popular";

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
        return "/sewa?motor_id=" + encodeURIComponent(String(motorId));
    }

    function buildDetailUrl(motorId) {
        return "/katalog/" + encodeURIComponent(String(motorId));
    }

    function createSpecChip(text) {
        const span = document.createElement("span");
        span.className = "spec-chip";
        span.textContent = text;
        return span;
    }

    function createStatusPill(motor) {
        const span = document.createElement("span");
        span.className = "pill pill-" + motor.status;
        span.textContent = motor.status;
        return span;
    }

    function renderMotors(data) {
        el.grid.replaceChildren();
        const q = el.search.value.trim();
        el.heading.textContent = q ? 'Pencarian untuk "' + q + '"' : "Katalog & Pencarian Armada Motor";
        el.bcLabel.textContent = q ? q : "Katalog Motor";
        el.resultsCount.textContent = data.total + " unit ditemukan (" + data.available_count + " tersedia)";
        el.grid.closest("main").dataset.guide = data.items.length ? "catalog" : "noResults";

        if (!data.items.length) {
            const empty = document.createElement("div");
            empty.className = "panel empty-state";
            empty.textContent = "Tidak ada motor yang sesuai dengan pencarian atau filter Anda.";
            el.grid.appendChild(empty);
            return;
        }

        data.items.forEach((motor) => {
            const card = document.createElement("article");
            card.className = "motor-card";

            const body = document.createElement("div");
            body.className = "motor-card-body";

            const top = document.createElement("div");
            top.className = "motor-card-top";

            const catTag = document.createElement("span");
            catTag.className = "category-tag";
            catTag.textContent = motor.category_name;

            const statusPill = createStatusPill(motor);
            top.append(catTag, statusPill);

            const coverLink = document.createElement("a");
            coverLink.href = buildDetailUrl(motor.id);
            coverLink.className = "motor-cover-link";
            if (motor.cover_image) {
                const img = document.createElement("img");
                img.src = motor.cover_image;
                img.alt = (motor.brand && motor.brand !== "-" ? motor.brand + " " : "") + motor.model;
                img.className = "motor-cover-img";
                coverLink.appendChild(img);
            } else {
                const emptyCover = document.createElement("div");
                emptyCover.className = "motor-cover-empty";
                emptyCover.textContent = "Belum ada foto";
                coverLink.appendChild(emptyCover);
            }

            const titleLink = document.createElement("a");
            titleLink.href = buildDetailUrl(motor.id);
            titleLink.className = "motor-title-link";
            const title = document.createElement("h3");
            title.className = "motor-title";
            title.textContent = (motor.brand && motor.brand !== "-" ? motor.brand + " " : "") + motor.model;
            titleLink.appendChild(title);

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
            specs.className = "motor-specs motor-specs-card";
            let truncated = false;
            function preview(text, language) {
                const words = text.trim().split(/\s+/);
                const line = document.createElement("span");
                line.lang = language;
                line.translate = false;
                line.className = "description-line";
                line.textContent = words.slice(0, 11).join(" ") + (words.length > 11 ? "…" : "");
                specs.appendChild(line);
                truncated ||= words.length > 11;
            }
            preview(motor.description?.trim() || motor.specs_summary || "-", "id");
            if (motor.description_en) preview(motor.description_en, "en");

            if (truncated) {
                const moreBtn = document.createElement("button");
                moreBtn.type = "button";
                moreBtn.className = "read-more-btn";
                moreBtn.textContent = "Baca selengkapnya";
                moreBtn.addEventListener("click", () => openMotorDetail(motor.id));
                specs.appendChild(moreBtn);
            }

            body.append(coverLink, top, titleLink, plate, chips, specs);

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

            const detailLink = document.createElement("a");
            detailLink.href = buildDetailUrl(motor.id);
            detailLink.className = "btn-secondary";
            detailLink.textContent = "Detail & Jadwal";

            if (motor.status === "Perawatan") {
                const disabledBtn = document.createElement("button");
                disabledBtn.type = "button";
                disabledBtn.className = "btn-primary";
                disabledBtn.disabled = true;
                disabledBtn.textContent = "Dalam Perawatan";
                actions.append(detailLink, disabledBtn);
            } else {
                const bookLink = document.createElement("a");
                bookLink.className = "btn-primary";
                bookLink.href = buildBookingUrl(motor.id);
                bookLink.textContent = "Sewa Motor Ini";
                actions.append(detailLink, bookLink);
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
            if (!res.ok) return;
            const data = await res.json();
            data.categories.forEach((cat) => {
                const opt = document.createElement("option");
                opt.value = String(cat.id);
                opt.textContent = cat.name;
                el.category.appendChild(opt);
            });
        } catch (_err) {
            // ignore
        }
    }

    async function loadMotors() {
        showError("");
        const params = new URLSearchParams();
        if (el.search.value.trim()) params.set("search", el.search.value.trim());
        if (el.category.value) params.set("category_id", el.category.value);
        if (el.transmission.value) params.set("transmission", el.transmission.value);
        if (el.minRate.value) params.set("min_rate", el.minRate.value);
        if (el.maxRate.value) params.set("max_rate", el.maxRate.value);
        if (el.status.value) params.set("status", el.status.value);
        if (el.onlyAvailable.checked) params.set("only_available", "true");
        if (activeSort) params.set("sort", activeSort);

        const url = "/api/v1/motors" + (params.toString() ? "?" + params.toString() : "");
        try {
            const res = await fetch(url, { headers: { Accept: "application/json" } });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal memuat katalog.");
            }
            renderMotors(body);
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
            el.modalTitle.textContent = (motor.brand && motor.brand !== "-" ? motor.brand + " " : "") + motor.model;
            el.modalPlate.textContent = "Plat " + motor.plate_number + " • " + motor.category_description;
            el.modalDescription.textContent = (motor.description && motor.description.trim())
                ? motor.description
                : (motor.specs_summary || "-");
            const english = document.getElementById("modal-description-en");
            english.hidden = !motor.description_en;
            english.textContent = motor.description_en || "";
            el.modalSpecs.textContent = motor.specs_summary || "-";

            el.modalDetailList.replaceChildren();
            const details = [
                ["Status Unit", motor.status],
                ["Kapasitas Mesin", motor.cc + " cc"],
                ["Transmisi", motor.transmission],
                ["Tahun Rilis", String(motor.year)],
                ["Kategori", motor.category_name],
                ["Plat Nomor", motor.plate_number],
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

    // Sidebar hide/show toggle
    el.toggleSidebarBtn.addEventListener("click", () => {
        const hidden = el.shell.classList.toggle("filters-hidden");
        el.toggleSidebarBtn.textContent = hidden ? "Tampilkan Filter" : "Sembunyikan Filter";
    });

    // Accordion filter groups
    el.accToggles.forEach((btn) => {
        btn.addEventListener("click", () => {
            const target = document.getElementById(btn.dataset.target);
            if (!target) return;
            const collapsed = target.classList.toggle("collapsed");
            btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
            const arrow = btn.querySelector(".acc-arrow");
            if (arrow) arrow.textContent = collapsed ? "\u25BE" : "\u25B4";
        });
    });

    // "Atur" sort popover
    el.sortTrigger.addEventListener("click", (e) => {
        e.stopPropagation();
        const isHidden = el.sortPopover.classList.toggle("hidden");
        el.sortTrigger.setAttribute("aria-expanded", isHidden ? "false" : "true");
    });

    el.sortOptions.forEach((opt) => {
        opt.addEventListener("click", () => {
            el.sortOptions.forEach((o) => o.classList.remove("active"));
            opt.classList.add("active");
            activeSort = opt.dataset.sort || "popular";
            el.sortPopover.classList.add("hidden");
            el.sortTrigger.setAttribute("aria-expanded", "false");
            loadMotors();
        });
    });

    document.addEventListener("click", (e) => {
        if (!el.sortPopover.classList.contains("hidden") &&
            !el.sortPopover.contains(e.target) &&
            !el.sortTrigger.contains(e.target)) {
            el.sortPopover.classList.add("hidden");
            el.sortTrigger.setAttribute("aria-expanded", "false");
        }
    });

    el.searchForm.addEventListener("submit", (e) => {
        e.preventDefault();
        loadMotors();
    });

    let searchTimer = null;
    el.search.addEventListener("input", () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(loadMotors, 250);
    });

    [el.category, el.transmission, el.minRate, el.maxRate, el.status, el.onlyAvailable].forEach((ctrl) => {
        ctrl.addEventListener("change", loadMotors);
    });

    el.resetBtn.addEventListener("click", () => {
        el.search.value = "";
        el.category.value = "";
        el.transmission.value = "";
        el.minRate.value = "";
        el.maxRate.value = "";
        el.status.value = "";
        el.onlyAvailable.checked = false;
        activeSort = "popular";
        el.sortOptions.forEach((o) => o.classList.toggle("active", o.dataset.sort === "popular"));
        loadMotors();
    });

    el.modalClose.addEventListener("click", closeModal);
    el.modalCancel.addEventListener("click", closeModal);
    el.modal.addEventListener("click", (e) => {
        if (e.target === el.modal) closeModal();
    });

    loadFilterOptions().then(() => {
        const qs = new URLSearchParams(window.location.search);
        const catQ = qs.get("category_id");
        if (catQ) {
            el.category.value = catQ;
        }
        loadMotors();
    });
})();
