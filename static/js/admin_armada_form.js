"use strict";

(function () {
    const idrFormatter = new Intl.NumberFormat("id-ID", {
        style: "currency",
        currency: "IDR",
        maximumFractionDigits: 0,
    });

    const el = {
        form: document.getElementById("armada-form"),
        fileInput: document.getElementById("motor-images-input"),
        previewGrid: document.getElementById("upload-preview-grid"),
        imgCounter: document.getElementById("img-counter"),
        model: document.getElementById("motor-model"),
        category: document.getElementById("motor-category"),
        brand: document.getElementById("motor-brand"),
        plate: document.getElementById("motor-plate"),
        price: document.getElementById("motor-price"),
        status: document.getElementById("motor-status"),
        description: document.getElementById("motor-description"),
        english: document.getElementById("motor-description-en"),
        wordCounter: document.getElementById("word-counter"),
        year: document.getElementById("motor-year"),
        cc: document.getElementById("motor-cc"),
        transmission: document.getElementById("motor-transmission"),
        specs: document.getElementById("motor-specs"),
        saveBtn: document.getElementById("save-motor-btn"),
        feedback: document.getElementById("form-feedback"),
        feedbackText: document.getElementById("form-feedback-text"),
        feedbackClose: document.getElementById("form-feedback-close"),
        previewImageBox: document.getElementById("preview-image-box"),
        previewPrice: document.getElementById("preview-price"),
        previewTitle: document.getElementById("preview-title"),
        previewStatus: document.getElementById("preview-status"),
        previewCategory: document.getElementById("preview-category"),
        previewSpecs: document.getElementById("preview-specs"),
        previewDesc: document.getElementById("preview-desc"),
    };

    const mode = el.form.dataset.mode || "create";
    const motorId = el.form.dataset.motorId || "";
    const MAX_IMAGES = Number(el.form.dataset.maxImages || 9);
    const MAX_WORDS = Number(el.form.dataset.maxWords || 500);

    let existingImages = []; // [{id, image_url}]
    let newFiles = [];       // [{file, objectUrl}]

    function countWords(text) {
        const cleaned = text.trim();
        if (!cleaned) return 0;
        return cleaned.split(/\s+/).filter(Boolean).length;
    }

    function showBanner(msg, isError) {
        if (!msg) {
            el.feedback.classList.add("hidden");
            el.feedbackText.textContent = "";
            return;
        }
        el.feedbackText.textContent = msg;
        el.feedback.classList.toggle("banner-error", Boolean(isError));
        el.feedback.classList.remove("hidden");
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    function updatePreview() {
        const name = el.model.value.trim();
        const brand = el.brand.value.trim();
        el.previewTitle.translate = !brand && !name;
        el.previewTitle.textContent = (brand ? brand + " " : "") + (name || "Nama Armada");

        const rate = Number(el.price.value || 0);
        el.previewPrice.textContent = idrFormatter.format(rate > 0 ? rate : 0) + " / hari";

        const st = el.status.value || "Tersedia";
        el.previewStatus.textContent = st;
        el.previewStatus.className = "pill pill-" + st;

        const catOpt = el.category.options[el.category.selectedIndex];
        el.previewCategory.textContent = catOpt ? catOpt.textContent : "-";

        const specParts = [];
        if (el.year.value) specParts.push("Tahun " + el.year.value);
        if (el.cc.value) specParts.push(el.cc.value + " cc");
        if (el.transmission.value) specParts.push(el.transmission.value);
        if (el.specs.value.trim()) specParts.push(el.specs.value.trim());
        el.previewSpecs.textContent = specParts.length ? specParts.join(" • ") : "Opsional";

        const desc = el.description.value.trim();
        el.previewDesc.translate = !desc;
        el.previewDesc.textContent = desc || "Deskripsi akan tampil di sini...";

        const wc = countWords(el.description.value);
        document.getElementById("word-counter-en").textContent = countWords(el.english.value) + "/" + MAX_WORDS + " kata";
        el.wordCounter.textContent = wc + "/" + MAX_WORDS + " kata";
        el.wordCounter.classList.toggle("word-over", wc > MAX_WORDS);

        // Cover preview image
        el.previewImageBox.replaceChildren();
        const coverSrc = existingImages.length
            ? existingImages[0].image_url
            : (newFiles.length ? newFiles[0].objectUrl : "");
        if (coverSrc) {
            const img = document.createElement("img");
            img.src = coverSrc;
            img.alt = name || "Cover armada";
            el.previewImageBox.appendChild(img);
        } else {
            const span = document.createElement("span");
            span.textContent = "Belum ada foto";
            el.previewImageBox.appendChild(span);
        }
    }

    function renderImageGrid() {
        el.previewGrid.replaceChildren();
        const total = existingImages.length + newFiles.length;
        el.imgCounter.textContent = String(total);

        existingImages.forEach((imgObj, idx) => {
            const tile = document.createElement("div");
            tile.className = "upload-tile";
            const img = document.createElement("img");
            img.src = imgObj.image_url;
            img.alt = "Foto armada";
            tile.appendChild(img);

            if (idx === 0) {
                const coverTag = document.createElement("span");
                coverTag.className = "cover-tag";
                coverTag.textContent = "Cover";
                tile.appendChild(coverTag);
            }

            const rm = document.createElement("button");
            rm.type = "button";
            rm.className = "tile-remove";
            rm.textContent = "×";
            rm.title = "Hapus gambar";
            rm.addEventListener("click", async () => {
                try {
                    const res = await fetch(
                        "/api/v1/admin/motors/" + encodeURIComponent(motorId) + "/images/" + encodeURIComponent(String(imgObj.id)),
                        { method: "DELETE", headers: { Accept: "application/json" } }
                    );
                    if (!res.ok) {
                        const body = await res.json();
                        throw new Error((body.error && body.error.message) || "Gagal menghapus gambar.");
                    }
                    existingImages = existingImages.filter((x) => x.id !== imgObj.id);
                    renderImageGrid();
                    updatePreview();
                } catch (err) {
                    showBanner(err.message, true);
                }
            });
            tile.appendChild(rm);
            el.previewGrid.appendChild(tile);
        });

        newFiles.forEach((item, idx) => {
            const tile = document.createElement("div");
            tile.className = "upload-tile";
            const img = document.createElement("img");
            img.src = item.objectUrl;
            img.alt = item.file.name;
            tile.appendChild(img);

            if (existingImages.length === 0 && idx === 0) {
                const coverTag = document.createElement("span");
                coverTag.className = "cover-tag";
                coverTag.textContent = "Cover";
                tile.appendChild(coverTag);
            }

            const rm = document.createElement("button");
            rm.type = "button";
            rm.className = "tile-remove";
            rm.textContent = "×";
            rm.title = "Batalkan gambar";
            rm.addEventListener("click", () => {
                URL.revokeObjectURL(item.objectUrl);
                newFiles.splice(idx, 1);
                renderImageGrid();
                updatePreview();
            });
            tile.appendChild(rm);
            el.previewGrid.appendChild(tile);
        });
    }

    el.fileInput.addEventListener("change", () => {
        const picked = Array.from(el.fileInput.files || []);
        el.fileInput.value = "";
        if (!picked.length) return;

        const remaining = MAX_IMAGES - (existingImages.length + newFiles.length);
        if (remaining <= 0) {
            showBanner("Maksimal " + MAX_IMAGES + " gambar per armada.", true);
            return;
        }
        if (picked.length > remaining) {
            showBanner("Hanya " + remaining + " gambar pertama yang ditambahkan (maks. " + MAX_IMAGES + " foto).", true);
        }

        picked.slice(0, remaining).forEach((file) => {
            newFiles.push({ file, objectUrl: URL.createObjectURL(file) });
        });
        renderImageGrid();
        updatePreview();
    });

    async function loadCategories() {
        const res = await fetch("/api/v1/admin/motor-categories", {
            headers: { Accept: "application/json" },
        });
        if (!res.ok) return;
        const list = await res.json();
        el.category.replaceChildren();
        list.forEach((cat) => {
            const opt = document.createElement("option");
            opt.value = String(cat.id);
            opt.textContent = cat.name;
            el.category.appendChild(opt);
        });
    }

    async function loadExistingMotor() {
        if (mode !== "edit" || !motorId) return;
        const res = await fetch("/api/v1/admin/motors/" + encodeURIComponent(motorId), {
            headers: { Accept: "application/json" },
        });
        const body = await res.json();
        if (!res.ok) {
            showBanner((body.error && body.error.message) || "Gagal memuat data armada.", true);
            return;
        }

        el.model.value = body.model || "";
        el.brand.value = body.brand && body.brand !== "-" ? body.brand : "";
        el.plate.value = body.plate_number || "";
        el.category.value = String(body.category_id);
        el.price.value = String(body.daily_rate || "");
        el.status.value = body.status || "Tersedia";
        el.description.value = body.description || "";
        el.english.value = body.description_en || "";
        el.year.value = body.year || "";
        el.cc.value = body.cc || "";
        el.transmission.value = body.transmission || "Automatic";
        el.specs.value = body.specs_summary || "";
        existingImages = body.images || [];
        renderImageGrid();
        updatePreview();
    }

    el.form.addEventListener("submit", async (e) => {
        e.preventDefault();
        showBanner("", false);

        const wc = countWords(el.description.value);
        if (!el.model.value.trim()) {
            showBanner("Nama armada wajib diisi.", true);
            return;
        }
        if (Number(el.price.value || 0) <= 0) {
            showBanner("Harga sewa per hari harus lebih dari 0.", true);
            return;
        }
        if (!el.description.value.trim()) {
            showBanner("Deskripsi armada wajib diisi.", true);
            return;
        }
        if (wc > MAX_WORDS) {
            showBanner("Deskripsi maksimal " + MAX_WORDS + " kata (saat ini " + wc + " kata).", true);
            return;
        }

        const fd = new FormData();
        fd.append("model", el.model.value.trim());
        fd.append("daily_rate", String(Number(el.price.value)));
        fd.append("status", el.status.value);
        fd.append("description", el.description.value.trim());
        fd.append("description_en", el.english.value.trim());
        fd.append("brand", el.brand.value.trim());
        fd.append("plate_number", el.plate.value.trim());
        if (el.category.value) fd.append("category_id", el.category.value);
        if (el.year.value) fd.append("year", el.year.value);
        if (el.cc.value) fd.append("cc", el.cc.value);
        fd.append("transmission", el.transmission.value);
        fd.append("specs_summary", el.specs.value.trim());
        newFiles.forEach((item) => fd.append("images", item.file));

        const url = mode === "edit"
            ? "/api/v1/admin/motors/" + encodeURIComponent(motorId)
            : "/api/v1/admin/motors";
        const method = mode === "edit" ? "PUT" : "POST";

        el.saveBtn.disabled = true;
        try {
            const res = await fetch(url, {
                method,
                headers: { Accept: "application/json" },
                body: fd,
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal menyimpan armada.");
            }
            window.location.href = "/admin/armada";
        } catch (err) {
            showBanner(err.message, true);
            el.saveBtn.disabled = false;
        }
    });

    [el.model, el.brand, el.price, el.status, el.category, el.description, el.english, el.year, el.cc, el.transmission, el.specs]
        .forEach((input) => {
            input.addEventListener("input", updatePreview);
            input.addEventListener("change", updatePreview);
        });

    el.feedbackClose.addEventListener("click", () => showBanner("", false));

    (async () => {
        await loadCategories();
        await loadExistingMotor();
        renderImageGrid();
        updatePreview();
    })();
})();
