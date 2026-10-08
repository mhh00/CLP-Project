/* =========================================================
   IT SUPPORT DASHBOARD
========================================================= */

const supportPagination = {
    currentPage: 1,
    pageSize: 10
};


/* =========================================================
   SUPPORT DASHBOARD STATE
========================================================= */

let supportTickets = [];


/* =========================================================
   SUPPORT STATUS CLASS
========================================================= */

function getSupportStatusClass(
    status
) {

    if (
        status === "In Progress"
    ) {

        return "progress";
    }


    if (
        status === "Resolved"
    ) {

        return "resolved";
    }

    if (
        status === "Closed"
    ) {

        return "closed";
    }


    return "open";
}


/* =========================================================
   SUPPORT STATISTICS
========================================================= */

function updateSupportStatistics(
    tickets
) {

    const total =
        document.getElementById(
            "supportTotal"
        );


    const open =
        document.getElementById(
            "supportOpen"
        );


    const progress =
        document.getElementById(
            "supportProgress"
        );


    const resolved =
        document.getElementById(
            "supportResolved"
        );


    if (total) {

        total.textContent =
            tickets.length;
    }


    if (open) {

        open.textContent =
            tickets.filter(
                ticket =>
                    ticket.status === "Open"
            ).length;
    }


    if (progress) {

        progress.textContent =
            tickets.filter(
                ticket =>
                    ticket.status ===
                    "In Progress"
            ).length;
    }


    if (resolved) {

        resolved.textContent =
            tickets.filter(
                ticket =>
                    ticket.status ===
                    "Resolved"
            ).length;
    }
}


/* =========================================================
   FILTER SUPPORT TICKETS
========================================================= */

function getFilteredSupportTickets() {

    const searchInput =
        document.getElementById(
            "supportSearch"
        );


    const statusFilter =
        document.getElementById(
            "supportStatusFilter"
        );


    const priorityFilter =
        document.getElementById(
            "supportPriorityFilter"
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


    return supportTickets.filter(
        ticket => {

            const searchableText =
                [
                    ticket.id,
                    ticket.title,
                    ticket.category,
                    ticket.creator,
                    ticket.creatorEmail,
                    ticket.assignedAgent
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


            const statusClass =
                getSupportStatusClass(
                    ticket.status
                );


            const priorityClass =
                String(
                    ticket.priority || ""
                ).toLowerCase();


            const matchesStatus =
                statusValue === "all" ||
                statusClass === statusValue;


            const matchesPriority =
                priorityValue === "all" ||
                priorityClass ===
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
   RENDER SUPPORT DASHBOARD
========================================================= */

function renderSupportDashboard() {

    const container =
        document.getElementById(
            "supportTicketsList"
        );


    if (!container) {
        return;
    }


    updateSupportStatistics(
        supportTickets
    );


    const filteredTickets =
        getFilteredSupportTickets();


    const totalPages =
        Math.max(
            1,
            Math.ceil(
                filteredTickets.length /
                supportPagination.pageSize
            )
        );


    if (
        supportPagination.currentPage >
        totalPages
    ) {

        supportPagination.currentPage =
            totalPages;
    }


    const startIndex =
        (
            supportPagination.currentPage -
            1
        ) *
        supportPagination.pageSize;


    const pageTickets =
        filteredTickets.slice(
            startIndex,
            startIndex +
            supportPagination.pageSize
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
                "support-ticket-row";


            const priorityClass =
                String(
                    ticket.priority || ""
                ).toLowerCase();


            const statusClass =
                getSupportStatusClass(
                    ticket.status
                );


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
            "supportNoTickets"
        );


    if (noTickets) {

        noTickets.hidden =
            filteredTickets.length !== 0;
    }


    renderPagination(
        "supportPagination",
        supportPagination,
        filteredTickets.length,
        () => {

            renderSupportDashboard();

        }
    );
}


/* =========================================================
   SETUP SUPPORT DASHBOARD
========================================================= */

async function setupSupportDashboard() {

    const container =
        document.getElementById(
            "supportTicketsList"
        );


    if (!container) {
        return;
    }


    const searchInput =
        document.getElementById(
            "supportSearch"
        );


    const statusFilter =
        document.getElementById(
            "supportStatusFilter"
        );


    const priorityFilter =
        document.getElementById(
            "supportPriorityFilter"
        );


    const applyFilters =
        () => {

            supportPagination.currentPage =
                1;


            renderSupportDashboard();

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

        supportTickets =
            await getTickets();


        supportPagination.currentPage =
            1;


        renderSupportDashboard();


        if (
            typeof startRealtimePolling ===
            "function"
        ) {

            startRealtimePolling(
                async () => {

                    supportTickets =
                        await getTickets();

                    renderSupportDashboard();

                },
                {
                    intervalMs: 5000
                }
            );

        }


    } catch (error) {

        console.error(
            "Unable to load support dashboard:",
            error
        );


        alert(
            error.message
        );

    }
}


/* =========================================================
   IT SUPPORT TICKET MANAGEMENT
========================================================= */

async function setupSupportTicketControls(
    ticket
) {

    const management =
        document.getElementById(
            "supportManagement"
        );

    const managementToggle =
        document.getElementById(
            "ticketManagementToggle"
        );

    if (!management) {
        return;
    }

    try {

        const userData =
            await apiRequest(
                "/api/auth/me"
            );

        if (!userData) {
            return;
        }

        const permissions =
            Array.isArray(
                userData.user?.permissions
            )
                ? userData.user.permissions
                : [];

        const canUpdate =
            permissions.includes(
                "tickets.update"
            );

        const canAssign =
            permissions.includes(
                "tickets.assign"
            );

        /* Ticket management is collapsed until the
           ellipsis button is clicked. */
        if (!canUpdate && !canAssign) {

            management.hidden =
                true;

            if (managementToggle) {
                managementToggle.hidden =
                    true;
            }

            supportFormState = null;
            return;
        }

        management.hidden = true;

        if (managementToggle) {

            managementToggle.hidden = false;

            managementToggle.setAttribute(
                "aria-expanded",
                "false"
            );

            if (
                managementToggle.dataset.bound !==
                "true"
            ) {

                managementToggle.dataset.bound =
                    "true";

                managementToggle.addEventListener(
                    "click",
                    () => {

                        const isOpen =
                            !management.hidden;

                        management.hidden =
                            isOpen;

                        managementToggle.setAttribute(
                            "aria-expanded",
                            String(!isOpen)
                        );
                    }
                );
            }
        }

        const statusSelect =
            document.getElementById(
                "supportStatus"
            );

        const prioritySelect =
            document.getElementById(
                "supportPriority"
            );

        const agentSelect =
            document.getElementById(
                "supportAgent"
            );

        if (statusSelect) {

            statusSelect.value =
                ticket.status;

            statusSelect.disabled =
                !canUpdate;

            Array.from(
                statusSelect.options
            ).forEach(
                option => {
                    option.disabled = false;
                }
            );

            if (ticket.status === "Closed") {

                Array.from(
                    statusSelect.options
                ).forEach(
                    option => {
                        option.disabled =
                            option.value !== "Closed" &&
                            option.value !== "In Progress";
                    }
                );
            }
        }

        if (prioritySelect) {

            prioritySelect.value =
                ticket.priority;

            prioritySelect.disabled =
                !canUpdate;
        }

        if (agentSelect) {

            agentSelect.disabled =
                ticket.status === "Closed"
                    ? true
                    : !canAssign;

            if (canAssign) {

                const agentData =
                    await apiRequest(
                        "/api/tickets/agents"
                    );

                if (
                    agentData &&
                    Array.isArray(
                        agentData.agents
                    )
                ) {

                    agentSelect.innerHTML =
                        "<option value=\"\">Not Assigned</option>";

                    agentData.agents.forEach(
                        agent => {

                            const option =
                                document.createElement(
                                    "option"
                                );

                            option.value =
                                agent.id;

                            option.textContent =
                                agent.username;

                            if (
                                ticket.assignedAgentId !==
                                    null &&
                                ticket.assignedAgentId !==
                                    undefined &&
                                Number(
                                    ticket.assignedAgentId
                                ) ===
                                    Number(agent.id)
                            ) {

                                option.selected =
                                    true;
                            }

                            agentSelect.appendChild(
                                option
                            );
                        }
                    );
                }
            }
        }

        supportFormState = {

            canUpdate,

            canAssign,

            initial: {

                status:
                    statusSelect
                        ? statusSelect.value
                        : "",

                priority:
                    prioritySelect
                        ? prioritySelect.value
                        : "",

                agent:
                    agentSelect
                        ? agentSelect.value
                        : ""
            }
        };

        refreshUnifiedSubmitLabel();

    } catch (error) {

        console.error(
            "Unable to load support controls:",
            error
        );

        management.hidden =
            true;

        if (managementToggle) {
            managementToggle.hidden =
                true;
        }

        supportFormState = null;
    }
}


