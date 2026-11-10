/* =========================================================
   ADMINISTRATOR USER MANAGEMENT
========================================================= */

let managedUsers = [];

let editingUserId = null;

let adminActionPasswordResolver = null;


/* =========================================================
   API HELPER
========================================================= */

async function adminApiRequest(
    url,
    options = {}
) {

    const response =
        await fetch(
            url,
            {
                credentials: "same-origin",
                ...options
            }
        );


    let data = null;

    try {

        data =
            await response.json();

    } catch (error) {

        data = null;
    }


    if (!response.ok) {

        if (response.status === 401) {

            if (
                data?.code ===
                    "ADMIN_ACTION_PASSWORD_REQUIRED"
                ||
                data?.code ===
                    "ADMIN_ACTION_PASSWORD_INVALID"
            ) {

                throw new Error(
                    data.message ||
                    "Administrator password is required."
                );
            }

            window.location.href =
                "/login.html";

            throw new Error(
                "Authentication required."
            );
        }


        if (response.status === 403) {

            window.location.href =
                "/admin-reauth.html?next=/user-management.html";

            throw new Error(
                "Administrator verification required."
            );
        }


        throw new Error(
            data?.message ||
            "The request could not be completed."
        );
    }


    return data;
}


/* =========================================================
   ADMINISTRATOR ACTION PASSWORD
========================================================= */

function requestAdminActionPassword(
    title = "Confirm Administrator Password"
) {

    const modal =
        document.getElementById(
            "adminActionPasswordModal"
        );

    const titleElement =
        document.getElementById(
            "adminActionPasswordTitle"
        );

    const form =
        document.getElementById(
            "adminActionPasswordForm"
        );

    const passwordInput =
        document.getElementById(
            "adminActionPassword"
        );

    const message =
        document.getElementById(
            "adminActionPasswordMessage"
        );

    if (
        !modal ||
        !titleElement ||
        !form ||
        !passwordInput ||
        !message
    ) {
        return Promise.resolve(null);
    }

    titleElement.textContent = title;
    form.reset();
    message.textContent = "";
    modal.hidden = false;

    setTimeout(
        () => passwordInput.focus(),
        0
    );

    return new Promise(
        resolve => {
            adminActionPasswordResolver = resolve;
        }
    );
}


function closeAdminActionPassword(
    password = null
) {

    const modal =
        document.getElementById(
            "adminActionPasswordModal"
        );

    if (modal) {
        modal.hidden = true;
    }

    const resolver =
        adminActionPasswordResolver;

    adminActionPasswordResolver = null;

    if (resolver) {
        resolver(password);
    }
}


function setupAdminActionPasswordModal() {

    const modal =
        document.getElementById(
            "adminActionPasswordModal"
        );

    const form =
        document.getElementById(
            "adminActionPasswordForm"
        );

    const passwordInput =
        document.getElementById(
            "adminActionPassword"
        );

    const message =
        document.getElementById(
            "adminActionPasswordMessage"
        );


    if (
        !modal ||
        !form ||
        !passwordInput ||
        !message
    ) {
        return;
    }


    form.addEventListener(
        "submit",
        event => {

            event.preventDefault();

            const password =
                passwordInput.value;

            if (!password) {
                message.textContent =
                    "Password is required.";

                passwordInput.focus();

                return;
            }

            closeAdminActionPassword(
                password
            );
        }
    );


    document
        .getElementById(
            "closeAdminActionPassword"
        )
        ?.addEventListener(
            "click",
            () => closeAdminActionPassword()
        );


    document
        .getElementById(
            "cancelAdminActionPassword"
        )
        ?.addEventListener(
            "click",
            () => closeAdminActionPassword()
        );


    modal.addEventListener(
        "click",
        event => {

            if (
                event.target ===
                modal
            ) {
                closeAdminActionPassword();
            }

        }
    );


    document.addEventListener(
        "keydown",
        event => {

            if (
                event.key === "Escape" &&
                !modal.hidden
            ) {
                closeAdminActionPassword();
            }

        }
    );

}


/* =========================================================
   HTML ESCAPING
========================================================= */

function escapeUserHTML(
    value
) {

    const element =
        document.createElement(
            "div"
        );


    element.textContent =
        String(
            value ?? ""
        );


    return element.innerHTML;
}


/* =========================================================
   ROLE CLASS
========================================================= */

function getUserRoleClass(
    role
) {

    if (role === "IT Support") {

        return "support";
    }


    if (role === "Administrator") {

        return "administrator";
    }


    return "employee";
}


/* =========================================================
   LOAD USERS
========================================================= */

async function loadManagedUsers() {

    const data =
        await adminApiRequest(
            "/api/admin/users"
        );


    managedUsers =
        Array.isArray(
            data.users
        )
            ? data.users
            : [];


    renderManagedUsers();
}


/* =========================================================
   LOGIN LOCKOUT MANAGEMENT
========================================================= */

function formatBahrainTimestamp(unixSeconds) {
    const timestamp = Number(unixSeconds);

    if (!Number.isFinite(timestamp) || timestamp <= 0) {
        return "Unknown";
    }

    const date = new Date(timestamp * 1000);

    if (Number.isNaN(date.getTime())) {
        return "Unknown";
    }

    return date.toLocaleString(
        "en-GB",
        {
            dateStyle: "medium",
            timeStyle: "short",
            timeZone: "Asia/Bahrain"
        }
    );
}


async function loadLoginLockouts() {

    const container =
        document.getElementById(
            "loginLockoutsList"
        );

    if (!container) {
        return;
    }

    try {

        const data =
            await adminApiRequest(
                "/api/admin/login-lockouts"
            );

        const lockouts =
            Array.isArray(data.lockouts)
                ? data.lockouts
                : [];

        container.innerHTML = "";

        if (lockouts.length === 0) {

            container.innerHTML =
                '<div class="user-empty-state">' +
                    "There are no active login lockouts." +
                "</div>";

            return;
        }

        lockouts.forEach(
            lockout => {

                const row =
                    document.createElement(
                        "div"
                    );

                row.className =
                    "login-lockout-row";

                const attemptedAt =
                    formatBahrainTimestamp(
                        lockout.lastAttemptAt
                    );

                const lockoutStatus =
                    Number(lockout.lockedUntil) <= 0
                        ? "Indefinite legacy lock"
                        : (
                            "Blocked until: " +
                            formatBahrainTimestamp(
                                lockout.lockedUntil
                            )
                        );

                const lockoutLevel =
                    Number(lockout.lockoutLevel) > 0
                        ? "Lockout level " + Number(lockout.lockoutLevel)
                        : "Legacy lock";

                row.innerHTML =
                    '<div class="login-lockout-details">' +
                        '<div class="login-lockout-title">' +
                            "<strong>" +
                                escapeUserHTML(lockout.target) +
                            "</strong>" +
                            '<span class="login-lockout-type">' +
                                escapeUserHTML(lockout.type) +
                            "</span>" +
                        "</div>" +
                        '<span class="login-lockout-meta">' +
                            "Lockout ID #" +
                            escapeUserHTML(lockout.id) +
                            " · " +
                            escapeUserHTML(lockout.failureCount) +
                            " failed attempts · " +
                            escapeUserHTML(lockoutLevel) +
                            " · " +
                            escapeUserHTML(lockoutStatus) +
                            " · Last attempt: " +
                            escapeUserHTML(attemptedAt) +
                        "</span>" +
                    "</div>" +
                    '<button ' +
                        'type="button" ' +
                        'class="user-action-button danger" ' +
                        'data-login-lockout-unlock="' +
                            escapeUserHTML(lockout.id) +
                        '"' +
                    ">" +
                        "Lift Lockout" +
                    "</button>";

                container.appendChild(row);
            }
        );

        container
            .querySelectorAll(
                "[data-login-lockout-unlock]"
            )
            .forEach(
                button => {

                    button.addEventListener(
                        "click",
                        async () => {

                            const lockoutId =
                                Number(
                                    button.dataset.loginLockoutUnlock
                                );

                            const targetText =
                                button.parentElement
                                    ?.querySelector(
                                        ".login-lockout-title strong"
                                    )
                                    ?.textContent
                                || "this login target";

                            const confirmed =
                                window.confirm(
                                    "Lift the login lockout for " +
                                    targetText +
                                    "? This action will be recorded in the audit log."
                                );

                            if (!confirmed) {
                                return;
                            }

                            const adminPassword =
                                await requestAdminActionPassword(
                                    "Confirm Login Lockout Removal"
                                );

                            if (!adminPassword) {
                                return;
                            }

                            button.disabled = true;
                            button.textContent = "Lifting...";

                            try {

                                await adminApiRequest(
                                    "/api/admin/login-lockouts/" +
                                    encodeURIComponent(lockoutId) +
                                    "/unlock",
                                    {
                                        method: "POST",
                                        headers: {
                                            "Content-Type": "application/json"
                                        },
                                        body: JSON.stringify({
                                            adminPassword
                                        })
                                    }
                                );

                                await loadLoginLockouts();

                                window.alert(
                                    "Login lockout lifted successfully."
                                );

                            } catch (error) {

                                window.alert(
                                    error.message
                                );

                                button.disabled = false;
                                button.textContent = "Lift Lockout";
                            }
                        }
                    );
                }
            );

    } catch (error) {

        container.innerHTML =
            '<div class="user-empty-state">' +
                escapeUserHTML(error.message) +
            "</div>";
    }
}


/* =========================================================
   FILTER USERS
========================================================= */

function getFilteredManagedUsers() {

    const searchInput =
        document.getElementById(
            "userManagementSearch"
        );


    const roleFilter =
        document.getElementById(
            "userManagementFilter"
        );


    const searchValue =
        searchInput
            ? searchInput.value
                .toLowerCase()
                .trim()
            : "";


    const roleValue =
        roleFilter
            ? roleFilter.value
            : "all";


    return managedUsers.filter(
        user => {

            const searchableText =
                [
                    user.username,
                    user.email,
                    user.role,
                    user.office,
                    user.officeLocation,
                    user.phoneNumber
                ]
                    .filter(
                        value =>
                            value !== null &&
                            value !== undefined
                    )
                    .join(" ")
                    .toLowerCase();


            const matchesSearch =
                searchValue === "" ||
                searchableText.includes(
                    searchValue
                );


            let matchesFilter =
                true;


            if (roleValue === "active") {

                matchesFilter =
                    user.isActive === true;

            } else if (roleValue === "disabled") {

                matchesFilter =
                    user.isActive === false;

            } else if (roleValue !== "all") {

                matchesFilter =
                    user.role === roleValue;
            }


            return (
                matchesSearch &&
                matchesFilter
            );
        }
    );
}


/* =========================================================
   OFFICE DISPLAY
========================================================= */

function getOfficeDisplay(
    user
) {

    const office =
        user.office?.trim();


    const location =
        user.officeLocation?.trim();


    if (!office && !location) {

        return {
            title: "Not assigned",
            subtitle: ""
        };
    }


    return {
        title: office || "Office",
        subtitle: location || ""
    };
}


/* =========================================================
   RENDER USERS
========================================================= */

function renderManagedUsers() {

    const container =
        document.getElementById(
            "userManagementList"
        );


    if (!container) {
        return;
    }


    const filteredUsers =
        getFilteredManagedUsers();


    container.innerHTML =
        "";


    if (filteredUsers.length === 0) {

        container.innerHTML =
            '<div class="user-empty-state">' +
                "No users match your search or filter." +
            "</div>";

        return;
    }


    filteredUsers.forEach(
        user => {

            const row =
                document.createElement(
                    "div"
                );


            row.className =
                "user-table-row";


            const office =
                getOfficeDisplay(
                    user
                );


            const roleClass =
                getUserRoleClass(
                    user.role
                );


            const statusClass =
                user.isActive
                    ? "active"
                    : "disabled";


            const statusText =
                user.isActive
                    ? "Active"
                    : "Disabled";


            const ownAccount =
                Number(user.id) ===
                Number(window.currentAdminUserId);


            const officeTitleClass =
                office.title === "Not assigned"
                    ? "user-office-empty"
                    : "";


            const officeSubtitle =
                office.subtitle
                    ? (
                        '<span>' +
                            escapeUserHTML(
                                office.subtitle
                            ) +
                        "</span>"
                    )
                    : "";


            const actions =
                ownAccount
                    ? (
                        '<button ' +
                            'type="button" ' +
                            'class="user-action-button" ' +
                            'disabled' +
                        ">" +
                            "Current account" +
                        "</button>"
                    )
                    : (
                        '<button ' +
                            'type="button" ' +
                            'class="user-action-button ' +
                                (
                                    user.isActive
                                        ? "danger"
                                        : "success"
                                ) +
                            '" ' +
                            'data-action="status" ' +
                            'data-user-id="' +
                                escapeUserHTML(user.id) +
                            '"' +
                        ">" +
                            (
                                user.isActive
                                    ? "Disable"
                                    : "Activate"
                            ) +
                        "</button>"
                    );


            row.innerHTML =
                '<div class="user-name-cell">' +
                    "<strong>" +
                        escapeUserHTML(
                            user.username
                        ) +
                    "</strong>" +
                    '<span class="user-id-text">' +
                        "ID " +
                        escapeUserHTML(
                            user.id
                        ) +
                    "</span>" +
                "</div>" +

                '<div class="user-email-cell">' +
                    escapeUserHTML(
                        user.email
                    ) +
                "</div>" +

                '<div class="user-role-cell">' +
                    '<span class="user-role-badge ' +
                        roleClass +
                    '">' +
                        escapeUserHTML(
                            user.role
                        ) +
                    "</span>" +
                "</div>" +

                '<div class="user-office-cell">' +
                    '<strong class="' +
                        officeTitleClass +
                    '">' +
                        escapeUserHTML(
                            office.title
                        ) +
                    "</strong>" +
                    officeSubtitle +
                "</div>" +

                "<div>" +
                    '<span class="user-status-badge ' +
                        statusClass +
                    '">' +
                        statusText +
                    "</span>" +
                "</div>" +

                '<div class="user-actions">' +

                    '<button ' +
                        'type="button" ' +
                        'class="user-action-button primary" ' +
                        'data-action="edit" ' +
                        'data-user-id="' +
                            escapeUserHTML(user.id) +
                        '"' +
                    ">" +
                        "Edit" +
                    "</button>" +

                    '<button ' +
                        'type="button" ' +
                        'class="user-action-button" ' +
                        'data-action="reset-password" ' +
                        'data-user-id="' +
                            escapeUserHTML(user.id) +
                        '"' +
                    ">" +
                        "Password" +
                    "</button>" +

                    actions +

                "</div>";


            container.appendChild(
                row
            );
        }
    );


    bindUserRowActions();
}


/* =========================================================
   USER ROW ACTIONS
========================================================= */

function bindUserRowActions() {

    const buttons =
        document.querySelectorAll(
            "[data-action][data-user-id]"
        );


    buttons.forEach(
        button => {

            if (
                button.dataset.bound ===
                "true"
            ) {

                return;
            }


            button.dataset.bound =
                "true";


            button.addEventListener(
                "click",
                async () => {

                    const action =
                        button.dataset.action;


                    const userId =
                        Number(
                            button.dataset.userId
                        );


                    const user =
                        managedUsers.find(
                            item =>
                                Number(item.id) ===
                                userId
                        );


                    if (!user) {
                        return;
                    }


                    if (action === "edit") {

                        openUserEditor(
                            user
                        );


                    } else if (
                        action ===
                        "reset-password"
                    ) {

                        openResetPasswordModal(
                            user
                        );


                    } else if (
                        action ===
                        "status"
                    ) {

                        await toggleUserStatus(
                            user
                        );
                    }

                }
            );
        }
    );
}


/* =========================================================
   USER EDIT MODAL
========================================================= */

function openUserEditor(
    user = null
) {

    const modal =
        document.getElementById(
            "userEditorModal"
        );


    const form =
        document.getElementById(
            "userEditorForm"
        );


    const title =
        document.getElementById(
            "userEditorTitle"
        );


    const description =
        document.getElementById(
            "userEditorDescription"
        );


    const passwordField =
        document.getElementById(
            "userPasswordField"
        );


    const passwordInput =
        document.getElementById(
            "userPassword"
        );


    const message =
        document.getElementById(
            "userEditorMessage"
        );


    if (
        !modal ||
        !form
    ) {

        return;
    }


    editingUserId =
        user
            ? Number(user.id)
            : null;


    form.reset();


    setUserMessage(
        message,
        ""
    );


    const username =
        document.getElementById(
            "userUsername"
        );


    const email =
        document.getElementById(
            "userEmailAddress"
        );


    const role =
        document.getElementById(
            "userRole"
        );


    const phoneNumber =
        document.getElementById(
            "userPhoneNumber"
        );


    const office =
        document.getElementById(
            "userOffice"
        );


    const officeLocation =
        document.getElementById(
            "userOfficeLocation"
        );


    if (user) {

        title.textContent =
            "Edit User";


        description.textContent =
            "Update the user's account and office information.";


        passwordField.hidden =
            true;


        passwordInput.required =
            false;


        username.value =
            user.username || "";


        email.value =
            user.email || "";


        role.value =
            user.role || "Employee";


        phoneNumber.value =
            user.phoneNumber || "";


        office.value =
            user.office || "";


        officeLocation.value =
            user.officeLocation || "";


    } else {

        title.textContent =
            "Create User";


        description.textContent =
            "Create a new helpdesk account.";


        passwordField.hidden =
            false;


        passwordInput.required =
            true;


        role.value =
            "Employee";
    }


    modal.hidden =
        false;


    setTimeout(
        () => {

            username.focus();

        },
        0
    );
}


/* =========================================================
   CLOSE USER EDITOR
========================================================= */

function closeUserEditor() {

    const modal =
        document.getElementById(
            "userEditorModal"
        );


    if (modal) {

        modal.hidden =
            true;
    }


    editingUserId =
        null;
}


/* =========================================================
   SAVE USER
========================================================= */

async function saveUser(
    event
) {

    event.preventDefault();


    const message =
        document.getElementById(
            "userEditorMessage"
        );


    const saveButton =
        document.getElementById(
            "userEditorSaveButton"
        );


    const username =
        document.getElementById(
            "userUsername"
        ).value.trim();


    const email =
        document.getElementById(
            "userEmailAddress"
        ).value.trim();


    const password =
        document.getElementById(
            "userPassword"
        ).value;


    const role =
        document.getElementById(
            "userRole"
        ).value;


    const phoneNumber =
        document.getElementById(
            "userPhoneNumber"
        ).value.trim();


    const office =
        document.getElementById(
            "userOffice"
        ).value.trim();


    const officeLocation =
        document.getElementById(
            "userOfficeLocation"
        ).value.trim();


    const isCreate =
        editingUserId === null;


    if (
        isCreate &&
        password.length < 8
    ) {

        setUserMessage(
            message,
            "Password must contain at least 8 characters.",
            true
        );

        return;
    }


    const adminPassword =
        await requestAdminActionPassword(
            isCreate
                ? "Confirm User Creation"
                : "Confirm User Changes"
        );


    if (!adminPassword) {
        return;
    }


    const payload = {
        username,
        email,
        role,
        phoneNumber,
        office,
        officeLocation,
        adminPassword
    };


    if (isCreate) {

        payload.password =
            password;
    }


    saveButton.disabled =
        true;


    setUserMessage(
        message,
        "Saving..."
    );


    try {

        const url =
            isCreate
                ? "/api/admin/users"
                : (
                    "/api/admin/users/" +
                    encodeURIComponent(
                        editingUserId
                    )
                );


        const method =
            isCreate
                ? "POST"
                : "PATCH";


        await adminApiRequest(
            url,
            {
                method,

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body:
                    JSON.stringify(
                        payload
                    )
            }
        );


        closeUserEditor();


        await loadManagedUsers();


    } catch (error) {

        setUserMessage(
            message,
            error.message,
            true
        );

    } finally {

        saveButton.disabled =
            false;
    }
}


/* =========================================================
   USER STATUS
========================================================= */

async function toggleUserStatus(
    user
) {

    const action =
        user.isActive
            ? "disable"
            : "activate";


    const confirmed =
        window.confirm(
            "Are you sure you want to " +
            action +
            " the account for '" +
            user.username +
            "'?"
        );


    if (!confirmed) {
        return;
    }


    const adminPassword =
        await requestAdminActionPassword(
            user.isActive
                ? "Confirm Account Disable"
                : "Confirm Account Activation"
        );


    if (!adminPassword) {
        return;
    }


    try {

        await adminApiRequest(
            "/api/admin/users/" +
            encodeURIComponent(
                user.id
            ) +
            "/status",
            {
                method: "PATCH",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body:
                    JSON.stringify({
                        isActive:
                            !user.isActive,
                        adminPassword
                    })
            }
        );


        await loadManagedUsers();


    } catch (error) {

        window.alert(
            error.message
        );
    }
}


/* =========================================================
   RESET PASSWORD MODAL
========================================================= */

function openResetPasswordModal(
    user
) {

    const modal =
        document.getElementById(
            "resetPasswordModal"
        );


    const title =
        document.getElementById(
            "resetPasswordTitle"
        );


    const form =
        document.getElementById(
            "resetPasswordForm"
        );


    const message =
        document.getElementById(
            "resetPasswordMessage"
        );


    const userId =
        document.getElementById(
            "resetPasswordUserId"
        );


    if (
        !modal ||
        !form
    ) {

        return;
    }


    title.textContent =
        "Reset Password — " +
        user.username;


    form.reset();


    setUserMessage(
        message,
        ""
    );


    userId.value =
        user.id;


    modal.hidden =
        false;


    setTimeout(
        () => {

            document
                .getElementById(
                    "resetPassword"
                )
                ?.focus();

        },
        0
    );
}


/* =========================================================
   CLOSE RESET PASSWORD MODAL
========================================================= */

function closeResetPasswordModal() {

    const modal =
        document.getElementById(
            "resetPasswordModal"
        );


    if (modal) {

        modal.hidden =
            true;
    }
}


/* =========================================================
   RESET PASSWORD
========================================================= */

async function resetManagedUserPassword(
    event
) {

    event.preventDefault();


    const password =
        document.getElementById(
            "resetPassword"
        ).value;


    const confirmPassword =
        document.getElementById(
            "resetPasswordConfirm"
        ).value;


    const userId =
        document.getElementById(
            "resetPasswordUserId"
        ).value;


    const message =
        document.getElementById(
            "resetPasswordMessage"
        );


    const saveButton =
        document.getElementById(
            "resetPasswordSaveButton"
        );


    if (password.length < 8) {

        setUserMessage(
            message,
            "Password must contain at least 8 characters.",
            true
        );

        return;
    }


    if (password !== confirmPassword) {

        setUserMessage(
            message,
            "Passwords do not match.",
            true
        );

        return;
    }


    const adminPassword =
        await requestAdminActionPassword(
            "Confirm Password Reset"
        );


    if (!adminPassword) {
        return;
    }


    saveButton.disabled =
        true;


    setUserMessage(
        message,
        "Resetting password..."
    );


    try {

        await adminApiRequest(
            "/api/admin/users/" +
            encodeURIComponent(
                userId
            ) +
            "/reset-password",
            {
                method: "POST",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body:
                    JSON.stringify({
                        password,
                        adminPassword
                    })
            }
        );


        closeResetPasswordModal();


        window.alert(
            "Password reset successfully."
        );


    } catch (error) {

        setUserMessage(
            message,
            error.message,
            true
        );

    } finally {

        saveButton.disabled =
            false;
    }
}


/* =========================================================
   FORM MESSAGE
========================================================= */

function setUserMessage(
    element,
    message,
    isError = false
) {

    if (!element) {
        return;
    }


    element.textContent =
        message;


    element.classList.toggle(
        "error",
        isError
    );
}


/* =========================================================
   MODAL EVENTS
========================================================= */

function setupUserManagementModals() {

    setupAdminActionPasswordModal();


    const userModal =
        document.getElementById(
            "userEditorModal"
        );


    const resetModal =
        document.getElementById(
            "resetPasswordModal"
        );


    document
        .getElementById(
            "closeUserEditor"
        )
        ?.addEventListener(
            "click",
            closeUserEditor
        );


    document
        .getElementById(
            "cancelUserEditor"
        )
        ?.addEventListener(
            "click",
            closeUserEditor
        );


    document
        .getElementById(
            "closeResetPassword"
        )
        ?.addEventListener(
            "click",
            closeResetPasswordModal
        );


    document
        .getElementById(
            "cancelResetPassword"
        )
        ?.addEventListener(
            "click",
            closeResetPasswordModal
        );


    userModal?.addEventListener(
        "click",
        event => {

            if (
                event.target ===
                userModal
            ) {

                closeUserEditor();
            }
        }
    );


    resetModal?.addEventListener(
        "click",
        event => {

            if (
                event.target ===
                resetModal
            ) {

                closeResetPasswordModal();
            }
        }
    );


    document.addEventListener(
        "keydown",
        event => {

            if (event.key !== "Escape") {
                return;
            }


            if (
                userModal &&
                !userModal.hidden
            ) {

                closeUserEditor();
            }


            if (
                resetModal &&
                !resetModal.hidden
            ) {

                closeResetPasswordModal();
            }
        }
    );
}


/* =========================================================
   CURRENT ADMIN
========================================================= */

async function loadCurrentAdminId() {

    try {

        const data =
            await adminApiRequest(
                "/api/auth/me"
            );


        window.currentAdminUserId =
            data.user.id;


    } catch (error) {

        console.error(
            "Unable to identify administrator:",
            error
        );
    }
}


/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    async () => {

        const list =
            document.getElementById(
                "userManagementList"
            );


        if (!list) {
            return;
        }


        document
            .getElementById(
                "userManagementSearch"
            )
            ?.addEventListener(
                "input",
                renderManagedUsers
            );


        document
            .getElementById(
                "userManagementFilter"
            )
            ?.addEventListener(
                "change",
                renderManagedUsers
            );


        document
            .getElementById(
                "addUserButton"
            )
            ?.addEventListener(
                "click",
                () => openUserEditor()
            );


        document
            .getElementById(
                "userEditorForm"
            )
            ?.addEventListener(
                "submit",
                saveUser
            );


        document
            .getElementById(
                "resetPasswordForm"
            )
            ?.addEventListener(
                "submit",
                resetManagedUserPassword
            );


        setupUserManagementModals();

        document
            .getElementById("refreshLoginLockoutsButton")
            ?.addEventListener(
                "click",
                loadLoginLockouts
            );

        await loadCurrentAdminId();


        try {

            await loadManagedUsers();
            await loadLoginLockouts();


            if (
                typeof startRealtimePolling ===
                "function"
            ) {

                startRealtimePolling(
                    async () => {

                        const modalIds = [
                            "userEditorModal",
                            "resetPasswordModal",
                            "adminActionPasswordModal"
                        ];

                        const modalOpen =
                            modalIds.some(
                                id => {

                                    const modal =
                                        document.getElementById(
                                            id
                                        );

                                    return modal &&
                                        !modal.hidden;

                                }
                            );

                        if (modalOpen) {
                            return;
                        }

                        await loadManagedUsers();
                        await loadLoginLockouts();

                    },
                    {
                        intervalMs: 10000
                    }
                );

            }

        } catch (error) {

            console.error(
                "Unable to load users:",
                error
            );


            const listElement =
                document.getElementById(
                    "userManagementList"
                );


            if (listElement) {

                listElement.innerHTML =
                    '<div class="user-empty-state">' +
                        escapeUserHTML(
                            error.message
                        ) +
                    "</div>";
            }
        }
    }
);
