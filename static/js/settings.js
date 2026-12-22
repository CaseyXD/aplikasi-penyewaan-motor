"use strict";

(() => {
    const main = document.querySelector(".settings");
    const views = new Map(Array.from(main.querySelectorAll("[data-view]"), view => [view.dataset.view, view]));
    const title = document.getElementById("settings-title");
    const back = document.getElementById("settings-back");
    const dock = document.getElementById("ride-dock");
    const result = document.getElementById("settings-result");
    const picker = document.getElementById("catalog-language");
    const verification = main.querySelector("[name=verify_changes]");
    const password = document.getElementById("settings-password");
    const labels = {
        LOGIN_SUCCESS: "Berhasil masuk", LOGIN_FAILED: "Percobaan masuk gagal",
        REGISTER_BUYER: "Akun dibuat dan berhasil masuk", UPDATE_PROFILE: "Profil diperbarui",
        PASSWORD_CHANGED: "Kata sandi diubah", UPDATE_SETTINGS: "Pengaturan diperbarui",
        VERIFICATION_ON: "Konfirmasi kata sandi diaktifkan", VERIFICATION_OFF: "Konfirmasi kata sandi dimatikan",
        DOCUMENT_SUBMITTED: "Dokumen diajukan", AVATAR_UPDATED: "Foto profil diperbarui",
        AVATAR_REMOVED: "Foto profil dihapus",
    };
    let current, timer;

    function notify(message, error = false) {
        clearTimeout(timer);
        result.classList.toggle("error", error);
        result.textContent = message;
        result.hidden = false;
        timer = setTimeout(() => { result.hidden = true; }, error ? 5000 : 2200);
    }

    async function request(path, options) {
        const response = await fetch("/api/v1/settings" + path, options);
        if (response.status === 401) location.assign("/login");
        const body = await response.json();
        if (!response.ok) throw Error(body.error?.message || "Permintaan gagal.");
        return body;
    }

    async function loadHistory(view, append) {
        const list = view.querySelector("ol");
        const more = view.querySelector("button");
        if (more.disabled) return;
        if (!append) {
            list.textContent = "Memuat riwayat...";
            delete more.dataset.before;
        }
        more.hidden = more.disabled = true;
        try {
            const cursor = append ? "?before=" + more.dataset.before : "";
            const data = await request("/history/" + view.dataset.view + cursor);
            if (!append) list.replaceChildren();
            if (!data.items.length && !append) list.textContent = "Belum ada aktivitas.";
            for (const item of data.items) {
                const entry = document.createElement("li");
                const action = document.createElement("strong");
                action.textContent = labels[item.action];
                if (item.action === "LOGIN_FAILED") action.className = "failed";
                entry.append(action);
                if (item.device || item.action.startsWith("LOGIN_") || item.action === "REGISTER_BUYER") {
                    const device = document.createElement("small");
                    device.textContent = item.device || "Perangkat tidak tercatat";
                    entry.append(device);
                }
                const time = document.createElement("time");
                time.dateTime = item.time_wita.replace(" ", "T") + "+08:00";
                time.textContent = item.time_wita + " WITA";
                entry.append(time);
                list.append(entry);
                more.dataset.before = item.id;
            }
            more.hidden = !data.more;
        } catch {
            if (!append) list.replaceChildren();
            notify("Riwayat gagal dimuat. Silakan coba lagi.", true);
            more.hidden = false;
        } finally {
            more.disabled = false;
        }
    }

    function syncLanguage() {
        const lang = document.documentElement.lang;
        document.getElementById("active-language").textContent = lang === "en" ? "English" : "Bahasa Indonesia";
        main.querySelector('input[name=language][value="' + lang + '"]').checked = true;
        title.textContent = current === "home" ? (lang === "en" ? "Account settings" : "Pengaturan Akun")
            : main.querySelector('a[href="#' + current + '"] .setting-label').textContent;
    }
    title.translate = false;
    new MutationObserver(syncLanguage).observe(document.documentElement, {attributeFilter:["lang"]});
    views.get("language").onchange = event => {
        if (event.target.value !== document.documentElement.lang) picker.click();
    };

    function navigate() {
        const target = location.hash.slice(1);
        current = views.has(target) ? target : "home";
        for (const [key, view] of views) view.hidden = key !== current;
        const parent = ["verification", "activity", "logins"].includes(current) ? "security" : "home";
        back.href = current === "home" ? "/katalog" : "#" + parent;
        password.value = "";
        verification.checked = verification.defaultChecked;
        result.hidden = true;
        syncLanguage();
        if (current === "activity" || current === "logins") loadHistory(views.get(current), false);
        window.scrollTo(0, 0);
        title.focus({preventScroll:true});
    }
    main.addEventListener("click", event => {
        const link = event.target.closest('a[href^="#"]');
        if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (link === back && history.state?.fromView === link.hash.slice(1)) {
            history.back();
            return;
        }
        history.pushState({fromView:current}, "", link.hash);
        navigate();
    });
    back.addEventListener("click", event => {
        if (current === "home" && document.referrer.startsWith(location.origin + "/") && history.length > 1) {
            event.preventDefault();
            history.back();
        }
    });
    window.addEventListener("popstate", navigate);
    main.querySelectorAll(".more-history").forEach(button => {
        button.onclick = () => loadHistory(button.closest("section"), !!button.dataset.before);
    });
    document.getElementById("help-chat").onclick = () => document.getElementById("ride-chat").click();

    async function save(control, payload, button = control) {
        control.disabled = button.disabled = true;
        try {
            await request("", {
                method:"PATCH", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)
            });
            if (control.type === "checkbox") control.defaultChecked = control.checked = payload[control.name];
            if (control.name === "guides_enabled") {
                document.dispatchEvent(new CustomEvent("guides-changed", {detail:control.checked}));
            }
            const attr = {send_enter:"enter", show_badges:"badges", hide_name:"hideName", block_chat:"blocked"}[control.name];
            if (attr) dock.dataset[attr] = control.checked ? "1" : "0";
            notify("Pengaturan disimpan.");
        } catch (error) {
            if (control.type === "checkbox") control.checked = control.defaultChecked;
            notify(error instanceof TypeError ? "Permintaan gagal." : error.message, true);
        } finally {
            control.disabled = button.disabled = false;
            if (control === verification) password.value = "";
        }
    }
    main.querySelectorAll('[role="switch"]').forEach(control => {
        if (!control.form) control.onchange = () => save(control, {[control.name]:control.checked});
    });
    main.querySelectorAll("form[data-save]").forEach(form => {
        form.onsubmit = event => {
            event.preventDefault();
            const key = form.dataset.save;
            const input = form.elements[key];
            let value = input.type === "checkbox" ? input.checked : input.value.trim();
            if (key === "pickup_id") value = Number(value) || null;
            const payload = {[key]:value};
            if (key === "verify_changes") payload.current_password = password.value;
            save(input, payload, form.querySelector("button"));
        };
    });
    const form = document.getElementById("feedback-form");
    const questions = document.getElementById("survey-questions");
    const option = document.getElementById("report-option");
    const includeReport = document.getElementById("include-report");
    const fields = document.getElementById("report-fields");
    const description = document.getElementById("issue-description");
    const receipt = document.getElementById("feedback-receipt");
    const send = document.getElementById("feedback-send");
    const finish = document.getElementById("feedback-finish");
    const restart = document.getElementById("new-survey");
    let surveyId = null;

    function showReportFields() {
        fields.disabled = fields.hidden = !includeReport.checked;
        send.hidden = !!surveyId && (option.hidden || !includeReport.checked);
        restart.hidden = !surveyId || (!option.hidden && includeReport.checked);
    }
    includeReport.onchange = showReportFields;
    description.oninput = () => {
        document.getElementById("issue-count").textContent = description.value.length + "/" + description.maxLength;
    };
    finish.onclick = () => back.click();
    restart.onclick = () => {
        form.reset();
        surveyId = null;
        questions.hidden = option.hidden = false;
        receipt.hidden = finish.hidden = true;
        send.textContent = "Kirim";
        description.oninput();
        showReportFields();
        navigate();
    };

    form.onsubmit = async event => {
        event.preventDefault();
        if (send.disabled || send.hidden) return;
        const report = includeReport.checked ? {
            category: form.elements.category.value, description: description.value.trim()
        } : null;
        if (report && !report.description) {
            notify("Tuliskan kendala atau saran Anda.", true);
            description.focus();
            return;
        }
        const payload = surveyId ? report : {report};
        if (!surveyId) {
            for (const answer of questions.querySelectorAll("input:checked")) {
                payload[answer.name] = answer.value === "skip" ? null : Number(answer.value);
            }
        }
        send.disabled = form.inert = true;
        try {
            const path = surveyId ? "/feedback/" + surveyId + "/report" : "/feedback";
            const saved = await request(path, {
                method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)
            });
            surveyId = saved.id;
            questions.hidden = true;
            receipt.hidden = finish.hidden = false;
            receipt.textContent = report ? "Terima kasih! Survei dan laporan Anda sudah diterima admin."
                : "Terima kasih! Survei Anda sudah diterima admin. Anda masih bisa menambahkan laporan di bawah.";
            option.hidden = !!report;
            send.textContent = "Kirim laporan";
            showReportFields();
        } catch (error) {
            notify(error instanceof TypeError ? "Permintaan gagal." : error.message, true);
        } finally {
            send.disabled = form.inert = false;
        }
        if (current === "rating" && questions.hidden) {
            window.scrollTo(0, 0);
            receipt.focus({preventScroll:true});
        }
    };
    showReportFields();
    navigate();
})();
