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
        orders: document.getElementById("order-list"),
        running: document.getElementById("running-list"),
        fleetTbody: document.getElementById("fleet-tbody"),
        fleetSummaryTag: document.getElementById("fleet-summary-tag"),
        payment: document.getElementById("payment-filter"),
        searchInput: document.getElementById("search-input"),
        refreshBtn: document.getElementById("refresh-btn"),
        banner: document.getElementById("planned-banner"),
        bannerTitle: document.getElementById("banner-title"),
        bannerDesc: document.getElementById("banner-desc"),
        bannerClose: document.getElementById("banner-close"),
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
                ["Pembayaran", b.payment_status],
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

    function renderPager(nav, current, pages, showPage) {
        const numbers = nav.querySelector(".page-numbers");
        const [prev, next] = nav.querySelectorAll(":scope > button");
        nav.hidden = pages === 1;
        prev.disabled = current === 1;
        next.disabled = current === pages;
        numbers.replaceChildren();
        const first = Math.max(1, Math.min(current - 2, pages - 4));
        for (let i = first; i <= Math.min(first + 4, pages); i++) {
            const button = part("button", "", String(i));
            button.type = "button";
            if (i === current) button.setAttribute("aria-current", "page");
            button.onclick = () => showPage(i);
            numbers.append(button);
        }
        prev.onclick = () => showPage(current - 1);
        next.onclick = () => showPage(current + 1);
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

    const workPanel = document.getElementById("work-panel");
    const workTabs = document.querySelectorAll("[data-work]");
    let workItems = [], workType = "all", workPage = 1, workRequest = 0;
    let workSignature = "";
    function actionType(b) {
        if (b.pending_change_request) return "change";
        return b.status === "Menunggu" ? "confirm" : "handover";
    }

    const workSort = document.getElementById("work-sort");
    const workToggle = document.getElementById("work-toggle");
    const workDetails = document.getElementById("work-details");
    const startDate = b => b.pending_change_request?.requested_start_date || b.start_date;
    const oldestOrder = (a, b) => compare(a.created_at, b.created_at) || a.id - b.id;
    const workSorts = {
        start: (a, b) => compare(startDate(a), startDate(b)) || oldestOrder(a, b),
        new: (a, b) => oldestOrder(b, a),
        old: oldestOrder,
        name: (a, b) => compare(a.customer_name, b.customer_name),
        reverse: (a, b) => compare(b.customer_name, a.customer_name),
        cost: (a, b) => b.total_cost - a.total_cost,
    };
    function expandWork(expanded) {
        workDetails.hidden = !expanded;
        workToggle.setAttribute("aria-expanded", String(expanded));
        workToggle.textContent = expanded ? "Sembunyikan" : "Tampilkan";
    }
    workToggle?.addEventListener("click", () => expandWork(workDetails.hidden));
    workSort?.addEventListener("change", () => renderWork(1));

    function renderWork(page) {
        const filtered = workItems.filter(b => workType === "all" || actionType(b) === workType)
            .sort(workSorts[workSort.value]);
        workPanel.classList.toggle("is-clear", !workItems.length);
        workTabs.forEach(tab => {
            const key = tab.dataset.work;
            tab.setAttribute("aria-pressed", String(workType === key));
            tab.querySelector("strong").textContent = key === "all" ? workItems.length :
                workItems.filter(b => actionType(b) === key).length;
        });
        const pageSize = 4;
        const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
        workPage = Math.min(page, pages);
        renderPager(document.getElementById("work-pages"), workPage, pages, renderWork);
        const list = document.getElementById("work-list");
        const today = new Intl.DateTimeFormat("sv-SE", {timeZone: "Asia/Makassar"}).format(new Date());
        const labels = {confirm: "Menunggu konfirmasi", change: "Permintaan ubah jadwal", handover: "Siap diserahkan"};
        const cards = filtered.slice((workPage - 1) * pageSize, workPage * pageSize).map(b => {
            const card = part("div", "work-item");
            const copy = part("div", "work-copy");
            const meta = part("div", "work-meta");
            meta.append(part("strong", "", labels[actionType(b)]));
            const date = startDate(b);
            if (date <= today) meta.append(part("span", "work-urgent", date < today ? "Lewat jadwal" : "Hari ini"));
            const link = part("a", "", b.customer_name + " · " + b.booking_code);
            link.href = "/admin/pesanan?booking=" + encodeURIComponent(b.booking_code);
            link.translate = false;
            copy.append(meta, link, part("span", "", b.motor_name + " · " + b.plate_number),
                part("span", "", b.start_date + " – " + b.end_date + " · " + b.payment_status));
            card.append(copy, createActions(b, true));
            return card;
        });
        list.replaceChildren(...cards);
        if (!cards.length) list.append(part("div", "work-empty", workItems.length
            ? "Tidak ada pesanan dalam kategori ini." : "Semua pesanan sudah ditangani."));
    }
    workTabs.forEach(tab => tab.onclick = () => {
        workType = tab.dataset.work;
        expandWork(true);
        renderWork(1);
    });
    async function refreshWork() {
        if (!workPanel || document.hidden) return;
        const version = ++workRequest;
        const error = document.getElementById("work-error");
        try {
            const response = await fetch("/api/v1/admin/action-queue", {cache: "no-store"});
            if (!response.ok) throw Error(response.status);
            const items = await response.json();
            if (version !== workRequest) return;
            error.hidden = true;
            const signature = JSON.stringify(items);
            if (signature === workSignature) return;
            workItems = items;
            renderWork(workPage);
            workSignature = signature;
        } catch {
            if (version === workRequest) error.hidden = false;
        }
    }
    if (workPanel) {
        setInterval(refreshWork, 30000);
        document.addEventListener("visibilitychange", refreshWork);
    }

    function createActions(b, queue = false) {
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
            } else if (b.status === "Dikonfirmasi" && b.payment_method === "Bayar di Tempat (COD)") {
                const receipt = part("button", "btn-confirm-sm", "Catat pembayaran");
                receipt.type = "button";
                receipt.onclick = () => openConfirmModal({
                    url: "/api/v1/admin/bookings/" + encodeURIComponent(b.booking_code) + "/payment?total=" + b.total_cost,
                    title: "Pembayaran " + b.booking_code,
                    subtitle: "Pastikan pembayaran tunai atau EDC sudah diterima.",
                    details: [["Pelanggan", b.customer_name], ["Total", idrFormatter.format(b.total_cost)]],
                    warning: "Pesanan akan ditandai lunas.",
                    submitLabel: "Pembayaran sudah diterima",
                });
                row.appendChild(receipt);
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
            if (!queue && b.status === "Berjalan") row.appendChild(completeBtn);
            stack.appendChild(row);
        } else {
            const muted = document.createElement("span");
            muted.style.color = "var(--muted)";
            muted.style.fontSize = "0.78rem";
            muted.textContent = "-";
            stack.appendChild(muted);
        }

        return stack;
    }

    function part(tag, cls, text) {
        const node = document.createElement(tag);
        node.className = cls;
        if (text != null) node.textContent = text;
        return node;
    }

    function info(label, value, sub) {
        const box = part("div", "rental-info");
        box.append(part("small", "", label), part("strong", "", value));
        if (sub) box.append(part("span", "", sub));
        return box;
    }

    function orderTime(value) {
        if (!value) return "—";
        const date = new Date(value.replace(" ", "T") + "Z");
        if (Number.isNaN(date.getTime())) return value;
        return date.toLocaleString("id-ID", {
            timeZone: "Asia/Makassar", dateStyle: "medium", timeStyle: "short"
        }) + " WITA";
    }

    function rentalCard(b) {
        const card = part("article", "rental-card");
        const header = part("div", "rental-header");
        const name = part("strong", "", b.customer_name);
        name.translate = false;
        header.append(window.chatPortrait(b.user_id, b.avatar, b.customer_name), name);
        if (b.account_document_status) {
            const doc = part(b.document_id ? "a" : "small", "ride-doc-link",
                b.account_document_status === "Valid" ? "✓ Terverifikasi" : "Dokumen: " + b.account_document_status);
            if (b.document_id) doc.href = "/admin/dokumen#doc-" + b.document_id;
            header.append(doc);
        }
        header.append(part("span", "rental-code", b.booking_code));
        const body = part("div", "rental-body");
        const unit = part("div", "rental-unit");
        const fallback = part("span", "unit-photo", "Tanpa foto");
        if (b.motor_cover_image) {
            const img = part("img", "unit-photo");
            img.alt = b.motor_name;
            img.loading = elements.orders ? "lazy" : "eager";
            img.onerror = () => img.replaceWith(fallback);
            img.src = b.motor_cover_image;
            unit.append(img);
        } else unit.append(fallback);
        unit.append(info("Unit motor", b.motor_name, b.plate_number));
        const payment = info("Total biaya", idrFormatter.format(b.total_cost), b.payment_status);
        if (elements.orders && b.payment_method) {
            payment.append(part("span", "", [...new Set([b.payment_method, b.payment_channel].filter(Boolean))].join(" · ")));
        }
        const period = info("Periode sewa", b.start_date + " – " + b.end_date, b.duration_days + " hari");
        const pickup = info("Lokasi ambil", b.pickup_location, b.customer_phone);
        const actions = part("div", "rental-actions");
        actions.append(part("span", "pill pill-" + b.status, b.status));
        if (b.pending_change_request || !["Dibatalkan", "Selesai"].includes(b.status)) actions.append(createActions(b));
        body.append(unit, payment, period, pickup, actions);
        card.append(header, body);
        if (elements.orders) {
            const details = part("details", "rental-details");
            const breakdown = part("div", "order-breakdown");
            breakdown.append(info("Pesanan dibuat", orderTime(b.created_at)),
                info("Waktu pembayaran", orderTime(b.paid_at)),
                info("Tarif harian", b.daily_rate_snapshot ? idrFormatter.format(b.daily_rate_snapshot) : "—"),
                info("Alamat pengambilan", b.pickup_address || b.pickup_location),
                info("Catatan", b.notes || "Tidak ada catatan"));
            details.append(part("summary", "", "Periksa rincian"), breakdown);
            details.open = elements.searchInput.value === b.booking_code;
            card.append(details);
        }
        return card;
    }

    const compare = new Intl.Collator("id", { sensitivity: "base", numeric: true }).compare;

    function setupSummary(key, size, sorts, display) {
        const sort = document.getElementById(key + "-sort");
        const nav = document.getElementById(key + "-pages");
        let rows = [];
        let current = 1;
        function showPage(number) {
            const pages = Math.max(1, Math.ceil(rows.length / size));
            current = Math.min(pages, Math.max(1, number));
            display(rows, current);
            renderPager(nav, current, pages, showPage);
        }
        function update(items, page) {
            rows = items.slice().sort(sorts[sort.value]);
            showPage(page);
        }
        let source = [];
        sort.onchange = () => update(source, 1);
        return items => {
            source = items;
            update(items, current);
        };
    }

    function setupRunningList() {
        const oldest = (a, b) => compare(a.created_at, b.created_at) || a.id - b.id;
        const sorts = {
            due: (a, b) => compare(a.end_date, b.end_date),
            new: (a, b) => oldest(b, a),
            old: oldest,
            name: (a, b) => compare(a.customer_name, b.customer_name),
            reverse: (a, b) => compare(b.customer_name, a.customer_name),
            motor: (a, b) => compare(a.motor_name, b.motor_name),
            cost: (a, b) => b.total_cost - a.total_cost,
        };
        const size = 3;
        return setupSummary("running", size, sorts, (rows, current) => {
            // Each page shares the same three grid rows, sized to the tallest card in each slot.
            const cards = rows.map((booking, index) => {
                const card = rentalCard(booking);
                card.style.gridArea = (index % size + 1) + " / 1";
                card.inert = Math.floor(index / size) + 1 !== current;
                return card;
            });
            elements.running.replaceChildren(...cards);
            if (!rows.length) {
                elements.running.append(part("div", "empty-cell", "Belum ada penyewaan yang sedang berjalan."));
            }
        });
    }
    const renderRunning = elements.running ? setupRunningList() : null;

    let orders = [], filter = "Semua", page = 1;
    const pageSize = 10;
    function renderOrders() {
        const term = elements.searchInput.value.trim().toLowerCase();
        const matches = orders.filter(b => {
            const statusOK = filter === "Belum Bayar"
                ? b.payment_status === "Menunggu Pembayaran" && !["Dibatalkan", "Selesai"].includes(b.status)
                : filter === "Semua" || b.status === filter;
            return statusOK && (!elements.payment.value || b.payment_method === elements.payment.value)
                && [b.booking_code, b.customer_name, b.customer_phone, b.motor_name, b.plate_number, b.pickup_location]
                    .join(" ").toLowerCase().includes(term);
        });
        const pages = Math.ceil(matches.length / pageSize);
        page = Math.min(page, pages || 1);
        document.getElementById("order-count").textContent = matches.length + " Pesanan";
        elements.orders.replaceChildren(...matches.slice((page - 1) * pageSize, page * pageSize).map(rentalCard));
        if (!matches.length) elements.orders.append(part("div", "empty-cell", "Tidak ada pesanan yang sesuai filter."));
        const nav = document.getElementById("order-pages");
        nav.replaceChildren();
        if (pages > 1) {
            for (let i = Math.max(1, page - 2); i <= Math.min(pages, page + 2); i++) {
                const button = part("button", i === page ? "btn-confirm-sm" : "btn-secondary-sm", String(i));
                if (i === page) button.setAttribute("aria-current", "page");
                button.onclick = () => {
                    page = i;
                    renderOrders();
                    document.getElementById("orders-panel").scrollIntoView();
                };
                nav.append(button);
            }
        }
    }

    function setupFleet() {
        const size = 10;
        const name = m => [m.brand, m.model].filter(v => v && v !== "-").join(" ");
        const sorts = {
            status: (a, b) => compare(a.status, b.status) || compare(name(a), name(b)),
            name: (a, b) => compare(name(a), name(b)),
            reverse: (a, b) => compare(name(b), name(a)),
            plate: (a, b) => compare(a.plate_number, b.plate_number),
            category: (a, b) => compare(a.category_name, b.category_name),
            low: (a, b) => a.daily_rate - b.daily_rate,
            high: (a, b) => b.daily_rate - a.daily_rate,
        };
        return setupSummary("fleet", size, sorts, (motors, current) => {
            const rows = motors.slice((current - 1) * size, current * size).map(m => {
                const tr = document.createElement("tr");
                tr.append(createCell(m.plate_number), createCell(name(m)), createCell(m.category_name),
                    createCell(idrFormatter.format(m.daily_rate)), createPillCell(m.status));
                return tr;
            });
            if (!rows.length) {
                const empty = part("td", "empty-cell", "Belum ada unit motor.");
                empty.colSpan = 5;
                elements.fleetTbody.replaceChildren(document.createElement("tr"));
                elements.fleetTbody.firstChild.append(empty);
                return;
            }
            // Reserve the missing rows on the last page without repeating any unit data.
            while (motors.length > size && rows.length < size) {
                const spacer = document.createElement("tr");
                spacer.setAttribute("aria-hidden", "true");
                const cell = document.createElement("td");
                cell.append(part("span", "pill", "\u00a0"));
                cell.colSpan = 5;
                spacer.append(cell);
                rows.push(spacer);
            }
            elements.fleetTbody.replaceChildren(...rows);
        });
    }
    const renderFleet = elements.fleetTbody ? setupFleet() : null;

    function verificationCard(title, detail, label, href) {
        const card = document.createElement("div");
        card.className = "notif-item";
        const copy = document.createElement("div");
        const heading = document.createElement("div");
        heading.className = "notif-title";
        heading.textContent = title;
        heading.translate = false;
        const message = document.createElement("div");
        message.className = "notif-msg";
        message.translate = false;
        message.textContent = detail;
        copy.append(heading, message);
        const link = document.createElement("a");
        link.className = "btn-confirm-sm";
        link.href = href;
        link.textContent = label;
        card.append(copy, link);
        return card;
    }

    let lastQueue = "";
    let loadingQueue = false;
    async function refreshVerifications() {
        if (elements.orders || loadingQueue || document.hidden) return;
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
            const count = document.getElementById("verification-count");
            count.hidden = !requests.length;
            count.textContent = String(requests.length);
            if (requests.length) {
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
    document.addEventListener("documents-reviewed", loadDashboard);
    setInterval(refreshVerifications, 15000);
    document.addEventListener("visibilitychange", refreshVerifications);
    window.addEventListener("pageshow", event => {
        if (event.persisted) refreshVerifications();
    });

    const period = document.getElementById("kpi-period");
    let appliedPeriod = "all";
    let dashboardRequest = 0;
    period?.addEventListener("change", loadDashboard);

    async function loadDashboard() {
        const requestId = ++dashboardRequest;
        refreshVerifications();
        refreshWork();
        const url = period ? "/api/v1/admin/dashboard?period=" + period.value : "/api/v1/admin/orders";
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
            if (requestId !== dashboardRequest) return;
            if (elements.orders) {
                orders = data.recent_bookings;
                const method = elements.payment.value;
                const methods = new Set(orders.map(b => b.payment_method).filter(Boolean));
                elements.payment.replaceChildren(new Option("Semua metode pembayaran", ""));
                methods.forEach(m => elements.payment.add(new Option(m, m)));
                if (methods.has(method)) elements.payment.value = method;
                renderOrders();
                return;
            }
            appliedPeriod = period.value;
            document.getElementById("status-period").textContent = period.selectedOptions[0].textContent;
            renderKPIs(data.kpi);
            renderOrderStatusBars(data.kpi.orders_by_status, data.kpi.total_orders);

            renderRunning(data.running_bookings);
            renderFleet(data.fleet_overview);
        } catch (err) {
            if (requestId !== dashboardRequest) return;
            if (period) period.value = appliedPeriod;
            showActionFeedback("error", "Gagal memuat data. " + err.message);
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

    elements.refreshBtn.addEventListener("click", () => window.location.reload());
    if (elements.orders) {
        const filters = document.getElementById("order-filters");
        elements.searchInput.value = new URLSearchParams(location.search).get("booking") || "";
        const tabs = document.querySelectorAll("[data-filter]");
        function selectTab(value) {
            filter = value;
            tabs.forEach(btn => btn.setAttribute("aria-pressed", String(btn.dataset.filter === filter)));
            page = 1;
            renderOrders();
        }
        tabs.forEach(btn => btn.onclick = () => selectTab(btn.dataset.filter));
        filters.onsubmit = event => {
            event.preventDefault();
            selectTab(filter);
        };
        filters.onreset = () => setTimeout(() => selectTab("Semua"), 0);
        elements.searchInput.oninput = elements.payment.onchange = () => selectTab(filter);
    }
    loadDashboard();
})();
