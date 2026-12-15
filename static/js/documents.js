"use strict";
(() => {
    for (const card of document.querySelectorAll("details.doc-card")) {
        card.addEventListener("toggle", () => {
            if (card.open) {
                card.querySelectorAll("img[data-src]").forEach(img => {
                    img.src = img.dataset.src;
                    delete img.dataset.src;
                });
            }
        });
        if (location.hash === "#" + card.id) {
            card.open = true;
            card.scrollIntoView();
        }
    }
    const upload = document.getElementById("doc-upload");
    if (upload) {
        const fields = upload.elements;
        function adapt() {
            const local = fields.kind.value === "local";
            document.getElementById("identity-label").textContent = local ? "Foto KTP" : "Foto ID luar negeri";
            document.getElementById("licence-label").textContent =
                fields.licence.value === "SIM C" ? "Foto SIM C" : "Foto SIM internasional";
            for (const id of ["doc-local", "doc-foreign"]) {
                const section = document.getElementById(id);
                section.hidden = (id === "doc-local") !== local;
                section.querySelectorAll("input, textarea").forEach(field => {
                    field.disabled = section.hidden;
                    field.required = !section.hidden;
                });
            }
        }
        fields.kind.onchange = fields.licence.onchange = adapt;
        adapt();
    }
    async function debugDocuments(kind) {
        const body = new FormData();
        const files = {identity_photo: "ktp.webp", licence_photo: "sim-c.webp"};
        body.set("kind", kind);
        body.set("licence", kind === "local" ? "SIM C" : "Internasional");
        if (kind === "local") {
            body.set("address", "Jl. Diponegoro No. 15, Denpasar, Bali");
        } else {
            files.passport = "passport.webp";
            files.boarding = "boarding-pass.webp";
        }
        await Promise.all(Object.entries(files).map(async ([field, name]) => {
            const response = await fetch("/static/debug-documents/" + name);
            if (!response.ok) throw Error("Gagal memuat dokumen simulasi " + name);
            body.set(field, await response.blob(), name);
        }));
        return body;
    }
    document.querySelectorAll(".doc-form").forEach(form => {
        const resetButton = form.querySelector("[data-reset]");
        form.querySelectorAll("[data-reset], [data-kind]").forEach(button => {
            button.onclick = submitDocument;
        });
        form.onsubmit = submitDocument;
        async function submitDocument(event) {
            event.preventDefault();
            const {reset, kind} = event.currentTarget.dataset;
            if (kind && resetButton && !window.confirm("Ganti seluruh pengajuan saat ini dengan dokumen simulasi dan ajukan ulang untuk validasi?")) return;
            if (reset && !window.confirm("Hapus seluruh data dan berkas pengajuan ini? Status akan kembali ke Belum diajukan. Anda harus mengunggah ulang semua dokumen untuk verifikasi.")) return;
            const alert = form.querySelector("[role=alert]");
            alert.hidden = true;
            const buttons = form.querySelectorAll("button");
            buttons.forEach(b => b.disabled = true);
            try {
                const options = {method: "POST"};
                if (upload && !reset) {
                    options.body = kind ? await debugDocuments(kind) : new FormData(form);
                    for (const file of options.body.values()) {
                        if (file instanceof File && file.size > 5242880) throw Error("Ukuran tiap foto maksimal 5 MB.");
                    }
                } else if (!upload) {
                    options.headers = {"Content-Type": "application/json"};
                    options.body = JSON.stringify({status: event.submitter.value, note: form.elements.note.value});
                }
                const response = await fetch(reset || form.action, options);
                if (!response.ok) {
                    const data = await response.json();
                    throw Error(data.error?.message || "Periksa kembali data yang dikirim.");
                }
                if (reset || kind) form.reset();
                location.reload();
            } catch (err) {
                alert.hidden = false;
                alert.textContent = err.message;
                buttons.forEach(b => b.disabled = false);
            }
        };
    });
})();
