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

    const userData =
        await apiRequest(
            "/api/auth/me"
        );

    const permissions =
        Array.isArray(
            userData?.user?.permissions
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

    const editableFields = [
        {
            displayId: "sidebarCategory",
            editId: "sidebarCategoryEdit"
        },
        {
            displayId: "sidebarPriority",
            editId: "sidebarPriorityEdit"
        },
        {
            displayId: "sidebarStatus",
            editId: "sidebarStatusEdit"
        },
        {
            displayId: "assignedAgent",
            editId: "sidebarAgentEdit"
        }
    ];

    editableFields.forEach(
        field => {
            const display =
                document.getElementById(field.displayId);

            const editor =
                document.getElementById(field.editId);

            if (display) {
                display.hidden = false;
            }

            if (editor) {
                editor.hidden = true;
            }
        }
    );

    if (!canUpdate && !canAssign) {
        supportFormState = null;
        return;
    }

    const categorySelect =
        document.getElementById(
            "sidebarCategoryEdit"
        );

    const prioritySelect =
        document.getElementById(
            "sidebarPriorityEdit"
        );

    const statusSelect =
        document.getElementById(
            "sidebarStatusEdit"
        );

    const agentSelect =
        document.getElementById(
            "sidebarAgentEdit"
        );

    if (canUpdate) {
        [
            [
                "sidebarCategory",
                categorySelect
            ],
            [
                "sidebarPriority",
                prioritySelect
            ],
            [
                "sidebarStatus",
                statusSelect
            ]
        ].forEach(
            ([displayId, editor]) => {

                const display =
                    document.getElementById(displayId);

                if (display) {
                    display.hidden = true;
                }

                if (editor) {
                    editor.hidden = false;
                }
            }
        );
    }

    const categoryKeys = {
        "Hardware": "hardware",
        "Software": "software",
        "Network": "network",
        "Account & Access": "account",
        "Security": "security",
        "Other": "other"
    };

    if (categorySelect) {
        categorySelect.value =
            categoryKeys[ticket.category] ||
            "other";

        categorySelect.disabled =
            ticket.isClosed === true;
    }

    if (prioritySelect) {
        prioritySelect.value =
            ticket.priority;

        prioritySelect.disabled =
            ticket.isClosed === true;
    }

    if (statusSelect) {
        statusSelect.value =
            ticket.isClosed === true
                ? "Resolved"
                : ticket.status;

        statusSelect.disabled =
            !canUpdate;
    }

    if (agentSelect) {
        const display =
            document.getElementById(
                "assignedAgent"
            );

        if (canAssign) {
            if (display) {
                display.hidden = true;
            }

            agentSelect.hidden = false;
        }

        agentSelect.disabled =
            ticket.isClosed === true;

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
                            ticket.assignedAgentId !== null &&
                            ticket.assignedAgentId !== undefined &&
                            Number(ticket.assignedAgentId) ===
                                Number(agent.id)
                        ) {
                            option.selected = true;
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
            category:
                categorySelect
                    ? categorySelect.value
                    : "",
            priority:
                prioritySelect
                    ? prioritySelect.value
                    : "",
            status:
                statusSelect
                    ? statusSelect.value
                    : "",
            agent:
                agentSelect
                    ? agentSelect.value
                    : ""
        }
    };

    refreshUnifiedSubmitLabel();

}

/* =========================================================
   TICKET UPDATE / SUBMIT-AS MENU
========================================================= */

let ticketSubmitMenuOpen = false;
let ticketWorkflowTicket = null;
let ticketWorkflowStatus = null;

function closeTicketSubmitMenu() {

    const menu =
        document.getElementById(
            "ticketSubmitMenu"
        );

    const button =
        document.getElementById(
            "ticketPrimaryAction"
        );

    if (menu) {
        menu.hidden = true;
    }

    if (button) {
        button.setAttribute(
            "aria-expanded",
            "false"
        );
    }

    ticketSubmitMenuOpen = false;
}

function toggleTicketSubmitMenu() {

    const menu =
        document.getElementById(
            "ticketSubmitMenu"
        );

    const button =
        document.getElementById(
            "ticketPrimaryAction"
        );

    if (!menu || !button) {
        return;
    }

    ticketSubmitMenuOpen =
        !ticketSubmitMenuOpen;

    menu.hidden =
        !ticketSubmitMenuOpen;

    button.setAttribute(
        "aria-expanded",
        String(ticketSubmitMenuOpen)
    );

}

function closeResolutionModal() {

    const modal =
        document.getElementById(
            "ticketActionModal"
        );

    if (modal) {
        modal.hidden = true;
    }

    ticketWorkflowStatus = null;
}

function setResolutionMessage(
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

function openResolutionModal() {

    const modal =
        document.getElementById(
            "ticketActionModal"
        );

    const note =
        document.getElementById(
            "ticketResolutionNote"
        );

    const resolutionField =
        document.getElementById(
            "ticketResolutionField"
        );

    const count =
        document.getElementById(
            "ticketResolutionCount"
        );

    if (!modal || !note) {
        return;
    }

    note.value = "";

    if (resolutionField) {
        resolutionField.hidden = false;
    }

    if (count) {
        count.textContent = "0";
    }

    setResolutionMessage("");

    modal.hidden = false;

    note.focus();
}

async function saveTicketUpdate(
    status,
    resolutionNote = ""
) {

    if (!ticketWorkflowTicket) {
        return;
    }

    const changes =
        typeof getPendingTicketChanges ===
        "function"
            ? getPendingTicketChanges()
            : {};

    const payload = {
        ...changes,
        status
    };

    if (resolutionNote) {
        payload.comment =
            resolutionNote;
    }

    const selectedStatus =
        document.getElementById(
            "sidebarStatusEdit"
        );

    if (selectedStatus) {
        selectedStatus.value =
            status;
    }

    closeTicketSubmitMenu();

    try {

        await apiRequest(
            `/api/tickets/${encodeURIComponent(
                ticketWorkflowTicket.id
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

        closeResolutionModal();

        await renderTicketDetails();

        setFormMessage(
            status === "Resolved"
                ? "Ticket resolved."
                : "Ticket updated successfully."
        );

    } catch (error) {

        if (status === "Resolved") {
            setResolutionMessage(
                error.message ||
                    "Unable to resolve the ticket.",
                true
            );
            return;
        }

        setFormMessage(
            error.message ||
                "Unable to update the ticket.",
            true
        );
    }

}

async function handleTicketSubmitAs(
    status
) {

    if (
        !supportFormState?.canUpdate ||
        !ticketWorkflowTicket
    ) {
        return;
    }

    ticketWorkflowStatus =
        status;

    const needsResolutionNote =
        status === "Resolved" &&
        ticketWorkflowTicket.status !== "Resolved";

    if (needsResolutionNote) {
        closeTicketSubmitMenu();
        openResolutionModal();
        return;
    }

    await saveTicketUpdate(
        status
    );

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

    const note =
        document.getElementById(
            "ticketResolutionNote"
        );

    const count =
        document.getElementById(
            "ticketResolutionCount"
        );

    if (!modal) {
        return;
    }

    if (
        note &&
        note.dataset.bound !== "true"
    ) {

        note.dataset.bound = "true";

        note.addEventListener(
            "input",
            () => {

                if (count) {
                    count.textContent =
                        note.value.length;
                }

                setResolutionMessage("");
            }
        );
    }

    [
        closeButton,
        cancelButton
    ].forEach(
        button => {

            if (
                button &&
                button.dataset.bound !== "true"
            ) {

                button.dataset.bound = "true";

                button.addEventListener(
                    "click",
                    closeResolutionModal
                );
            }
        }
    );

    if (
        confirmButton &&
        confirmButton.dataset.bound !== "true"
    ) {

        confirmButton.dataset.bound = "true";

        confirmButton.addEventListener(
            "click",
            async () => {

                const resolution =
                    note
                        ? note.value.trim()
                        : "";

                if (!resolution) {
                    setResolutionMessage(
                        "A resolution note is required.",
                        true
                    );

                    if (note) {
                        note.focus();
                    }

                    return;
                }

                confirmButton.disabled = true;
                setResolutionMessage("Saving...");

                try {
                    await saveTicketUpdate(
                        "Resolved",
                        resolution
                    );
                } finally {
                    confirmButton.disabled =
                        false;
                }
            }
        );
    }

    if (
        modal.dataset.bound !== "true"
    ) {

        modal.dataset.bound = "true";

        modal.addEventListener(
            "click",
            event => {
                if (event.target === modal) {
                    closeResolutionModal();
                }
            }
        );

    }

}

function setupTicketWorkflowActions(
    ticket
) {

    const button =
        document.getElementById(
            "ticketPrimaryAction"
        );

    const menu =
        document.getElementById(
            "ticketSubmitMenu"
        );

    if (!button || !menu) {
        return;
    }

    const canUpdate =
        supportFormState?.canUpdate === true;

    if (!canUpdate) {
        button.hidden = true;
        menu.hidden = true;
        closeTicketSubmitMenu();
        return;
    }

    ticketWorkflowTicket =
        ticket;

    button.hidden = false;
    button.textContent = "Update Ticket ▾";

    if (
        button.dataset.bound !== "true"
    ) {

        button.dataset.bound = "true";

        button.addEventListener(
            "click",
            event => {

                event.stopPropagation();

                toggleTicketSubmitMenu();

            }
        );
    }

    if (
        menu.dataset.bound !== "true"
    ) {

        menu.dataset.bound = "true";

        menu.querySelectorAll(
            ".ticket-submit-option"
        ).forEach(
            option => {

                option.addEventListener(
                    "click",
                    event => {

                        event.stopPropagation();

                        handleTicketSubmitAs(
                            option.dataset.ticketStatus
                        );

                    }
                );

            }
        );

    }

    setupTicketActionModal();

    const selectedStatus =
        document.getElementById(
            "sidebarStatusEdit"
        );

    if (selectedStatus) {
        selectedStatus.value =
            ticket.status;
    }

}

document.addEventListener(
    "click",
    event => {

        const menu =
            document.getElementById(
                "ticketSubmitMenu"
            );

        const button =
            document.getElementById(
                "ticketPrimaryAction"
            );

        if (
            menu &&
            button &&
            !menu.contains(event.target) &&
            !button.contains(event.target)
        ) {
            closeTicketSubmitMenu();
        }

    }
);

document.addEventListener(
    "keydown",
    event => {

        if (event.key === "Escape") {
            closeTicketSubmitMenu();

            const modal =
                document.getElementById(
                    "ticketActionModal"
                );

            if (modal && !modal.hidden) {
                closeResolutionModal();
            }
        }

    }
);
