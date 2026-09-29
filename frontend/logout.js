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