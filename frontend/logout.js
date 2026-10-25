/* =========================================================
   LOGOUT
========================================================= */

async function logout() {

    try {

        const response =
            await fetch(
                "/api/auth/logout",
                {
                    method: "POST",
                    credentials: "same-origin"
                }
            );


        if (response.ok) {

            window.location.href =
                "/login.html";

            return;
        }


        console.error(
            "Logout failed."
        );

    } catch (error) {

        console.error(
            "Logout error:",
            error
        );
    }
}

/* Bind logout controls without inline HTML event handlers. */
function bindLogoutButtons() {
    document.querySelectorAll('[data-action="logout"]').forEach(button => {
        button.addEventListener("click", event => {
            event.preventDefault();
            logout();
        });
    });
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindLogoutButtons);
} else {
    bindLogoutButtons();
}
