"use strict";

(function () {
    const logoutBtn = document.getElementById("logout-btn");
    if (!logoutBtn) return;

    logoutBtn.addEventListener("click", async () => {
        logoutBtn.disabled = true;
        try {
            await fetch("/api/v1/auth/logout", {
                method: "POST",
                headers: { Accept: "application/json" },
            });
        } finally {
            window.location.href = "/login";
        }
    });
})();
