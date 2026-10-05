/* =========================================================
   ADMINISTRATOR DASHBOARD
========================================================= */


/* =========================================================
   LOAD DASHBOARD STATISTICS
========================================================= */

async function loadAdminDashboard() {

    try {

        const response =
            await fetch(
                "/api/admin/dashboard",
                {
                    method: "GET",
                    credentials: "same-origin"
                }
            );


        if (response.status === 401) {

            window.location.href =
                "/login.html";

            return;
        }


        if (response.status === 403) {

            window.location.href =
                "/admin-reauth.html?next=/admin-dashboard.html";

            return;
        }


        if (!response.ok) {

            console.error(
                "Unable to load administrator dashboard."
            );

            return;
        }


        const data =
            await response.json();


        if (!data.success) {

            console.error(
                "Unable to load administrator dashboard."
            );

            return;
        }


        const users =
            data.users;

        const tickets =
            data.tickets;


        /* =================================================
           USER STATISTICS
        ================================================== */

        const totalUsers =
            document.getElementById(
                "adminTotalUsers"
            );

        const employeeCount =
            document.getElementById(
                "adminEmployees"
            );

        const supportCount =
            document.getElementById(
                "adminSupport"
            );

        const administratorCount =
            document.getElementById(
                "adminAdministrators"
            );


        if (totalUsers) {

            totalUsers.textContent =
                users.total;
        }


        if (employeeCount) {

            employeeCount.textContent =
                users.employees;
        }


        if (supportCount) {

            supportCount.textContent =
                users.support;
        }


        if (administratorCount) {

            administratorCount.textContent =
                users.administrators;
        }


        /* =================================================
           TICKET STATISTICS
        ================================================== */

        const totalTickets =
            document.getElementById(
                "adminTotalTickets"
            );

        const openTickets =
            document.getElementById(
                "adminOpenTickets"
            );

        const progressTickets =
            document.getElementById(
                "adminProgressTickets"
            );

        const resolvedTickets =
            document.getElementById(
                "adminResolvedTickets"
            );


        if (totalTickets) {

            totalTickets.textContent =
                tickets.total;
        }


        if (openTickets) {

            openTickets.textContent =
                tickets.open;
        }


        if (progressTickets) {

            progressTickets.textContent =
                tickets.inProgress;
        }


        if (resolvedTickets) {

            resolvedTickets.textContent =
                tickets.resolved;
        }


    } catch (error) {

        console.error(
            "Administrator dashboard error:",
            error
        );

    }

}


/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        loadAdminDashboard();


        if (
            typeof startRealtimePolling ===
            "function"
        ) {

            startRealtimePolling(
                loadAdminDashboard,
                {
                    intervalMs: 10000
                }
            );

        }

    }
);