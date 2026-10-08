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

        ticketsLink.hidden =
            true;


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


    const currentPath =
        window.location.pathname
            .toLowerCase()
            .replace(/\/+$/, "");


    const currentPage =
        currentPath
            .split("/")
            .pop();


    const currentHash =
        window.location.hash;


    if (isAdministrator) {

        if (
            currentPage ===
                "admin-dashboard.html"
            ||
            currentPage ===
                "user-management.html"
            ||
            currentPage ===
                "audit-logs.html"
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
   PASSWORD REVEAL
========================================================= */

function setupPasswordRevealButtons() {

    const buttons =
        document.querySelectorAll(
            ".password-reveal-button"
        );


    buttons.forEach(
        button => {

            if (
                button.dataset.passwordRevealBound ===
                "true"
            ) {

                return;
            }


            button.dataset.passwordRevealBound =
                "true";


            const input =
                button.parentElement
                    ?.querySelector(
                        "input"
                    );


            if (!input) {
                return;
            }


            const showPassword = () => {

                input.type =
                    "text";

                button.classList.add(
                    "showing"
                );
            };


            const hidePassword = () => {

                input.type =
                    "password";

                button.classList.remove(
                    "showing"
                );
            };


            button.addEventListener(
                "pointerdown",
                event => {

                    event.preventDefault();

                    showPassword();
                }
            );


            button.addEventListener(
                "pointerup",
                hidePassword
            );


            button.addEventListener(
                "pointercancel",
                hidePassword
            );


            button.addEventListener(
                "pointerleave",
                hidePassword
            );


            button.addEventListener(
                "blur",
                hidePassword
            );


            button.addEventListener(
                "keydown",
                event => {

                    if (
                        event.key ===
                        "Enter" ||
                        event.key ===
                        " "
                    ) {

                        event.preventDefault();

                        showPassword();
                    }
                }
            );


            button.addEventListener(
                "keyup",
                event => {

                    if (
                        event.key ===
                        "Enter" ||
                        event.key ===
                        " "
                    ) {

                        hidePassword();
                    }
                }
            );
        }
    );
}


/* =========================================================
   ACCOUNT DROPDOWN
========================================================= */

function setupAccountDropdown() {

    const userArea =
        document.querySelector(
            ".user-area"
        );


    const profileButton =
        document.getElementById(
            "userProfileButton"
        );


    const dropdown =
        document.getElementById(
            "userDropdown"
        );


    if (
        !userArea ||
        !profileButton ||
        !dropdown
    ) {

        return;
    }


    if (
        profileButton.dataset.bound ===
        "true"
    ) {

        return;
    }


    profileButton.dataset.bound =
        "true";


    const closeDropdown = () => {

        dropdown.hidden =
            true;

        profileButton.setAttribute(
            "aria-expanded",
            "false"
        );

        userArea.classList.remove(
            "open"
        );
    };


    const openDropdown = () => {

        dropdown.hidden =
            false;

        profileButton.setAttribute(
            "aria-expanded",
            "true"
        );

        userArea.classList.add(
            "open"
        );
    };


    const toggleDropdown = () => {

        if (dropdown.hidden) {

            openDropdown();

        } else {

            closeDropdown();
        }
    };


    profileButton.addEventListener(
        "click",
        event => {

            event.stopPropagation();

            toggleDropdown();
        }
    );


    document.addEventListener(
        "click",
        event => {

            if (
                !userArea.contains(
                    event.target
                )
            ) {

                closeDropdown();
            }
        }
    );


    document.addEventListener(
        "keydown",
        event => {

            if (
                event.key ===
                "Escape"
            ) {

                closeDropdown();
            }
        }
    );


    document
        .getElementById(
            "changePasswordButton"
        )
        ?.addEventListener(
            "click",
            event => {

                event.stopPropagation();

                closeDropdown();

                createChangePasswordModal();

                openChangePasswordModal();
            }
        );


    setupPasswordRevealButtons();
}


/* =========================================================
   CHANGE PASSWORD UI
========================================================= */

function injectChangePasswordUI() {

    createChangePasswordModal();

    setupAccountDropdown();
}


/* =========================================================
   CHANGE PASSWORD MODAL
========================================================= */

function createChangePasswordModal() {

    if (
        document.getElementById(
            "changePasswordModal"
        )
    ) {

        return;
    }


    const modal =
        document.createElement(
            "div"
        );


    modal.id =
        "changePasswordModal";

    modal.className =
        "user-modal";

    modal.hidden =
        true;


    modal.innerHTML =
        `<div class="user-modal-card change-password-card">

            <div class="user-modal-header">

                <div>

                    <h2>
                        Change Password
                    </h2>

                    <p>
                        Enter your current password and choose a new password.
                    </p>

                </div>

                <button
                    type="button"
                    id="closeChangePassword"
                    class="user-modal-close"
                    aria-label="Close"
                >
                    ×
                </button>

            </div>

            <form
                id="changePasswordForm"
                class="user-form"
            >

                <div class="user-form-field full">

                    <label for="currentPassword">
                        Current Password
                    </label>

                    <div class="password-input-wrapper">

                        <input
                            type="password"
                            id="currentPassword"
                            autocomplete="current-password"
                            required
                        >

                        <button
                            type="button"
                            class="password-reveal-button"
                            aria-label="Hold to view password"
                            title="Hold to view password"
                        >
                            👁
                        </button>

                    </div>

                </div>

                <div class="user-form-field full">

                    <label for="newPassword">
                        New Password
                    </label>

                    <div class="password-input-wrapper">

                        <input
                            type="password"
                            id="newPassword"
                            minlength="8"
                            autocomplete="new-password"
                            required
                        >

                        <button
                            type="button"
                            class="password-reveal-button"
                            aria-label="Hold to view password"
                            title="Hold to view password"
                        >
                            👁
                        </button>

                    </div>

                    <p class="user-form-help">
                        Minimum 8 characters.
                    </p>

                </div>

                <div class="user-form-field full">

                    <label for="confirmNewPassword">
                        Confirm New Password
                    </label>

                    <div class="password-input-wrapper">

                        <input
                            type="password"
                            id="confirmNewPassword"
                            minlength="8"
                            autocomplete="new-password"
                            required
                        >

                        <button
                            type="button"
                            class="password-reveal-button"
                            aria-label="Hold to view password"
                            title="Hold to view password"
                        >
                            👁
                        </button>

                    </div>

                </div>

                <div class="user-modal-actions user-form-field full">

                    <div
                        id="changePasswordMessage"
                        class="user-modal-message"
                        aria-live="polite"
                    ></div>

                    <button
                        type="button"
                        id="cancelChangePassword"
                        class="user-cancel-button"
                    >
                        Cancel
                    </button>

                    <button
                        type="submit"
                        id="changePasswordSaveButton"
                        class="user-save-button"
                    >
                        Change Password
                    </button>

                </div>

            </form>

        </div>`;

    document.body.appendChild(
        modal
    );


    modal.addEventListener(
        "click",
        event => {

            if (
                event.target ===
                modal
            ) {

                closeChangePasswordModal();
            }
        }
    );


    document
        .getElementById(
            "closeChangePassword"
        )
        ?.addEventListener(
            "click",
            closeChangePasswordModal
        );


    document
        .getElementById(
            "cancelChangePassword"
        )
        ?.addEventListener(
            "click",
            closeChangePasswordModal
        );


    document
        .getElementById(
            "changePasswordForm"
        )
        ?.addEventListener(
            "submit",
            changeCurrentUserPassword
        );


    setupPasswordRevealButtons();
}


/* =========================================================
   OPEN CHANGE PASSWORD
========================================================= */

function openChangePasswordModal() {

    const modal =
        document.getElementById(
            "changePasswordModal"
        );


    const form =
        document.getElementById(
            "changePasswordForm"
        );


    const message =
        document.getElementById(
            "changePasswordMessage"
        );


    if (!modal || !form) {
        return;
    }


    form.reset();


    if (message) {

        message.textContent =
            "";

        message.classList.remove(
            "error"
        );
    }


    modal.hidden =
        false;


    setTimeout(
        () => {

            document
                .getElementById(
                    "currentPassword"
                )
                ?.focus();

        },
        0
    );
}


/* =========================================================
   CLOSE CHANGE PASSWORD
========================================================= */

function closeChangePasswordModal() {

    const modal =
        document.getElementById(
            "changePasswordModal"
        );


    if (modal) {

        modal.hidden =
            true;
    }
}


/* =========================================================
   CHANGE CURRENT USER PASSWORD
========================================================= */

async function changeCurrentUserPassword(
    event
) {

    event.preventDefault();


    const currentPassword =
        document.getElementById(
            "currentPassword"
        ).value;


    const newPassword =
        document.getElementById(
            "newPassword"
        ).value;


    const confirmPassword =
        document.getElementById(
            "confirmNewPassword"
        ).value;


    const message =
        document.getElementById(
            "changePasswordMessage"
        );


    const saveButton =
        document.getElementById(
            "changePasswordSaveButton"
        );


    if (newPassword.length < 8) {

        message.textContent =
            "New password must contain at least 8 characters.";

        message.classList.add(
            "error"
        );

        return;
    }


    if (newPassword !== confirmPassword) {

        message.textContent =
            "Passwords do not match.";

        message.classList.add(
            "error"
        );

        return;
    }


    saveButton.disabled =
        true;


    message.textContent =
        "Changing password...";

    message.classList.remove(
        "error"
    );


    try {

        const response =
            await fetch(
                "/api/auth/change-password",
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
                            currentPassword,
                            newPassword
                        })
                }
            );


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.message ||
                "Unable to change password."
            );
        }


        message.textContent =
            "Password changed successfully.";


        message.classList.remove(
            "error"
        );


        document
            .getElementById(
                "changePasswordForm"
            )
            .reset();


        setTimeout(
            closeChangePasswordModal,
            900
        );


    } catch (error) {

        message.textContent =
            error.message;

        message.classList.add(
            "error"
        );

    } finally {

        saveButton.disabled =
            false;
    }
}


/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        setupLoginForm();

        loadCurrentUser();

        setupPasswordRevealButtons();

        injectChangePasswordUI();

    }
);


