"use strict";

// The two portals share one preference. Translate labels without modifying API values.
(() => {
    const picker = document.getElementById("catalog-language");
    const key = "baliride.language";
    const original = new WeakMap();
    const attrs = ["placeholder", "title", "aria-label", "alt"];
    const skip = [
        "script", "style", "textarea", "[translate=no]", "#catalog-language", ".leaflet-pane",
        ".buyer-name", ".portal-user-name", ".profile-avatar-name", "#desk-name", ".gantt-pill",
        ".buyer-avatar", ".portal-user-avatar", ".profile-big-avatar", ".chat-portrait",
        ".order-item-title", ".motor-title", "#detail-title", "#detail-description",
        ".armada-title", ".armada-desc-snip", "#modal-description", ".desk-profile:not(.ride-tools a)", "#hub-choice", "#card-email"
    ].join(",");
    const label = text => englishLabels.get(text) ?? text;
    const patterns = [
        [/^Dokumen Anda belum valid · (.+)$/, (_, status) => "Documents not yet verified · " + label(status)],
        [/^\[Pesanan Baru\] Pesanan Baru Menunggu Konfirmasi /, "[New booking] Awaiting confirmation "],
        [/^\[Pembatalan\] Pembatalan Pesanan oleh Pembeli /, "[Cancellation] Customer cancelled booking "],
        [/^\[Ubah Jadwal\] Permintaan Ubah Jadwal \/ Pesanan /, "[Change] Booking change requested "],
        [/^Pembeli (.+?) memesan (.+)$/, "Customer $1 booked $2"],
        [/^Pembeli (.+?) membatalkan pesanan (.+)$/, "Customer $1 cancelled booking $2"],
        [/^Pembeli (.+?) mengajukan perubahan pada (.+)$/, "Customer $1 requested a change to $2"],
        [/^Maks\. Rp (.+) \/ hari$/, "Max. Rp $1 / day"],
        [/^Memuat.*\.\.\.$/, "Loading..."],
        [/^Pencarian untuk "(.*)"$/, 'Search results for "$1"'],
        [/^(\d+) unit ditemukan \((\d+) tersedia\)$/, "$1 results ($2 available)"],
        [/^Plat(:?) (.+) • Tahun (\d+)$/, "Plate$1 $2 • Year $3"],
        [/^Plat(:?) /, "Plate$1 "],
        [/^Tahun (\d+)$/, "Year $1"],
        [/^Menunggu konfirmasi: (\d+)$/, "Pending confirmation: $1"],
        [/^([0-9]+) notifikasi$/, "$1 notifications"],
        [/^Pelanggan terdaftar: (\d+)$/, "Registered customers: $1"],
        [/^Dari total (\d+) unit motor$/, "Out of $1 motorcycles"],
        [/^(\d+) Belum Dibaca$/, "$1 unread"],
        [/^(Chat|Notifikasi), (\d+) belum dibaca$/, (_, name, n) => label(name) + ", " + n + " unread"],
        [/^(\d+) Tersedia \/ (\d+) Disewa \/ (\d+) Perawatan$/, "$1 available / $2 rented / $3 under maintenance"],
        [/^(\d+\/\d+) kata$/, "$1 words"],
        [/^\(maks\. (\d+)\)$/, "(max. $1)"],
        [/^Lengkapi informasi utama .*?maks\. (\d+) kata\) serta foto hingga (\d+) gambar\.$/,
            "Enter the name, price, status and description (up to $1 words) and add up to $2 photos."],
        [/^KTP Indonesia · /, "Indonesian ID (KTP) · "],
        [/^ID luar negeri · /, "Foreign ID · "],
        [/^Catatan admin —/, "Admin note —"],
        [/^KTP & SIM C berstatus (.*)$/, (_, status) => "KTP and SIM C: " + label(status)],
        [/^Menunggu persetujuan perubahan jadwal: /, "Awaiting approval of schedule change: "],
        [/^(Batalkan Pesanan|Ubah Jadwal Pesanan|Mulai sewa) (BR-.+)$/,
            (_, action, code) => (action === "Mulai sewa" ? "Start rental" : label(action)) + " " + code],
        [/^(Konfirmasi Penyewaan|Tolak Pesanan|Setujui Perubahan Jadwal|Tolak Perubahan Jadwal|Selesaikan Penyewaan) \((.+)\)$/,
            (_, action, code) => label(action) + " (" + code + ")"],
        [/^Status pesanan akan dikembalikan ke status sebelum pengajuan perubahan \((.+)\)\.$/,
            (_, status) => "The previous booking status will be restored (" + label(status) + ")."],
        [/^Sewa (BR-\S+) - (\S+) (.*)$/, (_, code, status, dates) => "Rental " + code + " - " + label(status) + " " + dates],
        [/^Sewa (BR-\S+) berakhir (besok|hari ini) \((.+)\)\. Siapkan pengembalian motor\.$/,
            (_, code, day, date) => "Rental " + code + " ends " + (day === "besok" ? "tomorrow" : "today") + " (" + date + "). Please return the motorcycle on time."],
        [/^Dokumen (.+) siap diperiksa\.$/, "Documents for $1 are ready for review."],
        [/^Waktu: (.+) • Sudah dibaca$/, "Time: $1 • Read"],
        [/^Waktu: (.+) • PERLU PERHATIAN$/, "Time: $1 • NEEDS ATTENTION"],
        [/^Kode Booking (.+) sudah terbayar\. Anda dapat melihat ringkasan akhir\.$/, "Booking $1 has been paid. You can view the summary."],
        [/^Buka aplikasi Mobile Banking atau ATM sesuai channel \((.*)\)\.$/, "Open your mobile banking app or use an ATM ($1)."],
        [/^Masukkan nomor Virtual Account (.*)\.$/, "Enter virtual account number $1."],
        [/^Pastikan nama merchant BaliRide dan nominal (.*) sudah sesuai, lalu konfirmasi PIN\.$/, "Check that the merchant is BaliRide and the amount is $1, then confirm with your PIN."],
        [/^Periksa nominal (.*) lalu masukkan PIN untuk menyelesaikan pembayaran\.$/, "Check the amount ($1) and enter your PIN to pay."],
        [/^Buka aplikasi (.+) di ponsel Anda\.$/, "Open $1 on your phone."],
        [/^Pilih menu Bayar \/ Transfer ke Merchant BaliRide dengan kode referensi (.*)\.$/, "Select Pay / Transfer to BaliRide using reference $1."],
        [/^Periksa nominal tagihan sebesar (.*)\.$/, "Check the amount due: $1."],
        [/^Periksa kode transaksi (.*) dan total tagihan (.*)\.$/, "Verify transaction code $1 and the total of $2."],
        [/^Tunjukkan kode booking (.+) beserta KTP & SIM C asli ke petugas Hub BaliRide\.$/, "Show booking code $1 and your original KTP and SIM C to the BaliRide staff."],
        [/^Lakukan pembayaran sebesar (.+) secara tunai atau melalui mesin EDC\.$/, "Pay $1 in cash or by card."],
    ];

    function translate(text) {
        if (text.endsWith(" — Katalog BaliRide")) return text.replace("Katalog BaliRide", "BaliRide catalog");
        if (text.endsWith(" — BaliRide Admin — Sistem Penyewaan Motor Bali")) {
            const heading = text.split(" — ")[0];
            return (englishLabels.get(heading + " —") || label(heading) + " —") + " BaliRide";
        }
        if (englishLabels.has(text)) return label(text);
        if (!/[a-z]/i.test(text)) return text;
        if (text.startsWith("Catatan: ")) return "Notes: " + text.slice(9);
        for (const [pattern, replacement] of patterns) {
            if (pattern.test(text)) {
                text = text.replace(pattern, replacement);
                break;
            }
        }
        return text
            .replace(/^([0-9]+) kali$/, (_, n) => n + (n === "1" ? " time" : " times"))
            .replace(/^([^:]+):(?: (.*))?$/, (_, name, value) => label(name) + ":" + (value ? " " + label(value) : ""))
            .replace(/(\d{4}-\d\d-\d\d) s\/d /g, "$1 to ")
            .replace(/(\d+) (hari|hr)\b/g, (_, n) => n + (n === "1" ? " day" : " days"))
            .replace(/ \/ hari$/, " / day").replace(/\/hr \(/, "/day (")
            .replace(/\((Menunggu Pembayaran|Lunas|Tersedia|Disewa|Perawatan|Dikonfirmasi|Berjalan|Menunggu)\)/g, (_, value) => "(" + label(value) + ")")
            .replace(/ • Dokumen:$/, " • Documents:").replace(/ • Lunas$/, " • Paid")
            .replace(/Menunggu konfirmasi admin\.$/, "Awaiting admin confirmation.")
            .replace(/(^| • )(Skutik Harian|Bebek \/ Cub)(?= • |$)/g, (_, sep, category) => sep + label(category))
            .replace(/ • Plat /, " • Plate ")
            .replace(/ · Internasional\b/, " · International")
            .replace(/ — Sistem Penyewaan Motor Bali$/, " — Bali motorcycle rentals");
    }

    function preference() {
        try { return localStorage.getItem(key) === "en" ? "en" : "id"; }
        catch { return "id"; }
    }
    let lang = preference();
    function update(node, name, value) {
        if (!value?.trim()) return;
        const previous = original.get(node)?.[name];
        const raw = previous?.rendered === value ? previous.raw : value;
        const trimmed = raw.trim();
        const rendered = lang === "en" ? raw.replace(trimmed, () => translate(trimmed)) : raw;
        if (value === rendered) return;
        if (!original.has(node)) original.set(node, {});
        original.get(node)[name] = {raw, rendered};
        if (name === "text") node.data = rendered;
        else node.setAttribute(name, rendered);
    }
    function visit(node) {
        if (node.nodeType === Node.TEXT_NODE) {
            const parent = node.parentElement;
            if (!parent || parent.matches(".motor-specs") || parent.closest(skip)) return;
            if (parent.matches("option:not([value])")) parent.value = parent.textContent;
            update(node, "text", node.data);
        } else if (node.nodeType === Node.ELEMENT_NODE && !node.closest(skip)) {
            for (const attr of attrs) update(node, attr, node.getAttribute(attr));
            for (const child of node.childNodes) visit(child);
        }
    }
    const observer = new MutationObserver(records => {
        for (const record of records) {
            if (record.type === "childList") {
                for (const item of record.addedNodes) if (item.isConnected) visit(item);
            } else if (record.type === "attributes") {
                const attr = record.attributeName;
                if (!record.target.closest(skip)) update(record.target, attr, record.target.getAttribute(attr));
            } else visit(record.target);
        }
    });
    function apply(code) {
        observer.disconnect();
        lang = code;
        document.documentElement.lang = code;
        picker.querySelector("i").className = "flag flag-" + code;
        picker.querySelector("b").textContent = code.toUpperCase();
        picker.title = code === "id" ? "Switch to English" : "Ganti ke Bahasa Indonesia";
        picker.setAttribute("aria-label", picker.title);
        visit(document.body);
        const title = document.querySelector("title");
        if (title) {
            visit(title);
            observer.observe(title, {childList:true, characterData:true, subtree:true});
        }
        observer.observe(document.body, {
            childList: true, subtree: true, characterData: true, attributeFilter: attrs
        });
    }
    picker.addEventListener("click", () => {
        const next = lang === "en" ? "id" : "en";
        try { localStorage.setItem(key, next); } catch { /* Session-only display when storage is blocked. */ }
        apply(next);
    });
    function sync() {
        const stored = preference();
        if (stored !== lang) apply(stored);
    }
    window.addEventListener("storage", event => { if (event.key === key || event.key === null) sync(); });
    window.addEventListener("pageshow", event => { if (event.persisted) sync(); });
    apply(lang);
})();
