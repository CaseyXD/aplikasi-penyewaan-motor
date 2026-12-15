"use strict";
(() => {
    const el = key => document.getElementById("ride-" + key);
    const panel = el("panel");
    const admin = panel.dataset.admin === "1";
    const api = "/api/v1/portal";
    const log = el("log");
    const drafts = new Map();
    let data = {threads: [], notices: [], messages: [], unread: 0};
    let view = "", customer = null, revision = 0, messages = [];
    let timer, lastShown = "", trigger;
    const node = (tag, text, cls) => {
        const n = document.createElement(tag);
        if (text !== undefined) n.textContent = text;
        if (cls) n.className = cls;
        return n;
    };
    const stamp = value => new Date(value.replace(" ", "T") + "Z").toLocaleString("id-ID", {
        timeZone: "Asia/Makassar", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"
    });
    function error(message) {
        el("error").hidden = !message;
        el("error").textContent = message || "";
    }
    async function request(path, body) {
        const res = await fetch(api + path, body ? {
            method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
        } : {});
        if (res.status === 401) {
            location.replace("/login");
            throw Error("Sesi berakhir.");
        }
        const result = await res.json();
        if (!res.ok) throw Error(result.error?.message || "Gagal terhubung ke portal.");
        return result;
    }
    function badge(key, count) {
        const tag = el(key).querySelector("small");
        tag.hidden = !count;
        tag.textContent = count > 99 ? "99+" : count;
        el(key).setAttribute("aria-label", (key === "chat" ? "Chat" : "Notifikasi") +
            (count ? ", " + count + " belum dibaca" : ""));
    }
    function row(title, text, time, unread, open) {
        const button = node("button", undefined, "ride-row");
        const copy = node("span");
        copy.append(node("b", title), node("span", text));
        if (time) copy.append(node("time", stamp(time) + " WITA"));
        button.append(copy);
        if (unread) button.append(node("small", unread));
        button.onclick = open;
        return button;
    }
    function verifiedIcon() {
        const icon = node("img", undefined, "chat-verified");
        icon.src = "/static/verified.svg";
        icon.alt = "Terverifikasi";
        return icon;
    }
    function peerInfo() {
        const peer = admin ? data.threads.find(t => t.customer === customer) : data.desk;
        el("peer").hidden = view !== "room" || !peer;
        const about = el("about");
        about.translate = false;
        about.hidden = true;
        if (view !== "room" || !peer) return;
        const tag = [peer.customer || peer.id, peer.avatar, peer.full_name].join(":");
        if (el("peer").dataset.tag !== tag) {
            el("peer").dataset.tag = tag;
            el("peer").replaceChildren(window.chatPortrait(peer.customer || peer.id, peer.avatar, peer.full_name));
        }
        el("title").translate = false;
        el("title").textContent = peer.full_name;
        if (peer.verified) el("title").append(verifiedIcon());
        if (!admin && (peer.bio || peer.hours)) {
            about.replaceChildren(node("span", peer.bio || ""), node("b", peer.hours || ""));
            about.hidden = false;
        }
    }
    function renderList() {
        const query = el("search").value.toLowerCase().trim();
        const rows = data.threads.filter(t => t.full_name.toLowerCase().includes(query)).map(t => {
            const item = row(t.full_name, t.body, t.created, t.unread, () => show("room", t.customer));
            const name = item.querySelector("b");
            if (t.verified) name.append(verifiedIcon());
            name.append(" · #" + t.customer);
            item.translate = false;
            item.prepend(window.chatPortrait(t.customer, t.avatar, t.full_name));
            return item;
        });
        el("threads").replaceChildren(...(rows.length ? rows : [node("p", "Tidak ada percakapan.")]));
    }
    function renderAlerts() {
        const rows = [];
        for (const item of data.notices) {
            rows.push(row(item.day ? "Pengingat sewa" : item.target.includes("dokumen") ? "Dokumen" : "Penyewaan",
                item.message, item.created, item.is_read ? "" : "•", () => location.assign(item.target)));
        }
        el("read").hidden = !data.unread;
        el("notices").replaceChildren(...(rows.length ? rows : [node("p", "Belum ada notifikasi.")]));
    }
    function query() {
        return "?chat=true" + (admin && customer ? "&customer=" + customer : "");
    }
    function renderLog(older = false) {
        const oldHeight = log.scrollHeight, oldTop = log.scrollTop;
        const atBottom = oldHeight - oldTop - log.clientHeight < 65;
        const rows = [];
        if (messages.length >= 50 && !log.dataset.first) {
            const more = node("button", "Pesan sebelumnya");
            more.onclick = async () => {
                const id = customer, first = messages[0].id;
                more.disabled = true;
                try {
                    const page = await request(query() + "&before=" + first);
                    if (view !== "room" || customer !== id || messages[0]?.id !== first) return;
                    if (page.messages.length < 50) log.dataset.first = "1";
                    messages.unshift(...page.messages);
                    renderLog(true);
                } catch (err) { error(err.message); more.disabled = false; }
            };
            rows.push(more);
        }
        for (const m of messages) {
            const bubble = node("div", m.body, Boolean(m.from_admin) === admin ? "mine" : "theirs");
            const verified = !m.from_admin && data.threads.find(t => t.customer === m.sender)?.verified;
            const time = node("time", stamp(m.created));
            if (verified) time.prepend(verifiedIcon());
            bubble.append(time);
            const line = node("section", undefined, "chat-line");
            line.translate = false;
            if (Boolean(m.from_admin) === admin) line.classList.add("outgoing");
            line.append(window.chatPortrait(m.sender, m.avatar, m.full_name), bubble);
            rows.push(line);
        }
        log.replaceChildren(...(rows.length ? rows : [node("p", "Kirim pesan pertama Anda ke admin BaliRide.")]));
        log.scrollTop = older ? oldTop + log.scrollHeight - oldHeight : atBottom ? log.scrollHeight : oldTop;
    }
    async function refresh() {
        clearTimeout(timer);
        const version = ++revision;
        try {
            const next = await request(view === "room" ? query() : "");
            if (version !== revision) return;
            if (data.account && next.account !== data.account) {
                location.reload();
                return;
            }
            const verificationChanged = data.document !== next.document ||
                data.threads.find(t => t.customer === customer)?.verified !==
                next.threads.find(t => t.customer === customer)?.verified;
            data = next;
            const doc = document.getElementById("account-document");
            if (doc && doc.dataset.status !== data.document) {
                doc.dataset.status = data.document;
                doc.textContent = data.document === "Valid"
                    ? "✓ Dokumen valid · Terverifikasi"
                    : "Dokumen Anda belum valid · " + data.document;
                doc.closest(".doc-valid-card")?.setAttribute("data-status", data.document);
                const warning = document.getElementById("booking-document-warning");
                if (warning) warning.hidden = data.document === "Valid";
            }
            panel.dataset.document = data.document;
            document.querySelectorAll(".order-document").forEach(line => {
                if (line.dataset.status !== data.document) {
                    line.dataset.status = data.document;
                    line.textContent = data.document;
                }
            });
            const unread = data.threads.reduce((sum, t) => sum + t.unread, 0);
            badge("bell", data.unread);
            badge("chat", unread);
            const signature = JSON.stringify([view, next]);
            if (signature !== lastShown) {
                lastShown = signature;
                if (view === "list") renderList();
                if (view === "alerts") renderAlerts();
                if (view === "room") {
                    const last = messages.at(-1)?.id || 0;
                    const fresh = next.messages.filter(m => m.id > last);
                    peerInfo();
                    const people = new Map(next.messages.map(m => [m.sender, m]));
                    let changed = verificationChanged;
                    for (const old of messages) {
                        const person = people.get(old.sender);
                        if (person && (old.avatar !== person.avatar || old.full_name !== person.full_name)) {
                            old.avatar = person.avatar;
                            old.full_name = person.full_name;
                            changed = true;
                        }
                    }
                    if (!last || fresh.length || changed) {
                        messages.push(...fresh);
                        renderLog();
                    }
                }
            }
            if (view === "room" && !document.hidden && messages.length &&
                data.threads.some(t => t.unread && (!admin || t.customer === customer))) {
                await request("/chat/read" + query() + "&through=" + messages.at(-1).id, {});
                if (version === revision) return refresh();
            }
        } catch (err) {
            if (version === revision) error(err.message);
        } finally {
            if (version === revision && !document.hidden)
                timer = setTimeout(refresh, view === "room" ? 3500 : 12000);
        }
    }
    function show(mode, id = null) {
        if (view === "room") drafts.set(customer, el("body").value);
        view = mode;
        customer = id;
        lastShown = "";
        error("");
        panel.hidden = !view;
        el("bell").setAttribute("aria-expanded", String(mode === "alerts"));
        el("chat").setAttribute("aria-expanded", String(mode === "room" || mode === "list"));
        for (const key of ["alerts", "list", "room"]) el(key).hidden = mode !== key;
        el("back").hidden = !admin || mode !== "room";
        el("title").translate = true;
        el("title").textContent = mode === "alerts" ? "Notifikasi" : mode === "list" ? "Chat pembeli" :
            admin ? data.threads.find(t => t.customer === id)?.full_name || "Pembeli" : "Admin BaliRide";
        peerInfo();
        if (mode === "room") {
            messages = [];
            log.replaceChildren();
            delete log.dataset.first;
            el("body").value = drafts.get(id) || "";
            el("body").focus();
        } else if (mode === "list") {
            renderList();
            el("search").focus();
        } else if (mode === "alerts") renderAlerts();
        else trigger?.focus();
        refresh();
    }
    el("bell").onclick = () => { trigger = el("bell"); show(view === "alerts" ? "" : "alerts"); };
    el("chat").onclick = () => {
        trigger = el("chat");
        show(view === "room" || view === "list" ? "" : admin ? "list" : "room");
    };
    document.addEventListener("portrait-updated", refresh);
    el("search").oninput = renderList;
    el("back").onclick = () => show("list");
    el("close").onclick = () => show("");
    document.addEventListener("keydown", event => { if (view && event.key === "Escape") show(""); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
    el("read").onclick = async () => {
        try { await request("/read", {}); await refresh(); }
        catch (err) { error(err.message); }
    };
    el("send").onsubmit = async event => {
        event.preventDefault();
        const input = el("body"), button = el("send").querySelector("button");
        const id = customer, body = input.value;
        if (!body.trim() || button.disabled) return;
        button.disabled = true;
        try {
            await request("/chat", {body, customer: id});
            drafts.delete(id);
            if (view === "room" && id === customer && input.value === body) {
                input.value = "";
                log.scrollTop = log.scrollHeight;
                input.focus();
            }
            error("");
            await refresh();
        } catch (err) { error(err.message); }
        finally { button.disabled = false; }
    };
    refresh();
})();
