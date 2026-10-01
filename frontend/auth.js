/* =========================================================
   AUTHENTICATION
========================================================= */


/* =========================================================
   CHECK EXISTING SESSION
========================================================= */

async function checkExistingSession() {

    try {

        const response =
            await fetch(
                "/api/auth/me",
                {
                    method: "GET",
                    credentials: "same-origin"
                }
            );


        if (response.ok) {

            const data =
                await response.json();


            window.location.href =
                getLandingPage(
                    data.user
                );
        }

    } catch (error) {

        console.error(
            "Unable to check session:",
            error
        );
    }
}


/* =========================================================
   LOAD CURRENT USER
========================================================= */

async function loadCurrentUser() {

    const userName =
        document.getElementById("userName");

    const userEmail =
        document.getElementById("userEmail");

    const userAvatar =
        document.getElementById("userAvatar");


    /*
       This function only runs on pages
       that have the navbar user elements.
    */

    if (
        !userName &&
        !userEmail &&
        !userAvatar
    ) {
        return;
    }


    try {

        const response =
            await fetch(
                "/api/auth/me",
                {
                    method: "GET",
                    credentials: "same-origin"
                }
            );


        if (!response.ok) {

            window.location.href =
                "/login.html";

            return;
        }


        const data =
            await response.json();


        const user =
            data.user;


        if (userName) {

            userName.textContent =
                user.username;
        }


        if (userEmail) {

            userEmail.textContent =
                user.email;
        }


        if (userAvatar) {

            userAvatar.textContent =
                user.username
                    .charAt(0)
                    .toUpperCase();
        }


        setupRoleBasedNavigation(
            user
        );

    } catch (error) {

        console.error(
            "Unable to load current user:",
            error
        );

        window.location.href =
            "/login.html";
    }
}



/* =========================================================
   ROLE-BASED NAVIGATION
========================================================= */

function getLandingPage(
    user
) {

    if (
        user &&
        (
            user.role === "IT Support" ||
            user.role === "Administrator"
        )
    ) {

        return "/support-dashboard.html";
    }


    return "/dashboard.html";
}


function setupRoleBasedNavigation(
    user
) {

    const isSupportRole =
        user &&
        (
            user.role === "IT Support" ||
            user.role === "Administrator"
        );


    if (!isSupportRole) {
        return;
    }


    /* -----------------------------------------------------
       Standard navigation used by employee pages
    ----------------------------------------------------- */

    const mainNavigation =
        document.querySelector(
            ".main-navigation"
        );


    if (mainNavigation) {

        const links =
            mainNavigation.querySelectorAll(
                ".nav-link"
            );


        if (links.length >= 1) {

            links[0].textContent =
                "Dashboard";

            links[0].href =
                "support-dashboard.html";
        }


        if (links.length >= 2) {

            links[1].textContent =
                "Ticket Queue";

            links[1].href =
                "support-dashboard.html#ticketQueue";
        }


        if (links.length >= 3) {

            links[2].hidden =
                true;
        }

    }


    /* -----------------------------------------------------
       Support dashboard navigation
    ----------------------------------------------------- */

    const supportLinks =
        document.querySelectorAll(
            ".nav-links .nav-link"
        );


    if (supportLinks.length >= 2) {

        supportLinks[0].textContent =
            "Dashboard";

        supportLinks[0].href =
            "support-dashboard.html";


        supportLinks[1].textContent =
            "Ticket Queue";

        supportLinks[1].href =
            "support-dashboard.html#ticketQueue";

    }


    /* -----------------------------------------------------
       Ticket details back link
    ----------------------------------------------------- */

    const backLink =
        document.querySelector(
            ".back-link"
        );


    if (backLink) {

        backLink.href =
            "support-dashboard.html#ticketQueue";

        backLink.textContent =
            "← Back to Ticket Queue";
    }
}


/* =========================================================
   LOGIN
========================================================= */

function setupLoginForm() {

    const form =
        document.getElementById(
            "loginForm"
        );


    if (!form) {
        return;
    }


    const username =
        document.getElementById(
            "username"
        );


    const password =
        document.getElementById(
            "password"
        );


    const loginButton =
        document.getElementById(
            "loginButton"
        );


    const loginError =
        document.getElementById(
            "loginError"
        );


    form.addEventListener(
        "submit",
        async (event) => {

            event.preventDefault();


            loginError.hidden =
                true;


            const usernameValue =
                username.value.trim();


            const passwordValue =
                password.value;


            if (
                !usernameValue ||
                !passwordValue
            ) {

                loginError.textContent =
                    "Please enter your username and password.";

                loginError.hidden =
                    false;

                return;
            }


            loginButton.disabled =
                true;


            loginButton.textContent =
                "Signing in...";


            try {

                const response =
                    await fetch(
                        "/api/auth/login",
                        {
                            method: "POST",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            credentials:
                                "same-origin",

                            body:
                                JSON.stringify({
                                    username:
                                        usernameValue,

                                    password:
                                        passwordValue
                                })
                        }
                    );


                const data =
                    await response.json();


                if (!response.ok) {

                    loginError.textContent =
                        data.message ||
                        "Invalid username or password.";

                    loginError.hidden =
                        false;

                    return;
                }


                window.location.href =
                    getLandingPage(
                        data.user
                    );

            } catch (error) {

                console.error(
                    "Login error:",
                    error
                );


                loginError.textContent =
                    "Unable to connect to the server.";

                loginError.hidden =
                    false;

            } finally {

                loginButton.disabled =
                    false;

                loginButton.textContent =
                    "Sign In";
            }

        }
    );
}


/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        setupLoginForm();

        loadCurrentUser();

    }
);