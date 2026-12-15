"use strict";

const catalogText = (() => {
    const picker = document.getElementById("catalog-language");
    const key = "baliride.language";
    picker.value = localStorage.getItem(key) === "en" ? "en" : "id";
    picker.addEventListener("change", () => {
        localStorage.setItem(key, picker.value);
        location.reload();
    });
    if (picker.value === "id") return text => text;

    document.documentElement.lang = "en";
    const labels = new Map(Object.entries({
        "Portal Pembeli • Sewa Motor Bali": "Customer portal • Bali motorcycle rentals",
        "Katalog Motor": "Motorcycles", "Pemesanan Saya": "My bookings",
        "Profil Saya": "My profile", "Keluar": "Sign out", "Cari": "Search",
        "Filter Unit": "Filters", "Kategori": "Category", "Semua Kategori": "All categories",
        "Transmisi": "Transmission", "Semua Transmisi": "All transmissions",
        "Automatic (Matic)": "Automatic", "Tarif per Hari": "Daily rate",
        "Semua Tarif": "Any maximum", "Status Ketersediaan": "Availability",
        "Semua Status": "All statuses", "Tersedia": "Available", "Disewa": "Rented",
        "Perawatan": "Maintenance", "Hanya yang tersedia": "Available only",
        "Sembunyikan Filter": "Hide filters", "Tampilkan Filter": "Show filters",
        "Katalog & Pencarian Armada Motor": "Find a motorcycle",
        "Memuat daftar motor...": "Loading motorcycles...", "Atur": "Sort",
        "Unggulan & Siap Sewa": "Featured & available",
        "Harga: Termurah ke Termahal": "Price: low to high",
        "Harga: Termahal ke Termurah": "Price: high to low",
        "Kapasitas CC Terbesar": "Largest engine", "Tahun Terbaru": "Newest first",
        "Memuat katalog motor...": "Loading catalog...", "Deskripsi Motor": "Description",
        "Spesifikasi & Kelengkapan": "Specifications & equipment",
        "Jadwal Sudah Terpesan": "Booked dates", "Tutup": "Close",
        "Sewa Motor Ini": "Rent this motorcycle", "Kapasitas Mesin": "Engine size",
        "Jadwal Terpesan": "Booked dates", "Spesifikasi Motor": "Specifications",
        "Persyaratan Sewa": "Rental requirements",
        "Siapkan KTP dan SIM C. Pilih lokasi pengambilan dan jadwal yang tersedia selama 1-60 hari. Biaya sewa dihitung dari tarif harian dikali durasi.":
            "Have your ID (KTP) and motorcycle licence (SIM C) ready. Choose a pickup location and available dates for 1-60 days. The total is the daily rate multiplied by the number of days.",
        "Merek": "Brand", "Nama Unit": "Model", "Plat Nomor": "Licence plate",
        "Tahun": "Year", "Tahun Rilis": "Model year", "Kelengkapan / Spek": "Equipment / specs",
        "Status Unit": "Availability", "Plat ": "Plate ", " • Tahun ": " • Year ",
        "Tahun ": "Year ", " s/d ": " to ", "per hari": "per day", "/ hari": "/ day",
        "Baca selengkapnya": "Read more", "Detail & Jadwal": "Details & dates",
        "Dalam Perawatan": "Under maintenance", "Sedang Perawatan": "Under maintenance",
        "Belum ada foto": "No photo yet", "Foto armada belum tersedia": "No photos yet",
        "Belum ada jadwal terpesan (siap disewa).": "No bookings yet.",
        "Belum ada jadwal terpesan aktif — bebas dipesan.": "No active bookings.",
        "Menunggu": "Pending", "Dikonfirmasi": "Confirmed", "Berjalan": "In progress",
        " unit ditemukan (": " results (", " tersedia)": " available)",
        'Pencarian untuk "': 'Search results for "',
        "Tidak ada motor yang sesuai dengan pencarian atau filter Anda.": "No motorcycles match your search or filters."
    }));
    const translate = text => labels.get(text) ?? text;
    document.title = document.getElementById("filter-search") ? "Find a motorcycle | BaliRide" : "Motorcycle details | BaliRide";
    const search = document.getElementById("filter-search");
    if (search) search.placeholder = "Search by brand, model, category or licence plate";
    // Only translate static labels. Preserve option values and customer-provided data.
    for (const node of document.querySelectorAll("span, button, a, option, h1, h2, h3, dt, p, strong, .brand-sub, .empty-state")) {
        if (node.childElementCount || node.closest(".buyer-name")) continue;
        const text = node.textContent.trim();
        if (labels.has(text)) node.textContent = translate(text);
        if (text.startsWith("Maks. Rp")) node.textContent = text.replace("Maks.", "Max.").replace("hari", "day");
        if (text.startsWith("Memuat")) node.textContent = "Loading...";
    }
    return translate;
})();
