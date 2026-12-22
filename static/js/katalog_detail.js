"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const root = document.getElementById("detail-root");
    const motorId = root.dataset.motorId;

    const el = {
        bcCategory: document.getElementById("bc-category"),
        bcMotorName: document.getElementById("bc-motor-name"),
        error: document.getElementById("detail-error"),
        hero: document.getElementById("product-hero"),
        galleryMain: document.getElementById("gallery-main"),
        galleryThumbs: document.getElementById("gallery-thumbs"),
        brandBadge: document.getElementById("detail-brand-badge"),
        title: document.getElementById("detail-title"),
        statusPill: document.getElementById("detail-status-pill"),
        plate: document.getElementById("detail-plate"),
        year: document.getElementById("detail-year"),
        price: document.getElementById("detail-price"),
        category: document.getElementById("detail-category"),
        transmission: document.getElementById("detail-transmission"),
        cc: document.getElementById("detail-cc"),
        rentalCount: document.getElementById("detail-rental-count"),
        bookedRanges: document.getElementById("detail-booked-ranges"),
        rentBtn: document.getElementById("rent-now-btn"),
        specGrid: document.getElementById("detail-spec-grid"),
        description: document.getElementById("detail-description"),
    };

    const viewer = document.getElementById("gallery-viewer");
    el.galleryMain.addEventListener("click", () => {
        const current = el.galleryMain.querySelector("img");
        if (!current) return;
        const full = viewer.querySelector("img");
        full.src = current.src;
        full.alt = current.alt;
        viewer.showModal();
    });
    viewer.addEventListener("click", () => viewer.close());

    function setMainImage(src, altText) {
        el.galleryMain.disabled = !src;
        el.galleryMain.replaceChildren();
        if (!src) {
            const empty = document.createElement("div");
            empty.className = "gallery-empty";
            empty.textContent = "Foto armada belum tersedia";
            el.galleryMain.appendChild(empty);
            return;
        }
        const img = document.createElement("img");
        img.src = src;
        img.alt = altText;
        el.galleryMain.appendChild(img);
    }

    function renderGallery(images, altText) {
        el.galleryThumbs.replaceChildren();
        if (!images || !images.length) {
            setMainImage(null, altText);
            return;
        }

        setMainImage(images[0], altText);

        images.forEach((src, idx) => {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "gallery-thumb-btn" + (idx === 0 ? " active" : "");
            const img = document.createElement("img");
            img.src = src;
            img.alt = altText + " (" + (idx + 1) + ")";
            btn.appendChild(img);

            btn.addEventListener("click", () => {
                document.querySelectorAll(".gallery-thumb-btn").forEach((b) => b.classList.remove("active"));
                btn.classList.add("active");
                setMainImage(src, altText);
            });

            el.galleryThumbs.appendChild(btn);
        });
    }

    function renderSpecGrid(m) {
        el.specGrid.replaceChildren();
        const rows = [
            ["Merek", m.brand && m.brand !== "-" ? m.brand : "-"],
            ["Nama Unit", m.model],
            ["Kategori", m.category_name],
            ["Plat Nomor", m.plate_number],
            ["Tahun", String(m.year)],
            ["Kapasitas Mesin", m.cc + " cc"],
            ["Transmisi", m.transmission],
            ["Kelengkapan / Spek", m.specs_summary || "-"],
        ];

        rows.forEach(([label, val]) => {
            const row = document.createElement("div");
            row.className = "detail-spec-item";
            const dt = document.createElement("dt");
            dt.textContent = label;
            const dd = document.createElement("dd");
            dd.textContent = val;
            row.append(dt, dd);
            el.specGrid.appendChild(row);
        });
    }

    async function loadDetail() {
        try {
            const res = await fetch("/api/v1/motors/" + encodeURIComponent(String(motorId)), {
                headers: { Accept: "application/json" },
            });
            const m = await res.json();
            if (!res.ok) {
                throw new Error((m.error && m.error.message) || "Unit motor tidak ditemukan.");
            }

            const fullName = (m.brand && m.brand !== "-" ? m.brand + " " : "") + m.model;
            document.title = fullName + " — Katalog BaliRide";

            // Breadcrumb
            el.bcCategory.textContent = m.category_name;
            el.bcCategory.href = "/katalog?category_id=" + encodeURIComponent(String(m.category_id));
            el.bcMotorName.textContent = fullName;

            // Hero info
            if (m.brand && m.brand !== "-" && m.brand.toLowerCase() !== "baliride") {
                el.brandBadge.className = "mall-badge";
                el.brandBadge.removeAttribute("role");
                el.brandBadge.removeAttribute("aria-label");
                el.brandBadge.textContent = m.brand;
            }
            el.title.textContent = fullName;
            el.statusPill.textContent = m.status;
            el.statusPill.className = "pill pill-" + m.status;
            el.plate.textContent = "Plat " + m.plate_number;
            el.year.textContent = "Tahun " + m.year;
            el.price.textContent = idrFormatter.format(m.daily_rate);
            el.category.textContent = m.category_name;
            el.transmission.textContent = m.transmission;
            el.cc.textContent = m.cc + " cc";
            el.rentalCount.textContent = m.rental_count + " kali";

            // Booked ranges
            el.bookedRanges.replaceChildren();
            if (!m.booked_ranges || !m.booked_ranges.length) {
                el.bookedRanges.textContent = "Belum ada jadwal terpesan (siap disewa).";
            } else {
                const list = document.createElement("div");
                list.className = "detail-schedule-chips";
                m.booked_ranges.forEach((rng) => {
                    const chip = document.createElement("span");
                    chip.className = "pill pill-" + rng.status;
                    chip.textContent = rng.start_date + " s/d " + rng.end_date + " (" + rng.status + ")";
                    list.appendChild(chip);
                });
                el.bookedRanges.appendChild(list);
            }

            // Rent button
            const qs = new URLSearchParams(window.location.search);
            const rentParams = new URLSearchParams();
            rentParams.set("motor_id", String(m.id));
            if (qs.get("start_date") && qs.get("end_date")) {
                rentParams.set("start_date", qs.get("start_date"));
                rentParams.set("end_date", qs.get("end_date"));
            }

            if (m.status === "Perawatan") {
                el.rentBtn.textContent = "Sedang Perawatan";
                el.rentBtn.className = "btn-disabled btn-cta-lg";
                el.rentBtn.removeAttribute("href");
            } else {
                el.rentBtn.href = "/sewa?" + rentParams.toString();
            }

            // Gallery, Specs, Description
            renderGallery(m.images || [], fullName);
            renderSpecGrid(m);
            const english = document.getElementById("detail-description-en");
            english.hidden = !m.description_en;
            english.textContent = m.description_en || "";
            el.description.textContent = (m.description && m.description.trim())
                ? m.description
                : document.documentElement.lang === "en" ? (m.specs_summary || fullName)
                : (m.specs_summary ? "Unit " + fullName + " (" + m.specs_summary + "). Siap disewa untuk area Bali." : "Unit " + fullName + " siap disewa untuk perjalanan Anda di Bali.");
            root.dataset.guide = m.status === "Perawatan" ? "maintenance" : "detail";
        } catch (err) {
            el.error.textContent = err.message;
            el.error.classList.remove("hidden");
            el.hero.classList.add("hidden");
        }
    }

    loadDetail();
})();
