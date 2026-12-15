"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const el = {
        tabs: document.querySelectorAll(".admin-tab"),
        cntAll: document.getElementById("cnt-all"),
        cntTersedia: document.getElementById("cnt-Tersedia"),
        cntDisewa: document.getElementById("cnt-Disewa"),
        cntPerawatan: document.getElementById("cnt-Perawatan"),
        filterForm: document.getElementById("armada-filter-form"),
        search: document.getElementById("armada-search"),
        category: document.getElementById("armada-category"),
        sort: document.getElementById("armada-sort"),
        resetBtn: document.getElementById("armada-reset-btn"),
        tbody: document.getElementById("armada-tbody"),
        feedback: document.getElementById("fleet-feedback"),
        feedbackText: document.getElementById("fleet-feedback-text"),
        feedbackClose: document.getElementById("fleet-feedback-close"),
    };

    let activeStatus = "";

    function showBanner(msg, isError) {
        if (!msg) {
            el.feedback.classList.add("hidden");
            el.feedbackText.textContent = "";
            return;
        }
        el.feedbackText.textContent = msg;
        el.feedback.classList.toggle("banner-error", Boolean(isError));
        el.feedback.classList.remove("hidden");
    }

    async function loadCategories() {
        try {
            const res = await fetch("/api/v1/admin/motor-categories", {
                headers: { Accept: "application/json" },
            });
            if (!res.ok) return;
            const list = await res.json();
            list.forEach((cat) => {
                const opt = document.createElement("option");
                opt.value = String(cat.id);
                opt.textContent = cat.name;
                el.category.appendChild(opt);
            });
        } catch (_err) {
            // ignore
        }
    }

    function updateCounts(counts) {
        el.cntAll.textContent = String(counts.all || 0);
        el.cntTersedia.textContent = String(counts.Tersedia || 0);
        el.cntDisewa.textContent = String(counts.Disewa || 0);
        el.cntPerawatan.textContent = String(counts.Perawatan || 0);
    }

    async function changeStatus(motorId, newStatus) {
        try {
            const res = await fetch("/api/v1/admin/motors/" + encodeURIComponent(String(motorId)) + "/status", {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify({ status: newStatus }),
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal mengubah status.");
            }
            showBanner(body.message, false);
            await loadMotors();
        } catch (err) {
            showBanner(err.message, true);
            await loadMotors();
        }
    }

    async function deleteMotor(motor) {
        const name = motor.model + " (" + motor.plate_number + ")";
        const ok = window.confirm(document.documentElement.lang === "en"
            ? "Delete " + name + " from the fleet?"
            : "Hapus armada " + name + " dari database?");
        if (!ok) return;

        try {
            const res = await fetch("/api/v1/admin/motors/" + encodeURIComponent(String(motor.id)), {
                method: "DELETE",
                headers: { Accept: "application/json" },
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal menghapus armada.");
            }
            showBanner(body.message, false);
            await loadMotors();
        } catch (err) {
            showBanner(err.message, true);
        }
    }

    function renderRows(items) {
        el.tbody.replaceChildren();
        if (!items.length) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 5;
            td.className = "empty-cell";
            td.textContent = "Tidak ada armada yang cocok dengan filter.";
            tr.appendChild(td);
            el.tbody.appendChild(tr);
            return;
        }

        items.forEach((m) => {
            const tr = document.createElement("tr");

            // Armada cell (thumbnail + name + plate + category)
            const tdMotor = document.createElement("td");
            const wrap = document.createElement("div");
            wrap.className = "armada-cell";

            if (m.cover_image) {
                const img = document.createElement("img");
                img.src = m.cover_image;
                img.alt = m.model;
                img.className = "armada-thumb";
                wrap.appendChild(img);
            } else {
                const placeholder = document.createElement("div");
                placeholder.className = "armada-thumb armada-thumb-empty";
                placeholder.textContent = "No Foto";
                wrap.appendChild(placeholder);
            }

            const info = document.createElement("div");
            const title = document.createElement("div");
            title.className = "armada-title";
            title.textContent = (m.brand && m.brand !== "-" ? m.brand + " " : "") + m.model;
            const meta = document.createElement("div");
            meta.className = "armada-meta";
            meta.textContent = "Plat: " + m.plate_number + " • " + m.category_name + " • ID: " + m.id;
            info.append(title, meta);

            if (m.description) {
                const desc = document.createElement("div");
                desc.className = "armada-desc-snip";
                desc.textContent = m.description.length > 70 ? m.description.slice(0, 70) + "..." : m.description;
                info.appendChild(desc);
            }

            wrap.appendChild(info);
            tdMotor.appendChild(wrap);

            // Price cell
            const tdPrice = document.createElement("td");
            const priceStrong = document.createElement("strong");
            priceStrong.textContent = idrFormatter.format(m.daily_rate);
            const perDay = document.createElement("div");
            perDay.className = "armada-meta";
            perDay.textContent = "per hari";
            tdPrice.append(priceStrong, perDay);

            // Status inline selector cell
            const tdStatus = document.createElement("td");
            const select = document.createElement("select");
            select.className = "status-select status-select-" + m.status;
            ["Tersedia", "Disewa", "Perawatan"].forEach((st) => {
                const opt = document.createElement("option");
                opt.value = st;
                opt.textContent = st;
                if (st === m.status) opt.selected = true;
                select.appendChild(opt);
            });
            select.addEventListener("change", () => changeStatus(m.id, select.value));
            tdStatus.appendChild(select);

            // Image count cell
            const tdImg = document.createElement("td");
            tdImg.textContent = String(m.image_count || 0) + "/9";

            // Actions cell
            const tdActions = document.createElement("td");
            const actionWrap = document.createElement("div");
            actionWrap.className = "armada-actions";

            const editLink = document.createElement("a");
            editLink.href = "/admin/armada/" + encodeURIComponent(String(m.id)) + "/edit";
            editLink.className = "btn-link-edit";
            editLink.textContent = "Ubah";

            const delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "btn-link-delete";
            delBtn.textContent = "Hapus";
            delBtn.addEventListener("click", () => deleteMotor(m));

            actionWrap.append(editLink, delBtn);
            tdActions.appendChild(actionWrap);

            tr.append(tdMotor, tdPrice, tdStatus, tdImg, tdActions);
            el.tbody.appendChild(tr);
        });
    }

    async function loadMotors() {
        const params = new URLSearchParams();
        if (activeStatus) params.set("status", activeStatus);
        if (el.search.value.trim()) params.set("search", el.search.value.trim());
        if (el.category.value) params.set("category_id", el.category.value);
        if (el.sort.value) params.set("sort", el.sort.value);

        const url = "/api/v1/admin/motors" + (params.toString() ? "?" + params.toString() : "");
        try {
            const res = await fetch(url, { headers: { Accept: "application/json" } });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal memuat armada.");
            }
            updateCounts(body.counts || {});
            renderRows(body.items || []);
        } catch (err) {
            showBanner(err.message, true);
        }
    }

    el.tabs.forEach((tab) => {
        tab.addEventListener("click", () => {
            el.tabs.forEach((t) => t.classList.remove("active"));
            tab.classList.add("active");
            activeStatus = tab.dataset.status || "";
            loadMotors();
        });
    });

    el.filterForm.addEventListener("submit", (e) => {
        e.preventDefault();
        loadMotors();
    });

    el.resetBtn.addEventListener("click", () => {
        el.search.value = "";
        el.category.value = "";
        el.sort.value = "newest";
        loadMotors();
    });

    el.feedbackClose.addEventListener("click", () => showBanner("", false));

    loadCategories();
    loadMotors();
})();
