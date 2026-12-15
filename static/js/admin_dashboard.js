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
        notifList: document.getElementById("admin-notifications-list"),
        notifBadge: document.getElementById("notif-unread-badge"),
        markAllReadBtn: document.getElementById("mark-all-read-btn"),
        actionFeedback: document.getElementById("admin-action-feedback"),
        actionText: document.getElementById("admin-action-text"),
        actionClose: document.getElementById("admin-action-close"),
        confirmModal: document.getElementById("admin-confirm-modal"),
        confirmModalTitle: document.getElementById("confirm-modal-title"),
        confirmModalSubtitle: document.getElementById("confirm-modal-subtitle"),
        confirmModalDetails: document.getElementById("confirm-modal-details"),
        confirmModalWarning: document.getElementById("confirm-modal-warning"),
        confirmModalClose: document.getElementById("confirm-modal-close"),
        confirmModalCancel: document.getElementById("confirm-modal-cancel"),
        confirmModalSubmit: document.getElementById("confirm-modal-submit"),
    };

    let pendingActionUrl = "";

    function showActionFeedback(type, message) {
        elements.actionFeedback.classList.remove("hidden", "banner-success", "banner-error");
        if (!message) {
            elements.actionFeedback.classList.add("hidden");
            elements.actionText.textContent = "";
            return;
        }
        elements.actionFeedback.classList.add(type === "error" ? "banner-error" : "banner-success");
        elements.actionText.textContent = message;
    }

    function closeConfirmModal() {
        pendingActionUrl = "";
        elements.confirmModal.classList.add("hidden");
        elements.confirmModalSubmit.disabled = false;
    }

    function openConfirmModal(options) {
        pendingActionUrl = options.url;
        elements.confirmModalTitle.textContent = options.title;
        elements.confirmModalSubtitle.textContent = options.subtitle;
        elements.confirmModalWarning.textContent = options.warning;
        elements.confirmModalSubmit.textContent = options.submitLabel;

        elements.confirmModalDetails.replaceChildren();
        options.details.forEach(([label, val]) => {
            const line = document.createElement("div");
            const strong = document.createElement("strong");
            strong.textContent = label + ": ";
            const span = document.createElement("span");
            span.textContent = val;
            line.append(strong, span);
            elements.confirmModalDetails.appendChild(line);
        });

        elements.confirmModal.classList.remove("hidden");
    }

    function promptConfirmBooking(b) {
        openConfirmModal({
            url: "/api/v1/admin/bookings/" + encodeURIComponent(b.booking_code) + "/confirm",
            title: "Konfirmasi Penyewaan (" + b.booking_code + ")",
            subtitle: "Verifikasi pesanan pembeli sebelum unit diserahkan / berstatus Disewa.",
            details: [
                ["Pelanggan", b.customer_name + " (" + b.customer_phone + ")"],
                ["Dokumen", b.account_document_status === "Valid" ? "✓ Valid · Terverifikasi" : b.account_document_status],
                ["Unit Motor", b.motor_name + " • " + b.plate_number],
                ["Jadwal Sewa", b.start_date + " s/d " + b.end_date + " (" + b.duration_days + " hari)"],
                ["Total Biaya", idrFormatter.format(b.total_cost)],
            ],
            warning:
                "Setelah dikonfirmasi, status unit motor berubah menjadi Disewa dan pesanan tidak dapat dibatalkan secara otomatis oleh pembeli.",
            submitLabel: "Ya, Konfirmasi & Ubah ke Disewa",
        });
    }

    function promptRejectBooking(b) {
        openConfirmModal({
            url: "/api/v1/admin/bookings/" + encodeURIComponent(b.booking_code) + "/reject",
            title: "Tolak Pesanan (" + b.booking_code + ")",
            subtitle: "Pesanan yang ditolak akan berstatus Dibatalkan.",
            details: [
                ["Pelanggan", b.customer_name],
                ["Unit Motor", b.motor_name + " • " + b.plate_number],
                ["Jadwal Sewa", b.start_date + " s/d " + b.end_date],
            ],
            warning: "Pesanan ini akan ditolak dan tidak dapat diaktifkan kembali.",
            submitLabel: "Ya, Tolak Pesanan",
        });
    }

    function promptApproveChange(b) {
        const cr = b.pending_change_request;
        openConfirmModal({
            url: "/api/v1/admin/bookings/" + encodeURIComponent(b.booking_code) + "/change-request/approve",
            title: "Setujui Perubahan Jadwal (" + b.booking_code + ")",
            subtitle: "Konfirmasi ajuan perubahan unit atau tanggal sewa dari pembeli.",
            details: [
                ["Pelanggan", b.customer_name],
                ["Jadwal Lama", b.motor_name + " (" + b.start_date + " s/d " + b.end_date + ")"],
                ["Ajuan Baru", cr.requested_motor_name + " (" + cr.requested_start_date + " s/d " + cr.requested_end_date + ")"],
                ["Total Baru", idrFormatter.format(cr.requested_total_cost)],
            ],
            warning:
                "Setelah disetujui, jadwal baru diterapkan, status unit menjadi Disewa, dan tidak dapat dibatalkan otomatis.",
            submitLabel: "Ya, Setujui Perubahan",
        });
    }

    function promptRejectChange(b) {
        const cr = b.pending_change_request;
        openConfirmModal({
            url: "/api/v1/admin/bookings/" + encodeURIComponent(b.booking_code) + "/change-request/reject",
            title: "Tolak Perubahan Jadwal (" + b.booking_code + ")",
            subtitle: "Tolak ajuan perubahan dan pertahankan jadwal sebelumnya.",
            details: [
                ["Pelanggan", b.customer_name],
                ["Jadwal Tetap", b.motor_name + " (" + b.start_date + " s/d " + b.end_date + ")"],
                ["Ajuan Ditolak", cr.requested_motor_name + " (" + cr.requested_start_date + " s/d " + cr.requested_end_date + ")"],
            ],
            warning: "Status pesanan akan dikembalikan ke status sebelum pengajuan perubahan (" + cr.previous_status + ").",
            submitLabel: "Ya, Tolak Perubahan",
        });
    }

    function promptCompleteBooking(b) {
        openConfirmModal({
            url: "/api/v1/admin/bookings/" + encodeURIComponent(b.booking_code) + "/complete",
            title: "Selesaikan Penyewaan (" + b.booking_code + ")",
            subtitle: "Tandai unit motor telah kembali dengan aman.",
            details: [
                ["Pelanggan", b.customer_name],
                ["Unit Motor", b.motor_name + " • " + b.plate_number],
                ["Jadwal Sewa", b.start_date + " s/d " + b.end_date],
            ],
            warning: "Status pesanan menjadi Selesai dan unit motor kembali Tersedia jika tidak ada sewa aktif lain.",
            submitLabel: "Ya, Selesaikan Sewa",
        });
    }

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

    async function postAdminAction(url) {
        showActionFeedback("", "");
        try {
            const res = await fetch(url, {
                method: "POST",
                headers: { Accept: "application/json" },
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Aksi gagal dijalankan.");
            }
            showActionFeedback("success", body.message || "Perubahan berhasil disimpan.");
            await loadDashboard();
        } catch (err) {
            showActionFeedback("error", err.message);
        }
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

    function renderNotifications(notifications, unreadCount, bookingsByCode) {
        elements.notifBadge.textContent = unreadCount + " Belum Dibaca";
        elements.notifList.replaceChildren();

        if (!notifications.length) {
            const empty = document.createElement("div");
            empty.className = "empty-cell";
            empty.textContent = "Belum ada notifikasi aktivitas pembeli.";
            elements.notifList.appendChild(empty);
            return;
        }

        const labelMap = {
            PESANAN_BARU: "Pesanan Baru",
            PEMBATALAN: "Pembatalan",
            UBAH_JADWAL: "Ubah Jadwal",
        };

        notifications.forEach((n) => {
            const card = document.createElement("div");
            card.className =
                "notif-item notif-" + n.event_type + (n.is_read ? "" : " unread");

            const content = document.createElement("div");
            const title = document.createElement("div");
            title.className = "notif-title";
            title.textContent = "[" + (labelMap[n.event_type] || n.event_type) + "] " + n.title;

            const msg = document.createElement("div");
            msg.className = "notif-msg";
            msg.textContent = n.message;

            const meta = document.createElement("div");
            meta.className = "notif-meta";
            meta.textContent = "Waktu: " + n.created_at + (n.is_read ? " • Sudah dibaca" : " • PERLU PERHATIAN");

            content.append(title, msg, meta);
            card.appendChild(content);

            const actions = document.createElement("div");
            actions.className = "action-btn-row";

            const booking = bookingsByCode.get(n.booking_code);
            if (booking) {
                if (booking.pending_change_request) {
                    const approveBtn = document.createElement("button");
                    approveBtn.type = "button";
                    approveBtn.className = "btn-confirm-sm";
                    approveBtn.textContent = "Setujui Perubahan";
                    approveBtn.addEventListener("click", () => promptApproveChange(booking));

                    const rejectBtn = document.createElement("button");
                    rejectBtn.type = "button";
                    rejectBtn.className = "btn-reject-sm";
                    rejectBtn.textContent = "Tolak";
                    rejectBtn.addEventListener("click", () => promptRejectChange(booking));
                    actions.append(approveBtn, rejectBtn);
                } else if (booking.status === "Menunggu") {
                    const confirmBtn = document.createElement("button");
                    confirmBtn.type = "button";
                    confirmBtn.className = "btn-confirm-sm";
                    confirmBtn.textContent = "Konfirmasi";
                    confirmBtn.addEventListener("click", () => promptConfirmBooking(booking));

                    const rejectBtn = document.createElement("button");
                    rejectBtn.type = "button";
                    rejectBtn.className = "btn-reject-sm";
                    rejectBtn.textContent = "Tolak";
                    rejectBtn.addEventListener("click", () => promptRejectBooking(booking));
                    actions.append(confirmBtn, rejectBtn);
                }
            }

            if (!n.is_read) {
                const readBtn = document.createElement("button");
                readBtn.type = "button";
                readBtn.className = "btn-secondary-sm";
                readBtn.textContent = "Tandai Dibaca";
                readBtn.addEventListener("click", () => {
                    postAdminAction("/api/v1/admin/notifications/" + encodeURIComponent(String(n.id)) + "/read");
                });
                actions.appendChild(readBtn);
            }

            if (actions.childNodes.length > 0) {
                card.appendChild(actions);
            }

            elements.notifList.appendChild(card);
        });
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

    function createActionCell(b) {
        const td = document.createElement("td");
        const stack = document.createElement("div");
        stack.className = "action-stack";

        if (b.pending_change_request) {
            const cr = b.pending_change_request;
            const crBox = document.createElement("div");
            crBox.className = "change-req-box";
            crBox.textContent =
                "Ajuan ubah: " + cr.requested_motor_name + " • " +
                cr.requested_start_date + " s/d " + cr.requested_end_date +
                " (" + idrFormatter.format(cr.requested_total_cost) + ")";
            stack.appendChild(crBox);

            const row = document.createElement("div");
            row.className = "action-btn-row";

            const approveBtn = document.createElement("button");
            approveBtn.type = "button";
            approveBtn.className = "btn-confirm-sm";
            approveBtn.textContent = "Setujui Perubahan";
            approveBtn.addEventListener("click", () => promptApproveChange(b));

            const rejectCrBtn = document.createElement("button");
            rejectCrBtn.type = "button";
            rejectCrBtn.className = "btn-reject-sm";
            rejectCrBtn.textContent = "Tolak Perubahan";
            rejectCrBtn.addEventListener("click", () => promptRejectChange(b));

            row.append(approveBtn, rejectCrBtn);
            stack.appendChild(row);
        } else if (b.status === "Menunggu") {
            const row = document.createElement("div");
            row.className = "action-btn-row";

            const confirmBtn = document.createElement("button");
            confirmBtn.type = "button";
            confirmBtn.className = "btn-confirm-sm";
            confirmBtn.textContent = "Konfirmasi";
            confirmBtn.addEventListener("click", () => promptConfirmBooking(b));

            const rejectBtn = document.createElement("button");
            rejectBtn.type = "button";
            rejectBtn.className = "btn-reject-sm";
            rejectBtn.textContent = "Tolak";
            rejectBtn.addEventListener("click", () => promptRejectBooking(b));

            row.append(confirmBtn, rejectBtn);
            stack.appendChild(row);
        } else if (b.status === "Dikonfirmasi" || b.status === "Berjalan") {
            const row = document.createElement("div");
            row.className = "action-btn-row";

            if (b.status === "Dikonfirmasi" && b.payment_status === "Lunas") {
                const start = document.createElement("button");
                start.type = "button";
                start.className = "btn-confirm-sm";
                start.textContent = "Mulai Sewa";
                start.addEventListener("click", () => openConfirmModal({
                    url: "/api/v1/admin/bookings/" + encodeURIComponent(b.booking_code) + "/start",
                    title: "Mulai sewa " + b.booking_code,
                    subtitle: "Pastikan motor sudah diserahkan kepada pelanggan.",
                    details: [["Pelanggan", b.customer_name], ["Unit", b.plate_number]],
                    warning: "Status pesanan akan berubah menjadi Berjalan.",
                    submitLabel: "Ya, Mulai Sewa",
                }));
                row.appendChild(start);
            } else if (b.status === "Dikonfirmasi") {
                const pending = document.createElement("small");
                pending.textContent = "Menunggu Pembayaran";
                row.appendChild(pending);
            }
            const completeBtn = document.createElement("button");
            completeBtn.type = "button";
            completeBtn.className = "btn-complete-sm";
            completeBtn.textContent = "Selesaikan Sewa";
            completeBtn.addEventListener("click", () => promptCompleteBooking(b));
            row.appendChild(completeBtn);
            stack.appendChild(row);
        } else {
            const muted = document.createElement("span");
            muted.style.color = "var(--muted)";
            muted.style.fontSize = "0.78rem";
            muted.textContent = "-";
            stack.appendChild(muted);
        }

        td.appendChild(stack);
        return td;
    }

    function renderBookings(bookings) {
        elements.bookingsTbody.replaceChildren();
        if (!bookings.length) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 8;
            td.className = "empty-cell";
            td.textContent = "Tidak ada pesanan yang sesuai filter.";
            tr.appendChild(td);
            elements.bookingsTbody.appendChild(tr);
            return;
        }

        bookings.forEach((b) => {
            const tr = document.createElement("tr");
            const statusLabel = b.pending_change_request
                ? "Menunggu Konfirmasi"
                : b.status;

            const statusTd = document.createElement("td");
            const span = document.createElement("span");
            span.className = "pill pill-" + b.status;
            span.textContent = statusLabel;
            statusTd.appendChild(span);
            if (b.account_document_status) {
                const doc = document.createElement(b.document_id ? "a" : "small");
                doc.textContent = b.account_document_status === "Valid" ? "✓ Terverifikasi" : "Dokumen: " + b.account_document_status;
                if (b.document_id) doc.href = "/admin/dokumen#doc-" + b.document_id;
                doc.className = "ride-doc-link";
                statusTd.appendChild(doc);
            }

            tr.append(
                createCell(b.booking_code),
                createCell(b.customer_name + " (" + b.customer_phone + ")"),
                createCell(b.motor_name + " • " + b.plate_number),
                createCell(b.pickup_location),
                createCell(b.start_date + " s/d " + b.end_date + " (" + b.duration_days + " hr)"),
                createCell(idrFormatter.format(b.total_cost)),
                statusTd,
                createActionCell(b)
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

    function verificationCard(title, detail, label, href, warning = false) {
        const card = document.createElement("div");
        card.className = warning ? "notif-item unread" : "notif-item";
        const copy = document.createElement("div");
        const heading = document.createElement("div");
        heading.className = "notif-title";
        heading.textContent = title;
        heading.translate = warning;
        const message = document.createElement("div");
        message.className = "notif-msg";
        message.translate = false;
        message.textContent = detail;
        copy.append(heading, message);
        const link = document.createElement("a");
        link.className = warning ? "btn-secondary-sm" : "btn-confirm-sm";
        link.href = href;
        link.textContent = label;
        card.append(copy, link);
        return card;
    }

    let lastQueue = "";
    let loadingQueue = false;
    async function refreshVerifications() {
        if (loadingQueue || document.hidden) return;
        loadingQueue = true;
        const error = document.getElementById("verification-error");
        const list = document.getElementById("verification-list");
        try {
            const response = await fetch("/api/v1/admin/documents/pending", {cache: "no-store"});
            if (!response.ok) throw Error(response.status);
            const requests = await response.json();
            error.hidden = true;
            const signature = JSON.stringify(requests);
            if (signature === lastQueue) return;
            const warning = document.getElementById("verification-warning");
            const count = document.getElementById("verification-count");
            count.hidden = !requests.length;
            count.textContent = String(requests.length);
            warning.replaceChildren();
            if (requests.length) {
                const names = requests.slice(0, 3).map(r => r.full_name).join(", ");
                warning.append(verificationCard("Pembeli menunggu verifikasi", names +
                    (requests.length > 3 ? " …" : "") + " (" + requests.length + ")",
                    "Lihat antrean", "#verification-queue", true));
                list.replaceChildren(...requests.map(r => verificationCard(
                    r.full_name + " · #" + r.id,
                    (r.kind === "local" ? "KTP" : "ID luar negeri") + " · " + r.licence + " · " + r.submitted_wita + " WITA",
                    "Periksa dokumen", "/admin/dokumen#doc-" + r.id
                )));
            } else {
                const empty = document.createElement("div");
                empty.className = "empty-cell";
                empty.textContent = "Tidak ada pengajuan yang menunggu verifikasi.";
                list.replaceChildren(empty);
            }
            lastQueue = signature;
        } catch {
            if (!lastQueue) list.replaceChildren();
            error.hidden = false;
        } finally {
            loadingQueue = false;
        }
    }
    setInterval(refreshVerifications, 15000);
    document.addEventListener("visibilitychange", refreshVerifications);
    window.addEventListener("pageshow", event => {
        if (event.persisted) refreshVerifications();
    });

    async function loadDashboard() {
        refreshVerifications();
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
            if (res.status === 401 || res.status === 403) {
                window.location.href = "/login";
                return;
            }
            if (!res.ok) {
                throw new Error("HTTP " + res.status);
            }
            const data = await res.json();
            const bookingsByCode = new Map();
            (data.recent_bookings || []).forEach((b) => bookingsByCode.set(b.booking_code, b));

            renderKPIs(data.kpi);
            renderNotifications(data.notifications || [], data.unread_notification_count || 0, bookingsByCode);
            renderOrderStatusBars(data.kpi.orders_by_status, data.kpi.total_orders);
            renderSecurityPosture(data.security_posture);
            renderBookings(data.recent_bookings);
            renderFleet(data.fleet_overview);
        } catch (err) {
            elements.bookingsTbody.replaceChildren();
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 8;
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

    elements.actionClose.addEventListener("click", () => {
        showActionFeedback("", "");
    });

    elements.markAllReadBtn.addEventListener("click", () => {
        postAdminAction("/api/v1/admin/notifications/read-all");
    });

    elements.confirmModalClose.addEventListener("click", closeConfirmModal);
    elements.confirmModalCancel.addEventListener("click", closeConfirmModal);
    elements.confirmModal.addEventListener("click", (e) => {
        if (e.target === elements.confirmModal) closeConfirmModal();
    });
    elements.confirmModalSubmit.addEventListener("click", async () => {
        if (!pendingActionUrl) return;
        const targetUrl = pendingActionUrl;
        elements.confirmModalSubmit.disabled = true;
        closeConfirmModal();
        await postAdminAction(targetUrl);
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
