"use strict";

(function () {
    const el = {
        form: document.getElementById("profile-form"),
        name: document.getElementById("profile-name"),
        email: document.getElementById("profile-email"),
        phone: document.getElementById("profile-phone"),
        password: document.getElementById("profile-password"),
        currentPassword: document.getElementById("profile-current-password"),
        deletePassword: document.getElementById("delete-current-password"),
        saveBtn: document.getElementById("save-profile-btn"),
        feedback: document.getElementById("profile-feedback"),
        navAvatar: document.getElementById("nav-avatar"),
        navUsername: document.getElementById("nav-username"),
        sideAvatar: document.getElementById("side-avatar"),
        sideUsername: document.getElementById("side-username"),
        bigAvatar: document.getElementById("big-avatar"),
        cardUsername: document.getElementById("card-username"),
        cardEmail: document.getElementById("card-email"),
        toggleDeleteBtn: document.getElementById("toggle-delete-btn"),
        deletePanel: document.getElementById("delete-account-panel"),
        deleteForm: document.getElementById("delete-account-form"),
        deleteConfirmInput: document.getElementById("delete-confirm-input"),
        cancelDeleteBtn: document.getElementById("cancel-delete-btn"),
        confirmDeleteBtn: document.getElementById("confirm-delete-btn"),
        deleteFeedback: document.getElementById("delete-feedback"),
    };

    function setAlert(target, type, message) {
        target.classList.remove("hidden", "alert-error", "alert-success", "alert-info", "alert-warn");
        if (!message) {
            target.classList.add("hidden");
            target.textContent = "";
            return;
        }
        target.classList.add("alert-" + type);
        target.textContent = message;
    }

    function syncIdentityUI(user) {
        const initials = (user.full_name || "BR").slice(0, 2).toUpperCase();
        for (const avatar of [el.navAvatar, el.sideAvatar, el.bigAvatar]) {
            if (!avatar.querySelector("img")) avatar.textContent = initials;
        }
        el.navUsername.textContent = user.full_name;
        el.sideUsername.textContent = user.full_name;
        el.cardUsername.textContent = user.full_name;
        el.cardEmail.textContent = user.email;
    }

    el.form.addEventListener("submit", async (e) => {
        e.preventDefault();
        setAlert(el.feedback, "info", "");
        el.saveBtn.disabled = true;

        const payload = {
            full_name: el.name.value.trim(),
            email: el.email.value.trim(),
            phone: el.phone.value.trim(),
            new_password: el.password.value ? el.password.value : null,
            current_password: el.currentPassword?.value,
        };

        try {
            const res = await fetch("/api/v1/profile", {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify(payload),
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal menyimpan profil.");
            }
            syncIdentityUI(body);
            el.password.value = "";
            if (el.currentPassword) el.currentPassword.value = "";
            setAlert(el.feedback, "success", "Profil berhasil diperbarui dan tersimpan di database.");
        } catch (err) {
            setAlert(el.feedback, "error", err.message);
        } finally {
            el.saveBtn.disabled = false;
        }
    });

    el.toggleDeleteBtn.addEventListener("click", () => {
        setAlert(el.deleteFeedback, "info", "");
        el.deleteConfirmInput.value = "";
        if (el.deletePassword) el.deletePassword.value = "";
        el.deletePanel.classList.toggle("hidden");
    });

    el.cancelDeleteBtn.addEventListener("click", () => {
        el.deletePanel.classList.add("hidden");
    });

    el.deleteForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        setAlert(el.deleteFeedback, "info", "");

        if (el.deleteConfirmInput.value.trim().toUpperCase() !== "HAPUS") {
            setAlert(el.deleteFeedback, "error", "Mohon ketik HAPUS untuk mengonfirmasi.");
            return;
        }

        el.confirmDeleteBtn.disabled = true;
        try {
            const res = await fetch("/api/v1/profile", {
                method: "DELETE",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify({ confirmation: "HAPUS", current_password: el.deletePassword?.value }),
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Gagal menghapus akun.");
            }
            window.location.href = body.redirect_to || "/login";
        } catch (err) {
            setAlert(el.deleteFeedback, "error", err.message);
            el.confirmDeleteBtn.disabled = false;
        }
    });
})();
