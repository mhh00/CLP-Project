/* =========================================================
   DASHBOARD
========================================================= */

function renderDashboard(
    tickets = dashboardTickets
) {

    dashboardTickets =
        tickets;


    updateStatistics(
        dashboardTickets
    );


    const container =
        document.getElementById(
            "recentTickets"
        );


    if (!container) {
        return;
    }


    const filteredTickets =
        filterEmployeeTickets(
            dashboardTickets
        );


    const totalPages =
        Math.max(
            1,
            Math.ceil(
                filteredTickets.length /
                dashboardPagination.pageSize
            )
        );


    if (
        dashboardPagination.currentPage >
        totalPages
    ) {

        dashboardPagination.currentPage =
            totalPages;
    }


    const startIndex =
        (
            dashboardPagination.currentPage -
            1
        ) *
        dashboardPagination.pageSize;


    const pageTickets =
        filteredTickets.slice(
            startIndex,
            startIndex +
            dashboardPagination.pageSize
        );


    container.innerHTML =
        "";


    pageTickets.forEach(
        ticket => {

            const row =
                document.createElement(
                    "a"
                );


            row.href =
                `ticket-details.html?id=${encodeURIComponent(
                    ticket.id
                )}`;


            row.className =
                "ticket-row";


            const priorityClass =
                String(
                    ticket.priority || ""
                ).toLowerCase();


            let statusClass =
                "open";


            if (
                ticket.status ===
                "In Progress"
            ) {

                statusClass =
                    "progress";
            }


            if (
                ticket.status ===
                "Resolved"
            ) {

                statusClass =
                    "resolved";

            if (
                ticket.status ===
                "Closed"
            ) {

                statusClass =
                    "closed";
            }
            }


            row.innerHTML = `

                <div class="support-ticket-id">
                    #${escapeHTML(ticket.id)}
                </div>


                <div class="support-ticket-subject">

                    <strong>
                        ${escapeHTML(
                            ticket.title
                        )}
                    </strong>

                    <span class="support-ticket-creator">
                        ${escapeHTML(
                            ticket.creator ||
                            "Unknown User"
                        )}
                    </span>

                    <span>
                        ${escapeHTML(
                            ticket.category
                        )}
                    </span>

                </div>


                <div>

                    <span class="support-priority ${priorityClass}">
                        ${escapeHTML(
                            ticket.priority
                        )}
                    </span>

                </div>


                <div>

                    <span class="support-status ${statusClass}">
                        ${escapeHTML(
                            ticket.status
                        )}
                    </span>

                </div>


                <div class="support-assigned">

                    ${escapeHTML(
                        ticket.assignedAgent ||
                        "Not Assigned"
                    )}

                </div>


                <div class="support-date">

                    ${escapeHTML(
                        ticket.date
                    )}

                </div>

            `;

            container.appendChild(
                row
            );
        }
    );


    const noTickets =
        document.getElementById(
            "noTickets"
        );


    if (noTickets) {

        noTickets.hidden =
            filteredTickets.length !== 0;
    }


    renderPagination(
        "dashboardPagination",
        dashboardPagination,
        filteredTickets.length,
        () => {

            renderDashboard(
                dashboardTickets
            );

        }
    );
}


/* =========================================================
   MY TICKETS
========================================================= */

async function renderMyTickets(
    tickets = myTickets
) {

    myTickets =
        tickets;


    const container =
        document.getElementById(
            "ticketsList"
        );


    if (!container) {
        return;
    }


    const noTickets =
        document.getElementById(
            "noTickets"
        );


    const filteredTickets =
        filterEmployeeTickets(
            myTickets
        );


    updateStatistics(
        myTickets
    );


    const totalPages =
        Math.max(
            1,
            Math.ceil(
                filteredTickets.length /
                myTicketsPagination.pageSize
            )
        );


    if (
        myTicketsPagination.currentPage >
        totalPages
    ) {

        myTicketsPagination.currentPage =
            totalPages;
    }


    const startIndex =
        (
            myTicketsPagination.currentPage -
            1
        ) *
        myTicketsPagination.pageSize;


    const pageTickets =
        filteredTickets.slice(
            startIndex,
            startIndex +
            myTicketsPagination.pageSize
        );


    container.innerHTML =
        "";


    pageTickets.forEach(
        ticket => {

            const row =
                document.createElement(
                    "a"
                );


            row.href =
                `ticket-details.html?id=${encodeURIComponent(
                    ticket.id
                )}`;


            row.className =
                "my-ticket-row";


            const priorityClass =
                String(
                    ticket.priority || ""
                ).toLowerCase();


            let statusClass =
                "open";


            if (
                ticket.status ===
                "In Progress"
            ) {

                statusClass =
                    "progress";
            }


            if (
                ticket.status ===
                "Resolved"
            ) {

                statusClass =
                    "resolved";

            if (
                ticket.status ===
                "Closed"
            ) {

                statusClass =
                    "closed";
            }
            }


            const description =
                ticket.description || "";


            row.innerHTML = `

                <div class="ticket-number">
                    #${escapeHTML(ticket.id)}
                </div>

                <div class="my-ticket-subject">

                    <strong>
                        ${escapeHTML(ticket.title)}
                    </strong>

                    <span class="support-ticket-creator">
                        ${escapeHTML(
                            ticket.creator ||
                            "Unknown User"
                        )}
                    </span>

                    <span>
                        ${escapeHTML(ticket.category)}
                    </span>

                </div>

                <div class="my-ticket-priority ${priorityClass}">
                    ${escapeHTML(ticket.priority)}
                </div>

                <div>

                    <span class="my-ticket-status ${statusClass}">
                        ${escapeHTML(ticket.status)}
                    </span>

                </div>

                <div class="support-assigned">

                    ${escapeHTML(
                        ticket.assignedAgent ||
                        "Not Assigned"
                    )}

                </div>

                <div class="my-ticket-date">
                    ${escapeHTML(ticket.date)}
                </div>

            `;


            container.appendChild(
                row
            );
        }
    );


    if (noTickets) {

        noTickets.hidden =
            filteredTickets.length !== 0;
    }


    renderPagination(
        "ticketsPagination",
        myTicketsPagination,
        filteredTickets.length,
        () => {

            renderMyTickets(
                myTickets
            );

        }
    );
}


/* =========================================================
   SETUP DASHBOARD FILTERS
========================================================= */

async function setupDashboard() {

    const container =
        document.getElementById(
            "recentTickets"
        );


    if (!container) {
        return;
    }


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


    const applyFilters =
        () => {

            dashboardPagination.currentPage =
                1;


            renderDashboard(
                dashboardTickets
            );
        };


    if (searchInput) {

        searchInput.addEventListener(
            "input",
            applyFilters
        );
    }


    if (statusFilter) {

        statusFilter.addEventListener(
            "change",
            applyFilters
        );
    }


    if (priorityFilter) {

        priorityFilter.addEventListener(
            "change",
            applyFilters
        );
    }


    try {

        dashboardTickets =
            await getTickets();


        dashboardPagination.currentPage =
            1;


        renderDashboard(
            dashboardTickets
        );


        if (
            typeof startRealtimePolling ===
            "function"
        ) {

            startRealtimePolling(
                async () => {

                    dashboardTickets =
                        await getTickets();

                    renderDashboard(
                        dashboardTickets
                    );

                },
                {
                    intervalMs: 5000
                }
            );

        }


    } catch (error) {

        console.error(
            "Unable to load dashboard:",
            error
        );


        alert(
            error.message
        );
    }
}



/* =========================================================
   SETUP MY TICKETS
========================================================= */

async function setupMyTickets() {

    const container =
        document.getElementById(
            "ticketsList"
        );


    if (!container) {
        return;
    }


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


    const applyFilters =
        () => {

            myTicketsPagination.currentPage =
                1;


            renderMyTickets(
                myTickets
            );
        };


    if (searchInput) {

        searchInput.addEventListener(
            "input",
            applyFilters
        );
    }


    if (statusFilter) {

        statusFilter.addEventListener(
            "change",
            applyFilters
        );
    }


    if (priorityFilter) {

        priorityFilter.addEventListener(
            "change",
            applyFilters
        );
    }


    try {

        myTickets =
            await getTickets();


        myTicketsPagination.currentPage =
            1;


        renderMyTickets(
            myTickets
        );


        if (
            typeof startRealtimePolling ===
            "function"
        ) {

            startRealtimePolling(
                async () => {

                    myTickets =
                        await getTickets();

                    renderMyTickets(
                        myTickets
                    );

                },
                {
                    intervalMs: 5000
                }
            );

        }


    } catch (error) {

        console.error(
            "Unable to load My Tickets:",
            error
        );


        alert(
            error.message
        );
    }
}



