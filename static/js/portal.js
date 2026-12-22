"use strict";
(() => {
    const el = key => document.getElementById("ride-" + key);
    const panel = el("panel");
    const admin = panel.dataset.admin === "1";
    const api = "/api/v1/portal";
    const log = el("log");
    const dock = el("dock");
    const buyerHeader = !admin && document.querySelector(".topbar-nav");
    if (buyerHeader) {
        const syncDock = () => {
            dock.style.setProperty("--buyer-header-height", buyerHeader.getBoundingClientRect().height + "px");
        };
        syncDock();
        new ResizeObserver(syncDock).observe(buyerHeader, { box: "border-box" });
    }
    const mobile = matchMedia("(max-width: 900px)");
    const tabs = el("filters").querySelectorAll("button");
    let unreadOnly = false;
    function fitViewport() {
        if (!view) return;
        const viewport = window.visualViewport;
        if (viewport && mobile.matches) {
            panel.style.setProperty("--ride-height", viewport.height + "px");
            panel.style.setProperty("--ride-top", viewport.offsetTop + "px");
        }
        if (view === "room" && document.activeElement === el("body")) log.scrollTop = log.scrollHeight;
    }
    window.visualViewport?.addEventListener("resize", fitViewport);
    window.visualViewport?.addEventListener("scroll", fitViewport);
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
    function badge(key, count, label = key === "chat" ? "Chat" : "Notifikasi") {
        const tag = el(key).querySelector("small");
        tag.hidden = !count;
        tag.textContent = count > 99 ? "99+" : count;
        el(key).setAttribute("aria-label", label + (count ? ", " + count + (key === "documents" ? " menunggu validasi" : " belum dibaca") : ""));
    }
    function row(title, text, time, unread, open) {
        const button = node("button", undefined, unread ? "ride-row unread" : "ride-row");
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
        const rows = data.threads.filter(t => (!unreadOnly || t.unread) && t.full_name.toLowerCase().includes(query)).map(t => {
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
    const activity = el("activity");
    let noticePage = 1;
    function loadNotices(page = 1) {
        noticePage = page;
        lastShown = "";
        el("alerts").scrollTop = 0;
        refresh();
    }
    if (activity) {
        activity.onchange = () => loadNotices();
        activity.onreset = () => setTimeout(() => loadNotices(), 0);
    }
    function renderActivity() {
        noticePage = data.page;
        el("count").textContent = data.count + " notifikasi";
        el("read").hidden = !data.unread;
        const labels = {DOCUMENT: "Dokumen", FEEDBACK: "Masukan Layanan", PESANAN_BARU: "Pesanan Baru",
            PEMBATALAN: "Pembatalan", UBAH_JADWAL: "Ubah Jadwal"};
        const cards = data.notices.map(item => {
            const card = node("article", undefined, "ride-activity-card" + (item.is_read ? "" : " unread"));
            const meta = node("div", undefined, "ride-activity-meta");
            meta.append(node("b", labels[item.kind]), node("time", stamp(item.created) + " WITA"));
            const actions = node("div", undefined, "ride-activity-actions");
            const details = node("a", item.kind === "FEEDBACK" ? "Buka masukan"
                : item.booking_code ? "Periksa rincian" : "Buka dokumen");
            details.href = item.booking_code
                ? "/admin/pesanan?booking=" + encodeURIComponent(item.booking_code) : item.target;
            actions.append(details);
            if (!item.is_read) {
                const read = node("button", "Tandai Dibaca");
                read.type = "button";
                read.onclick = async () => {
                    read.disabled = true;
                    try {
                        await request("/read/" + item.source + "/" + item.id, {});
                        await refresh();
                    } catch (err) { read.disabled = false; error(err.message); }
                };
                actions.append(read);
            } else actions.append(node("span", "Sudah dibaca"));
            card.append(meta);
            if (item.booking_code) card.append(node("strong", item.title));
            card.append(node("div", item.message, "ride-activity-text"), actions);
            return card;
        });
        el("notices").replaceChildren(...(cards.length ? cards : [node("p", "Tidak ada notifikasi yang sesuai filter.")]));
        const pages = el("pages");
        pages.hidden = data.pages < 2;
        pages.replaceChildren();
        function addPage(label, page, aria) {
            const btn = node("button", label);
            if (aria) btn.setAttribute("aria-label", aria);
            if (page === noticePage) btn.setAttribute("aria-current", "page");
            btn.disabled = page < 1 || page > data.pages;
            btn.onclick = () => loadNotices(page);
            pages.append(btn);
        }
        addPage("‹", noticePage - 1, "Halaman sebelumnya");
        const start = Math.max(1, Math.min(noticePage - 1, data.pages - 2));
        for (let i = start; i <= Math.min(data.pages, start + 2); i++) addPage(i, i);
        addPage("›", noticePage + 1, "Halaman berikutnya");
    }
    function renderAlerts() {
        if (admin) return renderActivity();
        const rows = [];
        for (const item of data.notices) {
            if (unreadOnly && item.is_read) continue;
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
            let path = view === "room" ? query() : "";
            if (admin && view === "alerts") {
                const params = new URLSearchParams(new FormData(activity));
                params.set("alerts", "true");
                params.set("page", noticePage);
                path = "?" + params;
            }
            const next = await request(path);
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
            if (admin) badge("documents", data.pending_documents, "Dokumen");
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
    const review = el("review");
    const lightbox = el("lightbox");
    let reviewVersion = 0;
    async function loadReview(hash = "") {
        const version = ++reviewVersion;
        const drafts = new Map();
        review.querySelectorAll("details[open]").forEach(card => {
            drafts.set(card.id, card.querySelector("textarea")?.value || "");
        });
        try {
            const res = await fetch("/api/v1/admin/documents/review-panel", {cache: "no-store"});
            if (!res.ok) throw Error("Gagal memuat dokumen.");
            const html = await res.text();
            if (version !== reviewVersion || view !== "review") return;
            const fragment = new DOMParser().parseFromString(html, "text/html");
            review.replaceChildren(...fragment.body.children);
            for (const card of review.querySelectorAll("details")) {
                const note = card.querySelector("textarea");
                if (note && drafts.has(card.id)) note.value = drafts.get(card.id);
                card.open = hash ? "#" + card.id === hash : drafts.has(card.id);
                if (hash && card.open) card.scrollIntoView({block: "nearest"});
            }
            if (hash && !review.querySelector("details[open]")) error("Pengajuan sudah berubah. Muat ulang halaman.");
        } catch (err) {
            if (version === reviewVersion && view === "review") error(err.message);
        }
    }
    if (admin) {
        el("documents").onclick = () => {
            trigger = el("documents");
            show(view === "review" ? "" : "review");
        };
        document.addEventListener("click", event => {
            const link = event.target.closest('a[href^="/admin/dokumen"]');
            if (!link || event.ctrlKey || event.metaKey || event.shiftKey) return;
            event.preventDefault();
            trigger = el("documents");
            show("review", link.hash);
        });
        review.addEventListener("toggle", event => {
            const card = event.target;
            if (card.open) card.querySelectorAll("img[data-src]").forEach(img => {
                img.src = img.dataset.src;
                delete img.dataset.src;
            });
        }, true);
        review.onclick = event => {
            const button = event.target.closest(".review-photo");
            if (!button) return;
            const image = button.querySelector("img");
            const large = lightbox.querySelector("img");
            large.src = image.src;
            large.alt = image.alt;
            lightbox.showModal();
        };
        lightbox.onclick = event => {
            if (event.target === lightbox) lightbox.close();
            if (event.target.tagName === "IMG") lightbox.classList.toggle("zoom");
        };
        lightbox.onclose = () => {
            lightbox.classList.remove("zoom");
            lightbox.querySelector("img").removeAttribute("src");
        };
        review.onsubmit = async event => {
            event.preventDefault();
            const form = event.target;
            const alert = form.querySelector("[role=alert]");
            const status = event.submitter.value;
            const note = form.elements.note.value.trim();
            const buttons = form.querySelectorAll("button");
            buttons.forEach(btn => btn.disabled = true);
            alert.hidden = true;
            try {
                const res = await fetch(form.action, {
                    method: "POST", headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({status, note})
                });
                if (!res.ok) throw Error((await res.json()).error?.message || "Gagal menyimpan keputusan.");
                document.dispatchEvent(new Event("documents-reviewed"));
                if (view === "review") {
                    form.closest("details").open = false;
                    await loadReview();
                }
                await refresh();
            } catch (err) {
                alert.textContent = err.message;
                alert.hidden = false;
            } finally { buttons.forEach(btn => btn.disabled = false); }
        };
    }
    function show(mode, id = null) {
        if (view === "room") drafts.set(customer, el("body").value);
        const returning = view === "room" && mode === "list";
        if (admin) {
            el("documents").setAttribute("aria-expanded", String(mode === "review"));
            review.hidden = mode !== "review";
            panel.classList.toggle("reviewing", mode === "review");
            if (mode !== "review") review.replaceChildren();
        }
        view = mode;
        customer = mode === "room" ? id : null;
        lastShown = "";
        error("");
        panel.hidden = !view;
        fitViewport();
        el("filters").hidden = mode !== "list" && (admin || mode !== "alerts");
        if (mode !== "room" && !returning) {
            unreadOnly = false;
            tabs[0].setAttribute("aria-pressed", "true");
            tabs[1].setAttribute("aria-pressed", "false");
        }
        el("bell").setAttribute("aria-expanded", String(mode === "alerts"));
        el("chat").setAttribute("aria-expanded", String(mode === "room" || mode === "list"));
        for (const key of ["alerts", "list", "room"]) el(key).hidden = mode !== key;
        el("back").hidden = !admin || mode !== "room";
        el("title").translate = true;
        el("title").textContent = mode === "review" ? "Validasi dokumen" : mode === "alerts" ? "Notifikasi" : mode === "list" ? "Chat pembeli" :
            admin ? data.threads.find(t => t.customer === id)?.full_name || "Pembeli" : "Admin BaliRide";
        peerInfo();
        if (mode && (mobile.matches || mode === "alerts")) el("close").focus({preventScroll: true});
        if (mode === "review") {
            el("close").focus({preventScroll: true});
            review.replaceChildren(node("p", "Memuat dokumen..."));
            loadReview(id);
        } else if (mode === "room") {
            messages = [];
            log.replaceChildren();
            delete log.dataset.first;
            el("body").value = drafts.get(id) || "";
            if (!mobile.matches) el("body").focus();
        } else if (mode === "list") {
            renderList();
            if (!mobile.matches) el("search").focus();
        } else if (mode === "alerts" && admin) {
            noticePage = 1;
            el("pages").hidden = el("read").hidden = true;
            el("count").textContent = "";
            el("notices").replaceChildren(node("p", "Memuat notifikasi..."));
        } else if (mode === "alerts") renderAlerts();
        else trigger?.focus();
        refresh();
    }
    tabs.forEach((tab, i) => {
        tab.onclick = () => {
            unreadOnly = i === 1;
            tabs.forEach(t => t.setAttribute("aria-pressed", String(t === tab)));
            if (view === "alerts") renderAlerts();
            if (view === "list") renderList();
        };
    });
    el("refresh").onclick = async () => {
        el("refresh").disabled = true;
        error("");
        try { if (view === "review") await loadReview(); await refresh(); }
        finally { el("refresh").disabled = false; }
    };
    document.addEventListener("pointerdown", event => {
        if (view && !mobile.matches && !panel.contains(event.target) && !dock.contains(event.target)) show("");
    });
    el("bell").onclick = () => { trigger = el("bell"); show(view === "alerts" ? "" : "alerts"); };
    el("chat").onclick = () => {
        trigger = el("chat");
        show(view === "room" || view === "list" ? "" : admin ? "list" : "room");
    };
    document.addEventListener("portrait-updated", refresh);
    el("search").oninput = renderList;
    el("back").onclick = () => show("list");
    el("close").onclick = () => show("");
    if (!admin) el("blocked").onclick = () => show("");
    panel.addEventListener("keydown", event => {
        if (lightbox?.open || !mobile.matches || event.key !== "Tab") return;
        const controls = [...panel.querySelectorAll("button:enabled, input:enabled, select:enabled, textarea:enabled, summary, a[href]")]
            .filter(control => control.getClientRects().length);
        const first = controls[0], last = controls.at(-1);
        if (event.shiftKey && event.target === first || !event.shiftKey && event.target === last) {
            event.preventDefault();
            (event.shiftKey ? last : first).focus();
        }
    });
    document.addEventListener("keydown", event => { if (view && !lightbox?.open && event.key === "Escape") show(""); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
    el("read").onclick = async () => {
        if (admin && (data.pages > 1 || Array.from(new FormData(activity).values()).some(v => v !== "all")) &&
            !window.confirm("Tandai semua notifikasi sebagai dibaca, termasuk yang tidak terlihat dalam filter ini?")) return;
        try { await request("/read", {}); await refresh(); }
        catch (err) { error(err.message); }
    };
    el("body").addEventListener("keydown", event => {
        if (event.key === "Enter" && dock.dataset.enter === "0") event.preventDefault();
    });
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
    const url = new URL(location.href);
    if (admin && url.searchParams.get("review") === "1") {
        trigger = el("documents");
        show("review", url.hash);
        url.searchParams.delete("review");
        history.replaceState(null, "", url.pathname + url.search);
    } else refresh();
})();
