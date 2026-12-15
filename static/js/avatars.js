"use strict";
(() => {
    const editor = document.getElementById("portrait-editor");
    const slots = document.querySelectorAll(".buyer-avatar,.portal-user-avatar,#big-avatar,[data-avatar]");
    const initials = name => (name || "BR").slice(0, 2).toUpperCase();
    function paint(slot, name, src) {
        if (!slot) return;
        slot.textContent = initials(name);
        if (!src) return;
        const img = document.createElement("img");
        img.alt = "";
        img.className = "portrait-image";
        img.src = src;
        img.onerror = () => { if (img.parentNode === slot) slot.textContent = initials(name); };
        slot.replaceChildren(img);
    }
    function src(id, version) {
        return version && id ? "/api/v1/avatars/" + id + "?v=" + encodeURIComponent(version) : "";
    }
    window.chatPortrait = (id, version, name) => {
        const slot = document.createElement("i");
        slot.className = "chat-portrait";
        slot.title = name || "";
        paint(slot, name, src(id, version));
        return slot;
    };
    if (!slots.length) return;
    const status = document.getElementById("portrait-status");
    async function init() {
        const res = await fetch("/api/v1/identity");
        if (!res.ok) throw Error("Profil tidak tersedia.");
        const user = await res.json();
        let preview;
        const file = editor?.elements.image;
        const save = editor?.querySelector("[type=submit]");
        const remove = document.getElementById("remove-portrait");
        const cancel = document.getElementById("undo-portrait");
        function reset() {
            if (preview) URL.revokeObjectURL(preview);
            preview = null;
            slots.forEach(slot => paint(slot, user.name, src(user.id, user.avatar)));
            if (editor) {
                editor.reset();
                save.disabled = true;
                cancel.hidden = true;
                remove.hidden = !user.avatar;
                document.getElementById("share-info").hidden = true;
            }
        }
        reset();
        if (!editor) return;
        document.getElementById("share-portrait").hidden = !user.can_share;
        editor.elements.share.onchange = event => {
            document.getElementById("share-info").hidden = !event.target.checked;
        };
        file.onchange = () => {
            const chosen = file.files[0];
            status.textContent = "";
            if (!chosen || chosen.size > 5242880 || !["image/jpeg", "image/webp", "image/png"].includes(chosen.type)) {
                reset();
                status.textContent = "Pilih foto JPG, PNG atau WebP hingga 5 MB.";
                return;
            }
            if (preview) URL.revokeObjectURL(preview);
            preview = URL.createObjectURL(chosen);
            paint(document.getElementById("big-avatar"), user.name, preview);
            save.disabled = false;
            cancel.hidden = false;
            remove.hidden = true;
        };
        cancel.onclick = () => { reset(); status.textContent = ""; };
        async function change(deleting) {
            const options = deleting ? {method: "DELETE"} : {method: "POST", body: new FormData(editor)};
            file.disabled = save.disabled = remove.disabled = cancel.disabled = true;
            try {
                const result = await fetch("/api/v1/avatars", options);
                const body = await result.json();
                if (!result.ok) throw Error(body.error?.message || "Foto gagal disimpan.");
                user.avatar = body.avatar;
                reset();
                status.textContent = deleting ? "Foto lokal dihapus. Salinan Git tidak berubah." :
                    body.shared ? "Tersimpan. Sertakan app/demo_photos saat commit dan push." : "Foto profil tersimpan.";
                document.dispatchEvent(new Event("portrait-updated"));
            } catch (err) {
                status.textContent = err.message;
                save.disabled = !preview;
            } finally {
                file.disabled = cancel.disabled = remove.disabled = false;
            }
        }
        editor.onsubmit = event => { event.preventDefault(); change(false); };
        remove.onclick = () => change(true);
    }
    init().catch(err => { if (status) status.textContent = err.message; });
})();
