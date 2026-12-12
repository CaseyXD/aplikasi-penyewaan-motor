"use strict";

(function () {
    const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    const phonePattern = /^[0-9+\-\s()]{8,25}$/;

    const el = {
        tabLogin: document.getElementById("tab-login"),
        tabRegister: document.getElementById("tab-register"),
        loginForm: document.getElementById("login-form"),
        registerForm: document.getElementById("register-form"),
        alert: document.getElementById("auth-alert"),
        loginEmail: document.getElementById("login-email"),
        loginPassword: document.getElementById("login-password"),
        loginEmailErr: document.getElementById("login-email-err"),
        loginPassErr: document.getElementById("login-password-err"),
        loginSubmit: document.getElementById("login-submit-btn"),
        regName: document.getElementById("reg-name"),
        regEmail: document.getElementById("reg-email"),
        regPhone: document.getElementById("reg-phone"),
        regPassword: document.getElementById("reg-password"),
        regNameErr: document.getElementById("reg-name-err"),
        regEmailErr: document.getElementById("reg-email-err"),
        regPhoneErr: document.getElementById("reg-phone-err"),
        regPassErr: document.getElementById("reg-password-err"),
        regSubmit: document.getElementById("reg-submit-btn"),
    };

    function setAlert(type, message) {
        el.alert.classList.remove("hidden", "alert-error", "alert-success");
        if (!message) {
            el.alert.classList.add("hidden");
            el.alert.textContent = "";
            return;
        }
        el.alert.classList.add("alert-" + type);
        el.alert.textContent = message;
    }

    function clearErrors() {
        [
            el.loginEmailErr,
            el.loginPassErr,
            el.regNameErr,
            el.regEmailErr,
            el.regPhoneErr,
            el.regPassErr,
        ].forEach((node) => {
            node.textContent = "";
        });
    }

    function switchTab(mode) {
        clearErrors();
        setAlert("", "");
        const isLogin = mode === "login";
        el.tabLogin.classList.toggle("active", isLogin);
        el.tabRegister.classList.toggle("active", !isLogin);
        el.tabLogin.setAttribute("aria-selected", String(isLogin));
        el.tabRegister.setAttribute("aria-selected", String(!isLogin));
        el.loginForm.classList.toggle("hidden", !isLogin);
        el.registerForm.classList.toggle("hidden", isLogin);
    }

    el.tabLogin.addEventListener("click", () => switchTab("login"));
    el.tabRegister.addEventListener("click", () => switchTab("register"));

    document.querySelectorAll(".demo-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            switchTab("login");
            el.loginEmail.value = btn.dataset.email || "";
            el.loginPassword.value = btn.dataset.pass || "";
        });
    });

    el.loginForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        clearErrors();
        setAlert("", "");

        const email = el.loginEmail.value.trim().toLowerCase();
        const password = el.loginPassword.value;
        let valid = true;

        if (!emailPattern.test(email)) {
            el.loginEmailErr.textContent = "Masukkan format email yang valid.";
            valid = false;
        }
        if (password.length < 8) {
            el.loginPassErr.textContent = "Kata sandi minimal 8 karakter.";
            valid = false;
        }
        if (!valid) return;

        el.loginSubmit.disabled = true;
        try {
            const res = await fetch("/api/v1/auth/login", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify({ email, password }),
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Login gagal.");
            }
            window.location.href = body.redirect_to;
        } catch (err) {
            setAlert("error", err.message);
        } finally {
            el.loginSubmit.disabled = false;
        }
    });

    el.registerForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        clearErrors();
        setAlert("", "");

        const full_name = el.regName.value.trim();
        const email = el.regEmail.value.trim().toLowerCase();
        const phone = el.regPhone.value.trim();
        const password = el.regPassword.value;
        let valid = true;

        if (full_name.length < 2) {
            el.regNameErr.textContent = "Nama lengkap minimal 2 karakter.";
            valid = false;
        }
        if (!emailPattern.test(email)) {
            el.regEmailErr.textContent = "Masukkan format email yang valid.";
            valid = false;
        }
        if (!phonePattern.test(phone)) {
            el.regPhoneErr.textContent = "Nomor telepon harus 8-25 digit/simbol valid.";
            valid = false;
        }
        if (password.length < 8) {
            el.regPassErr.textContent = "Kata sandi minimal 8 karakter.";
            valid = false;
        }
        if (!valid) return;

        el.regSubmit.disabled = true;
        try {
            const res = await fetch("/api/v1/auth/register", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify({ full_name, email, phone, password }),
            });
            const body = await res.json();
            if (!res.ok) {
                throw new Error((body.error && body.error.message) || "Registrasi gagal.");
            }
            window.location.href = body.redirect_to;
        } catch (err) {
            setAlert("error", err.message);
        } finally {
            el.regSubmit.disabled = false;
        }
    });
})();
