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
        user.role === "Administrator"
    ) {

        return "/admin-dashboard.html";
    }


    if (
        user &&
        user.role === "IT Support"
    ) {

        return "/support-dashboard.html";
    }


    return "/dashboard.html";
}


function setupRoleBasedNavigation(
    user
) {

    const dashboardLink =
        document.getElementById(
            "navDashboard"
        );


    const ticketsLink =
        document.getElementById(
            "navTickets"
        );


    const submitLink =
        document.getElementById(
            "navSubmit"
        );


    if (
        !dashboardLink ||
        !ticketsLink ||
        !submitLink
    ) {

        return;
    }


    const isAdministrator =
    user &&
    user.role === "Administrator";


    const isSupportRole =
    user &&
    user.role === "IT Support";


    /* =====================================================
       SUPPORT / ADMINISTRATOR NAVIGATION
    ====================================================== */

    if (isAdministrator) {

        dashboardLink.textContent =
            "Dashboard";

        dashboardLink.href =
            "admin-dashboard.html";


        ticketsLink.textContent =
            "Ticket Queue";

        ticketsLink.href =
            "support-dashboard.html#ticketQueue";


        submitLink.hidden =
            true;

    }


    else if (isSupportRole) {

        dashboardLink.textContent =
            "Dashboard";

        dashboardLink.href =
            "support-dashboard.html";


        ticketsLink.textContent =
            "Ticket Queue";

        ticketsLink.href =
            "support-dashboard.html#ticketQueue";


        submitLink.hidden =
            true;

    }


    else {

        dashboardLink.textContent =
            "Dashboard";

        dashboardLink.href =
            "dashboard.html";


        ticketsLink.textContent =
            "My Tickets";

        ticketsLink.href =
            "my-tickets.html";


        submitLink.textContent =
            "Submit Ticket";

        submitLink.href =
            "index.html";

        submitLink.hidden =
            false;
    }


    /* =====================================================
       ACTIVE NAVIGATION ITEM
    ====================================================== */

    dashboardLink.classList.remove(
        "active"
    );

    ticketsLink.classList.remove(
        "active"
    );

    submitLink.classList.remove(
        "active"
    );


    const currentPage =
        window.location.pathname
            .split("/")
            .pop();


    const currentHash =
        window.location.hash;


    if (isAdministrator) {

        if (
            currentPage ===
            "admin-dashboard.html"
        ) {

            dashboardLink.classList.add(
                "active"
            );

        } else if (
            currentPage ===
            "support-dashboard.html"
            &&
            currentHash ===
            "#ticketQueue"
        ) {

            ticketsLink.classList.add(
                "active"
            );
        }

    } else if (isSupportRole) {

        if (
            currentPage ===
            "support-dashboard.html"
        ) {

            if (
                currentHash ===
                "#ticketQueue"
            ) {

                ticketsLink.classList.add(
                    "active"
                );

            } else {

                dashboardLink.classList.add(
                    "active"
                );
            }
        }

    } else {

        if (
            currentPage ===
            "dashboard.html"
        ) {

            dashboardLink.classList.add(
                "active"
            );

        } else if (
            currentPage ===
            "my-tickets.html"
        ) {

            ticketsLink.classList.add(
                "active"
            );

        } else if (
            currentPage ===
            "index.html"
        ) {

            submitLink.classList.add(
                "active"
            );
        }
    }


    /* =====================================================
       TICKET DETAILS BACK LINK
    ====================================================== */

    const backLink =
        document.querySelector(
            ".back-link"
        );


    if (backLink) {

        if (
            isAdministrator ||
            isSupportRole
        ) {

            backLink.href =
                "support-dashboard.html#ticketQueue";

            backLink.textContent =
                "← Back to Ticket Queue";

        } else {

            backLink.href =
                "my-tickets.html";

            backLink.textContent =
                "← Back to My Tickets";
        }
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