/* =========================================================
   SECURE IT HELPDESK - DATABASE FRONTEND
========================================================= */


/* =========================================================
   PAGINATION
========================================================= */

const dashboardPagination = {
    currentPage: 1,
    pageSize: 5
};


const myTicketsPagination = {
    currentPage: 1,
    pageSize: 5
};


let dashboardTickets = [];


let myTickets = [];


let currentTicketUser = null;


/* =========================================================
   API REQUEST
========================================================= */

async function apiRequest(
    url,
    options = {}
) {

    const requestOptions = {
        credentials: "same-origin",
        ...options
    };


    const response =
        await fetch(
            url,
            requestOptions
        );


    if (
        response.status ===
        401
    ) {

        window.location.href =
            "/login.html";

        return null;
    }


    let data = null;


    try {

        data =
            await response.json();

    } catch (error) {

        data = null;
    }


    if (!response.ok) {

        const message =
            data?.message ||
            "An unexpected server error occurred.";


        throw new Error(
            message
        );
    }


    return data;
}


/* =========================================================
   LOAD TICKETS
========================================================= */

async function getTickets() {

    const data =
        await apiRequest(
            "/api/tickets"
        );


    if (!data) {
        return [];
    }


    return data.tickets || [];
}


/* =========================================================
   EMPLOYEE TICKET FILTERING
========================================================= */

function filterEmployeeTickets(
    tickets
) {

    const searchInput =
        document.getElementById(
            "ticketSearch"
        );


    const statusFilter =
        document.getElementById(
            "statusFilter"
        );


    const priorityFilter =
        document.getElementById(
            "priorityFilter"
        );


    const searchValue =
        searchInput
            ? searchInput.value
                .toLowerCase()
                .trim()
            : "";


    const statusValue =
        statusFilter
            ? statusFilter.value
            : "all";


    const priorityValue =
        priorityFilter
            ? priorityFilter.value
            : "all";


    return tickets.filter(
        ticket => {

            const searchableText =
                [
                    ticket.id,
                    ticket.title,
                    ticket.category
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


            const ticketStatus =
                ticket.status ===
                "In Progress"

                    ? "progress"

                    : String(
                        ticket.status || ""
                    ).toLowerCase();


            const ticketPriority =
                String(
                    ticket.priority || ""
                ).toLowerCase();


            const matchesStatus =
                statusValue === "all" ||
                ticketStatus ===
                    statusValue;


            const matchesPriority =
                priorityValue === "all" ||
                ticketPriority ===
                    priorityValue;


            return (
                matchesSearch &&
                matchesStatus &&
                matchesPriority
            );
        }
    );
}


/* =========================================================
   STATISTICS
========================================================= */

function getTicketStatistics(
    tickets
) {

    return {

        total:
            tickets.length,

        open:
            tickets.filter(
                ticket =>
                    ticket.status === "Open"
            ).length,

        progress:
            tickets.filter(
                ticket =>
                    ticket.status ===
                    "In Progress"
            ).length,

        resolved:
            tickets.filter(
                ticket =>
                    ticket.status === "Resolved"
            ).length

    };
}


function updateStatistics(
    tickets
) {

    const stats =
        getTicketStatistics(
            tickets
        );


    const dashboardTotal =
        document.getElementById(
            "dashboardTotal"
        );


    const dashboardOpen =
        document.getElementById(
            "dashboardOpen"
        );


    const dashboardProgress =
        document.getElementById(
            "dashboardProgress"
        );


    const dashboardResolved =
        document.getElementById(
            "dashboardResolved"
        );


    const ticketsTotal =
        document.getElementById(
            "ticketsTotal"
        );


    const ticketsOpen =
        document.getElementById(
            "ticketsOpen"
        );


    const ticketsProgress =
        document.getElementById(
            "ticketsProgress"
        );


    const ticketsResolved =
        document.getElementById(
            "ticketsResolved"
        );


    if (dashboardTotal) {

        dashboardTotal.textContent =
            stats.total;
    }


    if (dashboardOpen) {

        dashboardOpen.textContent =
            stats.open;
    }


    if (dashboardProgress) {

        dashboardProgress.textContent =
            stats.progress;
    }


    if (dashboardResolved) {

        dashboardResolved.textContent =
            stats.resolved;
    }


    if (ticketsTotal) {

        ticketsTotal.textContent =
            stats.total;
    }


    if (ticketsOpen) {

        ticketsOpen.textContent =
            stats.open;
    }


    if (ticketsProgress) {

        ticketsProgress.textContent =
            stats.progress;
    }


    if (ticketsResolved) {

        ticketsResolved.textContent =
            stats.resolved;
    }
}


/* =========================================================
   PAGINATION CONTROLS
========================================================= */

function renderPagination(
    containerId,
    pagination,
    totalItems,
    renderFunction
) {

    const container =
        document.getElementById(
            containerId
        );


    if (!container) {
        return;
    }


    if (totalItems === 0) {

        container.innerHTML =
            "";

        return;
    }


    const totalPages =
        Math.ceil(
            totalItems /
            pagination.pageSize
        );


    if (
        pagination.currentPage >
        totalPages
    ) {

        pagination.currentPage =
            totalPages;
    }


    container.innerHTML = `

        <div class="pagination-wrapper">

            <div class="pagination-size">

                <span>
                    Show
                </span>

                <select class="pagination-select">

                    <option value="5">
                        5
                    </option>

                    <option value="10">
                        10
                    </option>

                    <option value="20">
                        20
                    </option>

                </select>

                <span>
                    tickets per page
                </span>

            </div>


            <div class="pagination-pages">

                <button
                    type="button"
                    class="pagination-button previous-button"
                    ${pagination.currentPage === 1 ? "disabled" : ""}
                >
                    ← Previous
                </button>

                <div class="pagination-number-list"></div>

                <button
                    type="button"
                    class="pagination-button next-button"
                    ${pagination.currentPage === totalPages ? "disabled" : ""}
                >
                    Next →
                </button>

            </div>

        </div>

    `;


    const select =
        container.querySelector(
            ".pagination-select"
        );


    select.value =
        String(
            pagination.pageSize
        );


    select.addEventListener(
        "change",
        () => {

            pagination.pageSize =
                parseInt(
                    select.value,
                    10
                );


            pagination.currentPage =
                1;


            renderFunction();
        }
    );


    const numberList =
        container.querySelector(
            ".pagination-number-list"
        );


    for (
        let page = 1;
        page <= totalPages;
        page++
    ) {

        const button =
            document.createElement(
                "button"
            );


        button.type =
            "button";


        button.className =
            "pagination-number";


        if (
            page ===
            pagination.currentPage
        ) {

            button.classList.add(
                "active"
            );
        }


        button.textContent =
            page;


        button.addEventListener(
            "click",
            () => {

                pagination.currentPage =
                    page;


                renderFunction();
            }
        );


        numberList.appendChild(
            button
        );
    }


    const previousButton =
        container.querySelector(
            ".previous-button"
        );


    const nextButton =
        container.querySelector(
            ".next-button"
        );


    previousButton.addEventListener(
        "click",
        () => {

            if (
                pagination.currentPage >
                1
            ) {

                pagination.currentPage--;

                renderFunction();
            }
        }
    );


    nextButton.addEventListener(
        "click",
        () => {

            if (
                pagination.currentPage <
                totalPages
            ) {

                pagination.currentPage++;

                renderFunction();
            }
        }
    );
}




/* =========================================================
   SHARED SECURITY HELPER
========================================================= */

function escapeHTML(
    value
) {

    const element =
        document.createElement(
            "div"
        );


    element.textContent =
        String(value);


    return element.innerHTML;
}


