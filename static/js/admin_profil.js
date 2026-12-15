"use strict";
(() => {
    const office = document.getElementById("admin-info");
    const hub = document.getElementById("hub-info");
    const choice = document.getElementById("hub-choice");
    window.setupLocation(office, "office-map");
    const updatePin = window.setupLocation(hub, "hub-map");
    function selectHub() {
        const option = choice.selectedOptions[0];
        if (!option) { hub.hidden = true; return; }
        const point = option.dataset;
        hub.elements.address.value = point.address;
        hub.elements.latitude.value = point.lat || "-8.65";
        hub.elements.longitude.value = point.lng || "115.2167";
        hub.querySelector("[role=status]").textContent = "";
        document.getElementById("hub-hint").textContent = point.confirmed === "1" ?
            "Pin sudah ditetapkan pengelola." : "Pin masih perkiraan. Pastikan titik temu tepat sebelum menyimpan.";
        updatePin();
    }
    choice.onchange = selectHub;
    selectHub();
    for (const form of [office, hub]) {
        form.onsubmit = async e => {
            e.preventDefault();
            const payload = Object.fromEntries(new FormData(form));
            const msg = form.querySelector("[role=status]");
            const button = form.querySelector("[type=submit]");
            const url = form === office ? "/api/v1/admin/profile" : "/api/v1/admin/pickup-points/" + choice.value;
            button.disabled = choice.disabled = true;
            msg.textContent = "Menyimpan…";
            try {
                const response = await fetch(url, {method:"PUT", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
                const data = await response.json();
                if (!response.ok) throw Error(data.error?.message || "Periksa isian profil.");
                if (form === office) {
                    document.getElementById("desk-name").textContent = payload.name.trim();
                    document.querySelectorAll("[data-avatar], #big-avatar").forEach(slot => {
                        if (!slot.querySelector("img")) slot.textContent = payload.name.trim().slice(0, 2).toUpperCase();
                    });
                } else {
                    Object.assign(choice.selectedOptions[0].dataset, {
                        address: payload.address.trim(), lat: payload.latitude, lng: payload.longitude, confirmed: "1"
                    });
                    document.getElementById("hub-hint").textContent = "Pin sudah ditetapkan pengelola.";
                }
                msg.textContent = data.message;
            } catch (err) { msg.textContent = err.message; }
            finally { button.disabled = choice.disabled = false; }
        };
    }
})();
