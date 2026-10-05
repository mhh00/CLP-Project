/* =========================================================
   ADMINISTRATOR RE-AUTHENTICATION
========================================================= */

function getSafeReturnPath() {

    const requestedPath =
        new URLSearchParams(
            window.location.search
        ).get("next");

    const allowedPaths = new Set([
        "/admin-dashboard.html",
        "/user-management.html",
        "/audit-logs.html"
    ]);

    if (allowedPaths.has(requestedPath)) {
        return requestedPath;
    }

    return "/admin-dashboard.html";
}


async function submitAdminReauth(event) {

    event.preventDefault();


    const form =
        document.getElementById(
            "adminReauthForm"
        );

    const passwordInput =
        document.getElementById(
            "adminReauthPassword"
        );

    const message =
        document.getElementById(
            "adminReauthMessage"
        );

    const submitButton =
        document.getElementById(
            "adminReauthSubmit"
        );


    if (!form || !passwordInput || !message || !submitButton) {
        return;
    }


    const password =
        passwordInput.value;


    if (!password) {
        message.textContent =
            "Password is required.";

        return;
    }


    submitButton.disabled = true;
    message.textContent = "";


    try {

        const response =
            await fetch(
                "/api/auth/admin-reauth",
                {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type":
                            "application/json"
                    },
                    body: JSON.stringify({
                        password: password
                    })
                }
            );


        let data = null;

        try {
            data = await response.json();
        } catch (error) {
            data = null;
        }


        if (
            response.status === 401 &&
            data?.message === "Authentication required."
        ) {

            window.location.href =
                "/login.html";

            return;
        }


        if (response.status === 401) {

            message.textContent =
                data?.message ||
                "Incorrect password.";

            passwordInput.value = "";
            passwordInput.focus();

            return;
        }


        if (response.status === 403) {

            window.location.href =
                "/dashboard.html";

            return;
        }


        if (!response.ok || !data?.success) {

            message.textContent =
                data?.message ||
                "Verification could not be completed.";

            return;
        }


        window.location.href =
            getSafeReturnPath();

    } catch (error) {

        console.error(
            "Administrator verification error:",
            error
        );

        message.textContent =
            "Unable to verify your password. Please try again.";

    } finally {

        submitButton.disabled = false;

    }
}


async function logoutFromReauth() {

    try {

        await fetch(
            "/api/auth/logout",
            {
                method: "POST",
                credentials: "same-origin"
            }
        );

    } catch (error) {

        console.error(
            "Logout error:",
            error
        );

    } finally {

        window.location.href =
            "/login.html";

    }
}


document.addEventListener(
    "DOMContentLoaded",
    () => {

        const form =
            document.getElementById(
                "adminReauthForm"
            );

        const logoutButton =
            document.getElementById(
                "adminReauthLogout"
            );

        if (form) {
            form.addEventListener(
                "submit",
                submitAdminReauth
            );
        }

        if (logoutButton) {
            logoutButton.addEventListener(
                "click",
                logoutFromReauth
            );
        }

        const passwordInput =
            document.getElementById(
                "adminReauthPassword"
            );

        if (passwordInput) {
            passwordInput.focus();
        }

    }
);
