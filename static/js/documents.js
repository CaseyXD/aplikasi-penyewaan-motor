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
        upload.querySelectorAll("[data-kind]").forEach(button => {
            button.onclick = () => {
                fields.kind.value = button.dataset.kind;
                fields.licence.value = button.dataset.kind === "local" ? "SIM C" : "Internasional";
                adapt();
            };
        });
        adapt();
    }
    document.querySelectorAll(".doc-form").forEach(form => {
        form.onsubmit = async event => {
            event.preventDefault();
            const alert = form.querySelector("[role=alert]");
            alert.hidden = true;
            const buttons = form.querySelectorAll("button");
            buttons.forEach(b => b.disabled = true);
            try {
                const options = {method: "POST"};
                if (upload) {
                    options.body = new FormData(form);
                    for (const file of options.body.values()) {
                        if (file instanceof File && file.size > 5242880) throw Error("Ukuran tiap foto maksimal 5 MB.");
                    }
                } else {
                    options.headers = {"Content-Type": "application/json"};
                    options.body = JSON.stringify({status: event.submitter.value, note: form.elements.note.value});
                }
                const response = await fetch(form.action, options);
                if (!response.ok) {
                    const data = await response.json();
                    throw Error(data.error?.message || "Periksa kembali data yang dikirim.");
                }
                location.reload();
            } catch (err) {
                alert.hidden = false;
                alert.textContent = err.message;
                buttons.forEach(b => b.disabled = false);
            }
        };
    });
})();
