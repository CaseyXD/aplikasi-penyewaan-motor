"use strict";
(() => {
    const upload = document.getElementById("doc-upload");
    const example = document.getElementById("identity-example");
    if (upload) {
        const fields = upload.elements;
        const dialog = document.getElementById("camera-dialog");
        const video = document.getElementById("camera-video");
        const status = document.getElementById("camera-status");
        const snap = document.getElementById("camera-snap");
        const flip = document.getElementById("camera-switch");
        let target, facing, stream;
        let attempt = 0;

        function showPreview(input) {
            const selfie = input === fields.identity_photo;
            const preview = document.getElementById(selfie ? "identity-preview" : input.name + "-preview");
            const file = input.files[0];
            if (preview.src) URL.revokeObjectURL(preview.src);
            preview.removeAttribute("src");
            preview.hidden = !file || file.size > 5242880;
            if (selfie) example.hidden = !preview.hidden;
            if (!preview.hidden) preview.src = URL.createObjectURL(file);
        }

        function stopCamera() {
            attempt++;
            stream?.getTracks().forEach(track => track.stop());
            stream = null;
            video.srcObject = null;
            snap.disabled = flip.disabled = true;
        }

        function closeCamera() {
            stopCamera();
            if (dialog.open) dialog.close();
        }

        async function startCamera() {
            stopCamera();
            const current = attempt;
            status.textContent = "Izinkan akses kamera di browser.";
            if (!window.isSecureContext) {
                status.textContent = "Buka halaman melalui HTTPS atau localhost untuk memakai kamera.";
                return;
            }
            try {
                const media = await navigator.mediaDevices.getUserMedia({
                    audio: false,
                    video: {facingMode: {ideal: facing}, width: {ideal: 1920}, height: {ideal: 1080}},
                });
                // The permission prompt may resolve after closing the dialog or leaving the page.
                if (current !== attempt) {
                    media.getTracks().forEach(track => track.stop());
                    return;
                }
                stream = media;
                const track = media.getVideoTracks()[0];
                track.onended = () => {
                    if (current === attempt) closeCamera();
                };
                video.srcObject = media;
                await video.play();
                if (current !== attempt) return;
                status.textContent = "";
                snap.disabled = false;
                flip.disabled = false;
                if (!navigator.mediaDevices.enumerateDevices) return;
                const devices = await navigator.mediaDevices.enumerateDevices().catch(() => []);
                if (current === attempt && devices.filter(d => d.kind === "videoinput").length === 1) {
                    flip.hidden = true;
                }
            } catch (err) {
                if (current !== attempt) return;
                stopCamera();
                status.textContent = err.name === "NotAllowedError"
                    ? "Izin kamera ditolak. Aktifkan izin kamera atau pilih berkas foto."
                    : "Kamera tidak tersedia. Tutup aplikasi kamera lain atau pilih berkas foto.";
            }
        }

        for (const button of upload.querySelectorAll("[data-photo]")) {
            const input = fields[button.dataset.photo];
            input.onchange = () => showPreview(input);
            button.onclick = () => {
                target = input;
                facing = target === fields.identity_photo ? "user" : "environment";
                if (!dialog.showModal || !window.DataTransfer || (isSecureContext && !navigator.mediaDevices?.getUserMedia)) {
                    // Older mobile browsers may only support capture via the native file picker.
                    target.setAttribute("capture", facing);
                    target.click();
                    target.removeAttribute("capture");
                    return;
                }
                document.getElementById("camera-title").textContent = target.labels[0].textContent;
                flip.hidden = false;
                dialog.showModal();
                startCamera();
            };
        }
        flip.onclick = () => {
            facing = facing === "user" ? "environment" : "user";
            startCamera();
        };
        snap.onclick = async () => {
            const current = attempt;
            snap.disabled = flip.disabled = true;
            try {
                const canvas = document.createElement("canvas");
                const scale = Math.min(1, 1920 / Math.max(video.videoWidth, video.videoHeight));
                canvas.width = Math.round(video.videoWidth * scale);
                canvas.height = Math.round(video.videoHeight * scale);
                canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
                const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.9));
                if (current !== attempt) return;
                if (!blob || blob.size > 5242880) throw Error();
                const transfer = new DataTransfer();
                transfer.items.add(new File([blob], target.name + ".jpg", {type: "image/jpeg"}));
                target.files = transfer.files;
                showPreview(target);
                closeCamera();
            } catch {
                if (current !== attempt) return;
                status.textContent = "Foto belum tersimpan. Coba lagi atau pilih berkas foto.";
                snap.disabled = flip.disabled = false;
            }
        };
        document.getElementById("camera-close").onclick = closeCamera;
        dialog.oncancel = closeCamera;
        window.addEventListener("pagehide", closeCamera);
        document.addEventListener("visibilitychange", () => {
            if (document.hidden) closeCamera();
        });

        function adapt() {
            const local = fields.kind.value === "local";
            document.getElementById("identity-label").textContent = local ? "Foto diri memegang KTP" : "Foto diri memegang ID luar negeri";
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
        fields.kind.onchange = () => {
            fields.identity_photo.value = "";
            showPreview(fields.identity_photo);
            adapt();
        };
        fields.licence.onchange = adapt;
        adapt();
    }
    async function debugDocuments(kind) {
        const body = new FormData();
        // Reuse the pose illustration without accepting SVG uploads from customers.
        await example.decode();
        const canvas = document.createElement("canvas");
        canvas.width = example.naturalWidth;
        canvas.height = example.naturalHeight;
        canvas.getContext("2d").drawImage(example, 0, 0);
        const photo = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
        body.set("identity_photo", photo, "holding-id.png");
        const files = {licence_photo: "sim-c.webp"};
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
                if (!reset) {
                    options.body = kind ? await debugDocuments(kind) : new FormData(form);
                    for (const file of options.body.values()) {
                        if (file instanceof File && file.size > 5242880) throw Error("Ukuran tiap foto maksimal 5 MB.");
                    }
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
