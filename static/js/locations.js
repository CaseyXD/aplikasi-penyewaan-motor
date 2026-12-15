"use strict";
(() => {
    const byId = id => document.getElementById(id);
    function mapAt(element, point, title, zoom, onPick) {
        const map = L.map(element, {scrollWheelZoom: false, attributionControl: true}).setView(point, zoom);
        map.attributionControl.setPrefix(false);
        const observer = new ResizeObserver(() => map.invalidateSize({animate:false}));
        observer.observe(element);
        map.once("unload", () => observer.disconnect());
        const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>'
        });
        const note = document.createElement("span");
        note.className = "map-offline";
        note.hidden = true;
        note.textContent = "Peta tidak termuat. Periksa koneksi internet.";
        element.appendChild(note);
        tiles.on("load", () => { note.hidden = !!element.querySelector(".leaflet-tile-loaded"); });
        tiles.on("tileerror", () => { note.hidden = !!element.querySelector(".leaflet-tile-loaded"); });
        tiles.addTo(map);
        const marker = L.marker(point, {
            title, alt: title, draggable: Boolean(onPick),
            icon: L.divIcon({className: "hub-marker", iconSize: [28, 28], iconAnchor: [14, 30]})
        }).addTo(map);
        if (onPick) {
            map.on("click", e => { marker.setLatLng(e.latlng); onPick(e.latlng); });
            marker.on("dragend", () => onPick(marker.getLatLng()));
        }
        return {
            center(coords) {
                marker.setLatLng(coords);
                map.invalidateSize().setView(coords, zoom, {animate: false});
            }
        };
    }
    window.setupLocation = (form, mapId) => {
        const lat = form.elements.latitude;
        const lng = form.elements.longitude;
        const coords = () => [lat.valueAsNumber, lng.valueAsNumber];
        let instance;
        function sync() {
            if (!lat.checkValidity() || !lng.checkValidity()) return;
            if (instance) instance.center(coords());
            else instance = mapAt(byId(mapId), coords(), "Geser pin lokasi", 14, point => {
                lat.value = point.lat.toFixed(6);
                lng.value = point.wrap().lng.toFixed(6);
            });
        }
        lat.onchange = lng.onchange = sync;
        sync();
        return sync;
    };
    window.showPickup = booking => {
        const point = [booking.pickup_latitude, booking.pickup_longitude];
        const name = booking.pickup_location;
        const status = byId("pickup-status");
        const expand = byId("expand-map");
        const external = byId("open-osm");
        byId("pickup-preview").hidden = false;
        byId("pickup-title").textContent = name;
        if (!point.every(Number.isFinite)) {
            expand.hidden = external.hidden = byId("pickup-map").hidden = true;
            status.textContent = "Pin belum tersedia. Hubungi admin untuk titik temu.";
            return;
        }
        const zoom = booking.pickup_confirmed ? 17 : 14;
        status.textContent = booking.pickup_confirmed ? "Titik pengambilan dari pengelola" :
            "Perkiraan area. Konfirmasi titik temu dengan admin.";
        external.href = "https://www.openstreetmap.org/?mlat=" + point[0] + "&mlon=" + point[1] +
            "#map=" + zoom + "/" + point.join("/");
        const dialog = byId("map-dialog");
        byId("map-title").textContent = name;
        byId("map-address").textContent = booking.pickup_address + " · " + status.textContent;
        let full;
        expand.onclick = () => {
            dialog.showModal();
            if (full) full.center(point);
            else full = mapAt(byId("full-map"), point, name, zoom);
        };
        byId("close-map").onclick = () => dialog.close();
        mapAt(byId("pickup-map"), point, name, zoom);
    };
})();
