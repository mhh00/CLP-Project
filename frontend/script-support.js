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

        /*
           Employees do not get the management menu at all.
           Support/Admin users see it only for secondary fields.
        */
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

        const prioritySelect =
            document.getElementById(
                "supportPriority"
            );

        const agentSelect =
            document.getElementById(
                "supportAgent"
            );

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




/* =========================================================
   PRIMARY TICKET WORKFLOW ACTION
========================================================= */

let ticketWorkflowState = null;

function closeTicketActionModal() {

    const modal =
        document.getElementById(
            "ticketActionModal"
        );

    if (modal) {
        modal.hidden = true;
    }

}

function setTicketActionMessage(
    message,
    isError = false
) {

    const element =
        document.getElementById(
            "ticketActionModalMessage"
        );

    if (!element) {
        return;
    }

    element.textContent =
        message || "";

    element.className =
        isError
            ? "ticket-action-modal-message error"
            : "ticket-action-modal-message";

}

function openTicketActionModal(
    action,
    ticket
) {

    const modal =
        document.getElementById(
            "ticketActionModal"
        );

    const title =
        document.getElementById(
            "ticketActionModalTitle"
        );

    const description =
        document.getElementById(
            "ticketActionModalDescription"
        );

    const resolutionField =
        document.getElementById(
            "ticketResolutionField"
        );

    const resolutionNote =
        document.getElementById(
            "ticketResolutionNote"
        );

    const resolutionCount =
        document.getElementById(
            "ticketResolutionCount"
        );

    const confirmButton =
        document.getElementById(
            "ticketActionConfirm"
        );

    if (
        !modal ||
        !title ||
        !description ||
        !resolutionField ||
        !resolutionNote ||
        !confirmButton
    ) {
        return;
    }

    ticketWorkflowState = {
        action,
        ticketId: ticket.id
    };

    const configs = {

        resolve: {
            title: "Mark Ticket as Resolved",
            description:
                "Add a short resolution note explaining what was done to resolve the issue.",
            confirm: "Mark as Resolved",
            requiresNote: true
        },

        close: {
            title: "Close Ticket",
            description:
                "This will close the ticket and stop further communication inside it.",
            confirm: "Close Ticket",
            requiresNote: false
        },

        reopen: {
            title: "Reopen Ticket",
            description:
                "This will move the ticket back to In Progress so support can work on it again.",
            confirm: "Reopen Ticket",
            requiresNote: false
        },

        start: {
            title: "Start Work",
            description:
                "This will move the ticket to In Progress.",
            confirm: "Start Work",
            requiresNote: false
        }

    };

    const config =
        configs[action];

    if (!config) {
        return;
    }

    title.textContent =
        config.title;

    description.textContent =
        config.description;

    confirmButton.textContent =
        config.confirm;

    resolutionField.hidden =
        !config.requiresNote;

    resolutionNote.value =
        "";

    if (resolutionCount) {
        resolutionCount.textContent =
            "0";
    }

    setTicketActionMessage("");

    modal.hidden = false;

    if (config.requiresNote) {
        resolutionNote.focus();
    } else {
        confirmButton.focus();
    }

}

function setupTicketActionModal() {

    const modal =
        document.getElementById(
            "ticketActionModal"
        );

    const closeButton =
        document.getElementById(
            "ticketActionModalClose"
        );

    const cancelButton =
        document.getElementById(
            "ticketActionCancel"
        );

    const confirmButton =
        document.getElementById(
            "ticketActionConfirm"
        );

    const resolutionNote =
        document.getElementById(
            "ticketResolutionNote"
        );

    const resolutionCount =
        document.getElementById(
            "ticketResolutionCount"
        );

    if (!modal) {
        return;
    }

    if (
        resolutionNote &&
        resolutionNote.dataset.bound !==
            "true"
    ) {

        resolutionNote.dataset.bound =
            "true";

        resolutionNote.addEventListener(
            "input",
            () => {

                if (resolutionCount) {
                    resolutionCount.textContent =
                        resolutionNote.value.length;
                }

                setTicketActionMessage("");
            }
        );
    }

    const close =
        () => {
            closeTicketActionModal();
        };

    [
        closeButton,
        cancelButton
    ].forEach(
        button => {

            if (
                button &&
                button.dataset.bound !==
                    "true"
            ) {

                button.dataset.bound =
                    "true";

                button.addEventListener(
                    "click",
                    close
                );
            }

        }
    );

    if (
        modal.dataset.bound !==
        "true"
    ) {

        modal.dataset.bound =
            "true";

        modal.addEventListener(
            "click",
            event => {

                if (
                    event.target ===
                    modal
                ) {
                    closeTicketActionModal();
                }

            }
        );

    }

    if (
        confirmButton &&
        confirmButton.dataset.bound !==
            "true"
    ) {

        confirmButton.dataset.bound =
            "true";

        confirmButton.addEventListener(
            "click",
            async () => {

                if (!ticketWorkflowState) {
                    return;
                }

                const {
                    action,
                    ticketId
                } =
                    ticketWorkflowState;

                const resolution =
                    resolutionNote
                        ? resolutionNote.value.trim()
                        : "";

                if (
                    action === "resolve" &&
                    !resolution
                ) {

                    setTicketActionMessage(
                        "A resolution note is required before marking the ticket as Resolved.",
                        true
                    );

                    if (resolutionNote) {
                        resolutionNote.focus();
                    }

                    return;
                }

                let payload = {};

                if (action === "resolve") {
                    payload.status = "Resolved";
                    payload.comment = resolution;
                } else if (action === "close") {
                    payload.status = "Closed";
                } else if (
                    action === "reopen" ||
                    action === "start"
                ) {
                    payload.status = "In Progress";
                }

                confirmButton.disabled =
                    true;

                setTicketActionMessage(
                    "Saving..."
                );

                try {

                    await apiRequest(
                        `/api/tickets/${encodeURIComponent(
                            ticketId
                        )}`,
                        {
                            method: "PATCH",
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

                    closeTicketActionModal();

                    await renderTicketDetails();

                    setFormMessage(
                        action === "resolve"
                            ? "Ticket marked as Resolved."
                            : action === "close"
                                ? "Ticket closed."
                                : action === "reopen"
                                    ? "Ticket reopened."
                                    : "Work started."
                    );

                } catch (error) {

                    setTicketActionMessage(
                        error.message ||
                        "Unable to update the ticket.",
                        true
                    );

                } finally {

                    confirmButton.disabled =
                        false;
                }
            }
        );

    }

    document.addEventListener(
        "keydown",
        event => {

            if (
                event.key === "Escape" &&
                !modal.hidden
            ) {
                closeTicketActionModal();
            }

        }
    );

}

function setupTicketWorkflowActions(
    ticket
) {

    const button =
        document.getElementById(
            "ticketPrimaryAction"
        );

    if (!button) {
        return;
    }

    const canUpdate =
        supportFormState?.canUpdate === true;

    if (
        !canUpdate ||
        !ticket
    ) {

        button.hidden = true;
        button.disabled = true;
        return;
    }

    const actions = {

        Open: {
            label: "Start Work",
            action: "start"
        },

        "In Progress": {
            label: "Mark as Resolved",
            action: "resolve"
        },

        Resolved: {
            label: "Close Ticket",
            action: "close"
        },

        Closed: {
            label: "Reopen Ticket",
            action: "reopen"
        }

    };

    const config =
        actions[ticket.status];

    if (!config) {

        button.hidden = true;
        button.disabled = true;
        return;
    }

    button.textContent =
        config.label;

    button.hidden =
        false;

    button.disabled =
        false;

    button.dataset.boundAction =
        config.action;

    if (
        button.dataset.bound !==
        "true"
    ) {

        button.dataset.bound =
            "true";

        button.addEventListener(
            "click",
            () => {

                const action =
                    button.dataset.boundAction;

                if (
                    ticketWorkflowState
                ) {
                    ticketWorkflowState = null;
                }

                openTicketActionModal(
                    action,
                    {
                        id:
                            new URLSearchParams(
                                window.location.search
                            ).get("id")
                    }
                );
            }
        );

    }

    setupTicketActionModal();

}

