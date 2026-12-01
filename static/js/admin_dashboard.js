"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const elements = {
        totalOrders: document.getElementById("kpi-total-orders"),
        pendingOrders: document.getElementById("kpi-pending-orders"),
        activeOrders: document.getElementById("kpi-active-orders"),
        fleetAvailable: document.getElementById("kpi-fleet-available"),
        fleetTotal: document.getElementById("kpi-fleet-total"),
        revenue: document.getElementById("kpi-revenue"),
        customers: document.getElementById("kpi-customers"),
        statusBars: document.getElementById("order-status-bars"),
        securityList: document.getElementById("security-posture-list"),
        bookingsTbody: document.getElementById("bookings-tbody"),
        fleetTbody: document.getElementById("fleet-tbody"),
        fleetSummaryTag: document.getElementById("fleet-summary-tag"),
        statusFilter: document.getElementById("status-filter"),
        searchInput: document.getElementById("search-input"),
        refreshBtn: document.getElementById("refresh-btn"),
        banner: document.getElementById("planned-banner"),
        bannerTitle: document.getElementById("banner-title"),
        bannerDesc: document.getElementById("banner-desc"),
        bannerClose: document.getElementById("banner-close"),
    };

    function createCell(text) {
        const td = document.createElement("td");
        td.textContent = text;
        return td;
    }

    function createPillCell(statusText) {
        const td = document.createElement("td");
        const span = document.createElement("span");
        span.className = "pill pill-" + statusText;
        span.textContent = statusText;
        td.appendChild(span);
        return td;
    }

    function renderKPIs(kpi) {
        elements.totalOrders.textContent = String(kpi.total_orders);
        elements.pendingOrders.textContent = "Menunggu konfirmasi: " + kpi.pending_orders;
        elements.activeOrders.textContent = String(kpi.active_orders);
        elements.fleetAvailable.textContent = String(kpi.fleet_by_status.Tersedia);
        elements.fleetTotal.textContent = "Dari total " + kpi.fleet_by_status.total_units + " unit motor";
        elements.revenue.textContent = idrFormatter.format(kpi.total_revenue_idr);
        elements.customers.textContent = "Pelanggan terdaftar: " + kpi.total_customers;
        elements.fleetSummaryTag.textContent =
            kpi.fleet_by_status.Tersedia + " Tersedia / " +
            kpi.fleet_by_status.Disewa + " Disewa / " +
            kpi.fleet_by_status.Perawatan + " Perawatan";
    }

    function renderOrderStatusBars(ordersByStatus, totalOrders) {
        elements.statusBars.replaceChildren();
        const statuses = ["Menunggu", "Dikonfirmasi", "Berjalan", "Selesai", "Dibatalkan"];
        const denom = totalOrders > 0 ? totalOrders : 1;

        statuses.forEach((label) => {
            const count = ordersByStatus[label] || 0;
            const pct = Math.round((count / denom) * 100);

            const row = document.createElement("div");
            row.className = "status-bar-row";

            const nameSpan = document.createElement("span");
            nameSpan.textContent = label;

            const track = document.createElement("div");
            track.className = "bar-track";
            const fill = document.createElement("div");
            fill.className = "bar-fill";
            fill.style.width = pct + "%";
            track.appendChild(fill);

            const countSpan = document.createElement("strong");
            countSpan.textContent = String(count);

            row.append(nameSpan, track, countSpan);
            elements.statusBars.appendChild(row);
        });
    }

    function renderSecurityPosture(posture) {
        elements.securityList.replaceChildren();
        const entries = [
            ["Mesin Basis Data", posture.db_engine],
            ["Lokasi DB Lokal", posture.db_location],
            ["Journal & Integritas", posture.journal_mode + " / FK " + (posture.foreign_keys_enabled ? "ON" : "OFF")],
            ["Koneksi Dashboard", posture.read_only_dashboard_queries ? "Read-Only (PRAGMA query_only)" : "Standard"],
            ["Hashing Kata Sandi", posture.password_hashing],
            ["Rate Limit API", posture.rate_limit_rule],
        ];

        entries.forEach(([label, val]) => {
            const box = document.createElement("div");
            box.className = "security-item";
            const dt = document.createElement("dt");
            dt.textContent = label;
            const dd = document.createElement("dd");
            dd.textContent = val;
            box.append(dt, dd);
            elements.securityList.appendChild(box);
        });
    }

    function renderBookings(bookings) {
        elements.bookingsTbody.replaceChildren();
        if (!bookings.length) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 7;
            td.className = "empty-cell";
            td.textContent = "Tidak ada pesanan yang sesuai filter.";
            tr.appendChild(td);
            elements.bookingsTbody.appendChild(tr);
            return;
        }

        bookings.forEach((b) => {
            const tr = document.createElement("tr");
            tr.append(
                createCell(b.booking_code),
                createCell(b.customer_name + " (" + b.customer_phone + ")"),
                createCell(b.motor_name + " • " + b.plate_number),
                createCell(b.pickup_location),
                createCell(b.start_date + " s/d " + b.end_date + " (" + b.duration_days + " hr)"),
                createCell(idrFormatter.format(b.total_cost)),
                createPillCell(b.status)
            );
            elements.bookingsTbody.appendChild(tr);
        });
    }

    function renderFleet(motors) {
        elements.fleetTbody.replaceChildren();
        motors.forEach((m) => {
            const tr = document.createElement("tr");
            tr.append(
                createCell(m.plate_number),
                createCell(m.brand + " " + m.model),
                createCell(m.category_name),
                createCell(idrFormatter.format(m.daily_rate)),
                createPillCell(m.status)
            );
            elements.fleetTbody.appendChild(tr);
        });
    }

    async function loadDashboard() {
        const params = new URLSearchParams();
        if (elements.statusFilter.value) {
            params.set("status", elements.statusFilter.value);
        }
        if (elements.searchInput.value.trim()) {
            params.set("search", elements.searchInput.value.trim());
        }

        const url = "/api/v1/admin/dashboard" + (params.toString() ? "?" + params.toString() : "");
        try {
            const res = await fetch(url, { headers: { Accept: "application/json" } });
            if (!res.ok) {
                throw new Error("HTTP " + res.status);
            }
            const data = await res.json();
            renderKPIs(data.kpi);
            renderOrderStatusBars(data.kpi.orders_by_status, data.kpi.total_orders);
            renderSecurityPosture(data.security_posture);
            renderBookings(data.recent_bookings);
            renderFleet(data.fleet_overview);
        } catch (err) {
            elements.bookingsTbody.replaceChildren();
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 7;
            td.className = "empty-cell";
            td.textContent = "Gagal memuat data dashboard (" + err.message + ").";
            tr.appendChild(td);
            elements.bookingsTbody.appendChild(tr);
        }
    }

    document.querySelectorAll(".nav-planned").forEach((btn) => {
        btn.addEventListener("click", () => {
            elements.bannerTitle.textContent = btn.dataset.title + " — ";
            elements.bannerDesc.textContent = btn.dataset.desc;
            elements.banner.classList.remove("hidden");
        });
    });

    elements.bannerClose.addEventListener("click", () => {
        elements.banner.classList.add("hidden");
    });

    elements.statusFilter.addEventListener("change", loadDashboard);
    elements.refreshBtn.addEventListener("click", loadDashboard);

    let searchTimer = null;
    elements.searchInput.addEventListener("input", () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(loadDashboard, 250);
    });

    loadDashboard();
})();
