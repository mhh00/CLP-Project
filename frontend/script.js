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



/* =========================================================
   TICKET USER INFORMATION
========================================================= */

function closeTicketUserModal() {

    const modal =
        document.getElementById(
            "ticketUserModal"
        );

    if (modal) {
        modal.hidden = true;
    }
}


function openTicketUserModal(
    ticket
) {

    const modal =
        document.getElementById(
            "ticketUserModal"
        );

    if (!modal || !ticket) {
        return;
    }

    const name =
        document.getElementById(
            "ticketUserName"
        );

    const role =
        document.getElementById(
            "ticketUserRole"
        );

    const email =
        document.getElementById(
            "ticketUserEmail"
        );

    const office =
        document.getElementById(
            "ticketUserOffice"
        );

    const avatar =
        document.getElementById(
            "ticketUserAvatar"
        );

    const username =
        ticket.creator ||
        "Unknown User";

    if (name) {
        name.textContent =
            username;
    }

    if (role) {
        role.textContent =
            ticket.creatorRole ||
            "Employee";
    }

    if (email) {
        email.textContent =
            ticket.creatorEmail ||
            "—";
    }

    if (office) {

        const officeParts = [];


        if (
            ticket.creatorOffice &&
            ticket.creatorOffice !==
                "Not assigned yet"
        ) {

            officeParts.push(
                ticket.creatorOffice
            );
        }


        if (
            ticket.creatorOfficeName &&
            ticket.creatorOfficeName !==
                ticket.creatorOffice
        ) {

            officeParts.push(
                ticket.creatorOfficeName
            );
        }


        if (ticket.creatorOfficeLocation) {

            officeParts.push(
                ticket.creatorOfficeLocation
            );
        }


        office.textContent =
            officeParts.length > 0
                ? officeParts.join(" — ")
                : "Not assigned yet";
    }

    if (avatar) {
        avatar.textContent =
            username
                .charAt(0)
                .toUpperCase();
    }

    modal.hidden = false;
}


function setupTicketUser(
    ticket
) {

    const userButton =
        document.getElementById(
            "ticketCreator"
        );

    if (!userButton) {
        return;
    }

    currentTicketUser =
        ticket;

    const username =
        ticket.creator ||
        "Unknown User";

    userButton.textContent =
        username;

    userButton.dataset.userId =
        ticket.creatorId
            ? String(ticket.creatorId)
            : "";

    userButton.setAttribute(
        "aria-label",
        "View information for " +
        username
    );

    if (
        userButton.dataset.bound !==
        "true"
    ) {

        userButton.dataset.bound =
            "true";

        userButton.addEventListener(
            "click",
            () => {

                openTicketUserModal(
                    currentTicketUser
                );

            }
        );
    }
}


function setupTicketUserModal() {

    const modal =
        document.getElementById(
            "ticketUserModal"
        );

    const closeButton =
        document.getElementById(
            "ticketUserModalClose"
        );

    if (!modal) {
        return;
    }

    if (
        closeButton &&
        closeButton.dataset.bound !==
            "true"
    ) {

        closeButton.dataset.bound =
            "true";

        closeButton.addEventListener(
            "click",
            closeTicketUserModal
        );
    }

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
                    closeTicketUserModal();
                }

            }
        );

        document.addEventListener(
            "keydown",
            event => {

                if (
                    event.key ===
                    "Escape" &&
                    !modal.hidden
                ) {
                    closeTicketUserModal();
                }

            }
        );
    }
}


/* =========================================================
   TICKET DETAILS
========================================================= */

async function renderTicketDetails() {

    const title =
        document.getElementById(
            "ticketTitle"
        );


    if (!title) {
        return;
    }


    const params =
        new URLSearchParams(
            window.location.search
        );


    const ticketId =
        params.get(
            "id"
        );


    if (!ticketId) {

        title.textContent =
            "Ticket Not Found";

        return;
    }


    try {

        const data =
            await apiRequest(
                `/api/tickets/${encodeURIComponent(ticketId)}`
            );


        if (!data) {
            return;
        }


        const ticket =
            data.ticket;


        document.getElementById(
            "ticketTitle"
        ).textContent =
            ticket.title;


        document.getElementById(
            "ticketId"
        ).textContent =
            `#${ticket.id}`;


        document.getElementById(
            "ticketCategory"
        ).textContent =
            ticket.category;


        document.getElementById(
            "ticketDate"
        ).textContent =
            `Submitted ${ticket.date}`;


        document.getElementById(
            "ticketDescription"
        ).textContent =
            ticket.description;


        /* Status */

        const statusElement =
            document.getElementById(
                "ticketStatus"
            );


        if (statusElement) {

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
            }


            statusElement.textContent =
                ticket.status;


            statusElement.className =
                `my-ticket-status ${statusClass}`;
        }


        /* Priority */

        const priorityElement =
            document.getElementById(
                "ticketPriority"
            );


        if (priorityElement) {

            priorityElement.textContent =
                `${ticket.priority} Priority`;


            priorityElement.className =
                `ticket-detail-priority ${ticket.priority.toLowerCase()}`;
        }


        /* Sidebar */

        const sidebarId =
            document.getElementById(
                "sidebarTicketId"
            );


        const sidebarCategory =
            document.getElementById(
                "sidebarCategory"
            );


        const sidebarPriority =
            document.getElementById(
                "sidebarPriority"
            );


        const sidebarStatus =
            document.getElementById(
                "sidebarStatus"
            );


        const assignedAgent =
            document.getElementById(
                "assignedAgent"
            );

        const ticketCreator =
            document.getElementById(
                "ticketCreator"
            );


        if (sidebarId) {

            sidebarId.textContent =
                ticket.id;
        }


        if (sidebarCategory) {

            sidebarCategory.textContent =
                ticket.category;
        }


        if (sidebarPriority) {

            sidebarPriority.textContent =
                ticket.priority;


            sidebarPriority.className =
                `detail-value-${ticket.priority.toLowerCase()}`;
        }


        if (sidebarStatus) {

            sidebarStatus.textContent =
                ticket.status;
        }


        if (assignedAgent) {

            assignedAgent.textContent =
                ticket.assignedAgent;
        }

        if (ticketCreator) {

            setupTicketUser(
                ticket
            );
        }


        renderComments(
            ticket
        );


        renderActivity(
            ticket
        );

        updateTimeline(
            ticket
        );


        renderAttachment(
            ticket
        );


        await setupSupportTicketControls(
            ticket
        );


    } catch (error) {

        console.error(
            "Unable to load ticket:",
            error
        );


        title.textContent =
            "Unable to Load Ticket";
    }
}


/* =========================================================
   IMAGE LIGHTBOX
========================================================= */

function openImageLightbox(
    imageUrl,
    fileName
) {

    /* Remove existing lightbox */

    const existingModal =
        document.getElementById(
            "imageLightbox"
        );


    if (existingModal) {

        existingModal.remove();
    }


    /* Create modal */

    const modal =
        document.createElement(
            "div"
        );


    modal.className =
        "image-modal";


    modal.id =
        "imageLightbox";


    /* Create content */

    const content =
        document.createElement(
            "div"
        );


    content.className =
        "image-modal-content";


    /* Close button */

    const closeButton =
        document.createElement(
            "button"
        );


    closeButton.type =
        "button";


    closeButton.className =
        "image-modal-close";


    closeButton.id =
        "closeImageLightbox";


    closeButton.setAttribute(
        "aria-label",
        "Close image viewer"
    );


    closeButton.textContent =
        "×";


    /* Image */

    const image =
        document.createElement(
            "img"
        );


    image.src =
        imageUrl;


    image.alt =
        fileName ||
        "Attachment";


    image.className =
        "image-modal-image";


    /* Actions */

    const actions =
        document.createElement(
            "div"
        );


    actions.className =
        "image-modal-actions";


    /* Download button */

    const downloadButton =
        document.createElement(
            "button"
        );


    downloadButton.type =
        "button";


    downloadButton.className =
        "attachment-button";


    downloadButton.id =
        "downloadImageLightbox";


    downloadButton.textContent =
        "Download";


    /* Build modal */

    actions.appendChild(
        downloadButton
    );


    content.appendChild(
        closeButton
    );


    content.appendChild(
        image
    );


    content.appendChild(
        actions
    );


    modal.appendChild(
        content
    );


    document.body.appendChild(
        modal
    );


    /* Close function */

    function closeLightbox() {

        modal.remove();


        document.removeEventListener(
            "keydown",
            handleKeyboard
        );
    }


    /* Keyboard */

    function handleKeyboard(
        event
    ) {

        if (
            event.key ===
            "Escape"
        ) {

            closeLightbox();
        }
    }


    /* Close button */

    closeButton.addEventListener(
        "click",
        closeLightbox
    );


    /* Download */

    downloadButton.addEventListener(
        "click",
        () => {

            const link =
                document.createElement(
                    "a"
                );


            link.href =
                imageUrl;


            link.download =
                fileName ||
                "attachment";


            document.body.appendChild(
                link
            );


            link.click();


            link.remove();
        }
    );


    /* Close when clicking background */

    modal.addEventListener(
        "click",
        event => {

            if (
                event.target ===
                modal
            ) {

                closeLightbox();
            }
        }
    );


    /* Escape key */

    document.addEventListener(
        "keydown",
        handleKeyboard
    );
}


/* =========================================================
   ATTACHMENT
========================================================= */

function renderAttachment(
    ticket
) {

    const container =
        document.getElementById(
            "attachmentContainer"
        );


    if (!container) {
        return;
    }


    /* No attachment */

    if (!ticket.attachment) {

        container.innerHTML = `

            <div class="attachment-empty">

                <span>
                    📎
                </span>

                <p>
                    No attachments
                </p>

            </div>

        `;

        return;
    }


    const attachment =
        ticket.attachment;


    const fileName =
        attachment.name ||
        "Attachment";


    const fileType =
        attachment.type ||
        "";


    const fileSize =
        attachment.size ||
        0;


    const fileURL =
        attachment.url;


    const downloadURL =
        attachment.downloadUrl ||
        fileURL;


    /* =====================================================
       IMAGE
    ===================================================== */

    if (
        fileType.startsWith(
            "image/"
        )
    ) {

        container.innerHTML = `

            <div class="attachment-preview-box">

                <div class="attachment-image-wrapper">

                    <img
                        id="attachmentImagePreview"
                        class="attachment-preview"
                        alt="${escapeHTML(fileName)}"
                    >

                </div>


                <div class="attachment-info">

                    <strong class="attachment-name">
                        ${escapeHTML(fileName)}
                    </strong>


                    <p>
                        ${escapeHTML(fileType)}
                        •
                        ${formatFileSize(fileSize)}
                    </p>


                   

                </div>

            </div>

        `;


        const imagePreview =
            document.getElementById(
                "attachmentImagePreview"
            );


        if (imagePreview) {

            imagePreview.src =
                fileURL;


            imagePreview.title =
                "Click to view image";


            imagePreview.style.cursor =
                "pointer";


            imagePreview.addEventListener(
                "click",
                () => {

                    openImageLightbox(
                        fileURL,
                        fileName
                    );

                }
            );
        }

    }


    /* =====================================================
       PDF
    ===================================================== */

    else if (

        fileType ===
            "application/pdf" ||

        fileName
            .toLowerCase()
            .endsWith(".pdf")

    ) {

        container.innerHTML = `

            <div class="attachment-file-box">

                <div class="attachment-file-icon">
                    📄
                </div>


                <div class="attachment-info">

                    <strong class="attachment-name">
                        ${escapeHTML(fileName)}
                    </strong>


                    <p>
                        PDF Document
                        •
                        ${formatFileSize(fileSize)}
                    </p>


                    <div class="attachment-actions">

                        <button
                            type="button"
                            class="attachment-button"
                            id="openAttachmentButton"
                        >
                            Open PDF
                        </button>


                        <button
                            type="button"
                            class="attachment-button secondary"
                            id="downloadAttachmentButton"
                        >
                            Download
                        </button>

                    </div>

                </div>

            </div>

        `;

    }


    /* =====================================================
       TEXT
    ===================================================== */

    else if (

        fileType ===
            "text/plain" ||

        fileName
            .toLowerCase()
            .endsWith(".txt")

    ) {

        container.innerHTML = `

            <div class="attachment-file-box">

                <div class="attachment-file-icon">
                    📝
                </div>


                <div class="attachment-info">

                    <strong class="attachment-name">
                        ${escapeHTML(fileName)}
                    </strong>


                    <p>
                        Text Document
                        •
                        ${formatFileSize(fileSize)}
                    </p>


                    <div class="attachment-actions">

                        <button
                            type="button"
                            class="attachment-button"
                            id="openAttachmentButton"
                        >
                            Open File
                        </button>


                        <button
                            type="button"
                            class="attachment-button secondary"
                            id="downloadAttachmentButton"
                        >
                            Download
                        </button>

                    </div>

                </div>

            </div>

        `;

    }


    /* =====================================================
       WORD / OTHER FILES
    ===================================================== */

    else {

        const isWord =
            fileName
                .toLowerCase()
                .endsWith(".doc") ||

            fileName
                .toLowerCase()
                .endsWith(".docx") ||

            fileType ===
                "application/msword" ||

            fileType ===
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document";


        container.innerHTML = `

            <div class="attachment-file-box">

                <div class="attachment-file-icon">
                    ${isWord ? "📘" : "📎"}
                </div>


                <div class="attachment-info">

                    <strong class="attachment-name">
                        ${escapeHTML(fileName)}
                    </strong>


                    <p>

                        ${
                            isWord
                                ? "Word Document"
                                : escapeHTML(
                                    fileType ||
                                    "File"
                                )
                        }

                        •
                        ${formatFileSize(fileSize)}

                    </p>


                    <div class="attachment-actions">

                        <button
                            type="button"
                            class="attachment-button"
                            id="downloadAttachmentButton"
                        >

                            ${
                                isWord
                                    ? "Download Word Document"
                                    : "Download File"
                            }

                        </button>

                    </div>

                </div>

            </div>

        `;
    }


    /* =====================================================
    ATTACHMENT BUTTONS
    ===================================================== */

    const downloadButton =
        document.getElementById(
            "downloadAttachmentButton"
        );

    const openButton =
        document.getElementById(
            "openAttachmentButton"
        );


    /* Download file */

    if (downloadButton) {

        downloadButton.addEventListener(
            "click",
            () => {

                if (downloadURL) {

                    window.location.href =
                        downloadURL;

                }

            }
        );
    }


/* Open PDF / file */

if (openButton) {

    openButton.addEventListener(
        "click",
        () => {

            if (fileURL) {

                window.open(
                    fileURL,
                    "_blank"
                );

            }

        }
    );
}
}


/* =========================================================
   FILE SIZE
========================================================= */

function formatFileSize(
    bytes
) {

    if (!bytes) {
        return "0 B";
    }


    if (
        bytes <
        1024
    ) {

        return `${bytes} B`;
    }


    if (
        bytes <
        1024 * 1024
    ) {

        return `${(
            bytes / 1024
        ).toFixed(1)} KB`;
    }


    return `${(
        bytes /
        (1024 * 1024)
    ).toFixed(1)} MB`;
}


/* =========================================================
   COMMENTS
========================================================= */

function renderComments(
    ticket
) {

    const container =
        document.getElementById(
            "commentsContainer"
        );


    if (!container) {
        return;
    }


    container.innerHTML =
        "";


    if (
        !ticket.comments ||
        ticket.comments.length === 0
    ) {

        container.innerHTML = `

            <div class="comment-empty">
                No comments yet.
            </div>

        `;

        return;
    }


    ticket.comments.forEach(
        comment => {

            const element =
                document.createElement(
                    "div"
                );


            element.className =
                "comment";


            element.innerHTML = `

                <div class="comment-avatar">

                    ${escapeHTML(
                        comment.author
                            .charAt(0)
                            .toUpperCase()
                    )}

                </div>


                <div class="comment-body">

                    <div class="comment-header">

                        <strong>
                            ${escapeHTML(
                                comment.author
                            )}
                        </strong>


                        <span>
                            ${escapeHTML(
                                comment.time
                            )}
                        </span>

                    </div>


                    <p></p>

                </div>

            `;


            element
                .querySelector(
                    "p"
                )
                .textContent =
                    comment.message;


            container.appendChild(
                element
            );
        }
    );
}


/* =========================================================
   TIMELINE
========================================================= */

/* =========================================================
   TICKET STATUS HELPERS
========================================================= */

const UNASSIGNED_LABEL =
    "Not Assigned";

function isTicketAssigned(
    ticket
) {

    return Boolean(
        ticket.assignedAgent
    ) &&
    ticket.assignedAgent !==
        UNASSIGNED_LABEL;
}

/* Most recent history entry matching an action (+ optional test) */

function findLatestHistory(
    ticket,
    action,
    predicate = () => true
) {

    const items =
        Array.isArray(
            ticket.history
        )
            ? ticket.history
            : [];

    for (
        let i = items.length - 1;
        i >= 0;
        i--
    ) {

        if (
            items[i].action ===
                action &&
            predicate(items[i])
        ) {

            return items[i];
        }
    }

    return null;
}

/* =========================================================
   TICKET ACTIVITY (real history)
========================================================= */

function describeHistoryItem(
    item
) {

    const user =
        item.user || "System";

    const oldValue =
        item.oldValue || "—";

    const newValue =
        item.newValue || "—";

    switch (item.action) {

        case "Ticket Created":

            return {
                marker: "✓",
                title: "Ticket Submitted",
                text: `Ticket submitted by ${user}.`
            };

        case "Status Changed":

            return {
                marker: "↻",
                title: `Status changed to ${newValue}`,
                text: `${user} changed the status from ${oldValue} to ${newValue}.`
            };

        case "Priority Changed":

            return {
                marker: "▲",
                title: `Priority changed to ${newValue}`,
                text: `${user} changed the priority from ${oldValue} to ${newValue}.`
            };

        case "Assignment Changed":

            if (
                newValue ===
                UNASSIGNED_LABEL
            ) {

                return {
                    marker: "➜",
                    title: "Ticket unassigned",
                    text: `${user} removed ${oldValue} from this ticket.`
                };
            }

            return {
                marker: "➜",
                title: `Assigned to ${newValue}`,
                text:
                    oldValue ===
                    UNASSIGNED_LABEL
                        ? `${user} assigned this ticket to ${newValue}.`
                        : `${user} reassigned this ticket from ${oldValue} to ${newValue}.`
            };

        case "Comment Added":

            return {
                marker: "✎",
                title: "Comment added",
                text: `${user} commented on this ticket.`
            };

        default:

            return {
                marker: "•",
                title: item.action,
                text: `By ${user}.`
            };
    }
}

/* What is the ticket doing right now? (the "Current" entry) */

function getCurrentActivity(
    ticket
) {

    const agent =
        ticket.assignedAgent;

    if (
        ticket.status ===
        "Resolved"
    ) {

        return null;
    }

    if (
        ticket.status ===
        "In Progress"
    ) {

        return {
            title: "In Progress",
            text:
                isTicketAssigned(ticket)
                    ? `${agent} is working on this ticket.`
                    : "An IT support agent is working on this ticket."
        };
    }

    if (isTicketAssigned(ticket)) {

        return {
            title: "Assigned — awaiting action",
            text: `${agent} has been assigned and will start work soon.`
        };
    }

    return {
        title: "Waiting for IT Support",
        text: "This ticket is waiting to be reviewed by an IT support agent."
    };
}

function createActivityItem({
    marker,
    title,
    time,
    text,
    pending = false
}) {

    const item =
        document.createElement(
            "div"
        );

    item.className =
        "activity-item";

    const markerElement =
        document.createElement(
            "div"
        );

    markerElement.className =
        pending
            ? "activity-marker pending"
            : "activity-marker";

    markerElement.textContent =
        marker;

    const content =
        document.createElement(
            "div"
        );

    content.className =
        "activity-content";

    const top =
        document.createElement(
            "div"
        );

    top.className =
        "activity-top";

    const strong =
        document.createElement(
            "strong"
        );

    strong.textContent =
        title;

    const timeElement =
        document.createElement(
            "span"
        );

    timeElement.textContent =
        time;

    top.append(
        strong,
        timeElement
    );

    const paragraph =
        document.createElement(
            "p"
        );

    paragraph.textContent =
        text;

    content.append(
        top,
        paragraph
    );

    item.append(
        markerElement,
        content
    );

    return item;
}

function renderActivity(
    ticket
) {

    const list =
        document.getElementById(
            "activityList"
        );

    if (!list) {
        return;
    }

    list.innerHTML =
        "";

    const history =
        Array.isArray(
            ticket.history
        )
            ? ticket.history
            : [];

    /* Older tickets may have no history rows at all */

    if (history.length === 0) {

        list.appendChild(
            createActivityItem({
                marker: "✓",
                title: "Ticket Submitted",
                time: ticket.date || "",
                text: `Ticket submitted by ${ticket.creator || "the employee"}.`
            })
        );
    }

    history.forEach(
        item => {

            const details =
                describeHistoryItem(
                    item
                );

            list.appendChild(
                createActivityItem({
                    ...details,
                    time: item.time
                })
            );
        }
    );

    const current =
        getCurrentActivity(
            ticket
        );

    if (current) {

        list.appendChild(
            createActivityItem({
                marker: "•",
                title: current.title,
                time: "Current",
                text: current.text,
                pending: true
            })
        );
    }
}

/* =========================================================
   TICKET PROGRESS (sidebar steps)
========================================================= */

function updateTimeline(
    ticket
) {

    const timelineItems =
        document.querySelectorAll(
            ".timeline-item"
        );

    if (
        timelineItems.length < 4
    ) {
        return;
    }

    const status =
        ticket.status;

    const assigned =
        isTicketAssigned(
            ticket
        );

    const created =
        findLatestHistory(
            ticket,
            "Ticket Created"
        );

    const assignedEntry =
        findLatestHistory(
            ticket,
            "Assignment Changed",
            h => h.newValue !==
                UNASSIGNED_LABEL
        );

    const progressEntry =
        findLatestHistory(
            ticket,
            "Status Changed",
            h => h.newValue ===
                "In Progress"
        );

    const resolvedEntry =
        findLatestHistory(
            ticket,
            "Status Changed",
            h => h.newValue ===
                "Resolved"
        );

    /*
       Steps: 0 Submitted, 1 Assigned, 2 In Progress, 3 Resolved
       completedCount = how many steps are finished; the next
       one (if any) is highlighted as the current step.
    */

    let completedCount = 1;

    if (
        assigned ||
        status !== "Open"
    ) {

        completedCount = 2;
    }

    if (
        status === "Resolved"
    ) {

        completedCount = 4;
    }

    const withTime = (
        label,
        entry
    ) =>
        entry
            ? `${label} · ${entry.time}`
            : label;

    const steps = [

        {
            title: "Submitted",

            text: withTime(
                "Ticket created",
                created ||
                    (
                        ticket.date
                            ? { time: ticket.date }
                            : null
                    )
            )
        },

        {
            title: "Assigned",

            text:
                assigned
                    ? withTime(
                        `Assigned to ${ticket.assignedAgent}`,
                        assignedEntry
                    )
                    : status === "Open"
                        ? "Waiting for assignment"
                        : "No agent assigned"
        },

        {
            title: "In Progress",

            text:
                status === "In Progress"
                    ? withTime(
                        "Support is investigating",
                        progressEntry
                    )
                    : status === "Resolved"
                        ? withTime(
                            "Investigation completed",
                            progressEntry
                        )
                        : assigned
                            ? "Waiting for work to start"
                            : "Support investigation"
        },

        {
            title: "Resolved",

            text:
                status === "Resolved"
                    ? withTime(
                        "Issue resolved",
                        resolvedEntry
                    )
                    : "Issue resolved"
        }
    ];

    timelineItems.forEach(
        (item, index) => {

            item.classList.remove(
                "completed",
                "current"
            );

            if (
                index <
                completedCount
            ) {

                item.classList.add(
                    "completed"
                );

            } else if (
                index ===
                completedCount
            ) {

                item.classList.add(
                    "current"
                );
            }

            const dot =
                item.querySelector(
                    ".timeline-dot"
                );

            const title =
                item.querySelector(
                    "strong"
                );

            const text =
                item.querySelector(
                    "span"
                );

            if (dot) {

                dot.textContent =
                    index <
                    completedCount
                        ? "✓"
                        : String(
                            index + 1
                        );
            }

            if (title) {

                title.textContent =
                    steps[index].title;
            }

            if (text) {

                text.textContent =
                    steps[index].text;
            }
        }
    );
}


/* =========================================================
   SUBMIT TICKET
========================================================= */

function setupTicketForm() {

    const form =
        document.getElementById(
            "ticketForm"
        );


    if (!form) {
        return;
    }


    const description =
        document.getElementById(
            "description"
        );


    const characterCount =
        document.getElementById(
            "characterCount"
        );


    const attachment =
        document.getElementById(
            "attachment"
        );


    const fileName =
        document.getElementById(
            "fileName"
        );


    const successMessage =
        document.getElementById(
            "successMessage"
        );


    const ticketIdElement =
        document.getElementById(
            "ticketId"
        );


    const clearButton =
        document.getElementById(
            "clearButton"
        );


    /* Character count */

    if (
        description &&
        characterCount
    ) {

        description.addEventListener(
            "input",
            () => {

                characterCount.textContent =
                    description.value.length;
            }
        );
    }


    /* File selection */

    if (
        attachment &&
        fileName
    ) {

        attachment.addEventListener(
            "change",
            () => {

                if (
                    !attachment.files.length
                ) {

                    fileName.textContent =
                        "PNG, JPG, PDF, DOC or TXT — Max 5MB";

                    fileName.classList.remove(
                        "file-selected"
                    );

                    return;
                }


                const file =
                    attachment.files[0];


                const maxSize =
                    5 * 1024 * 1024;


                if (
                    file.size >
                    maxSize
                ) {

                    alert(
                        "File is too large. Maximum file size is 5MB."
                    );


                    attachment.value =
                        "";


                    fileName.textContent =
                        "PNG, JPG, PDF, DOC or TXT — Max 5MB";

                    fileName.classList.remove(
                        "file-selected"
                    );


                    return;
                }


                fileName.textContent =
                    file.name;


                fileName.classList.add(
                    "file-selected"
                );
            }
        );
    }


    /* Clear */

    if (clearButton) {

        clearButton.addEventListener(
            "click",
            () => {

                form.reset();


                if (characterCount) {

                    characterCount.textContent =
                        "0";
                }


                if (fileName) {

                    fileName.textContent =
                        "PNG, JPG, PDF, DOC or TXT — Max 5MB";

                    fileName.classList.remove(
                        "file-selected"
                    );
                }


                if (successMessage) {

                    successMessage.hidden =
                        true;
                }

            }
        );
    }


    /* Submit */

    form.addEventListener(
        "submit",
        async event => {

            event.preventDefault();


            const title =
                document.getElementById(
                    "title"
                )
                .value
                .trim();


            const category =
                document.getElementById(
                    "category"
                )
                .value;


            const priority =
                document.getElementById(
                    "priority"
                )
                .value;


            const issue =
                description
                    .value
                    .trim();


            if (
                !title ||
                !category ||
                !priority ||
                !issue
            ) {

                alert(
                    "Please complete all required fields."
                );

                return;
            }


            const formData =
                new FormData();


            formData.append(
                "title",
                title
            );


            formData.append(
                "category",
                category
            );


            formData.append(
                "priority",
                priority
            );


            formData.append(
                "description",
                issue
            );


            if (
                attachment &&
                attachment.files.length
            ) {

                formData.append(
                    "attachment",
                    attachment.files[0]
                );
            }


            const submitButton =
                form.querySelector(
                    'button[type="submit"]'
                );


            if (submitButton) {

                submitButton.disabled =
                    true;

                submitButton.textContent =
                    "Submitting...";
            }


            try {

                const data =
                    await apiRequest(
                        "/api/tickets",
                        {
                            method: "POST",
                            body: formData
                        }
                    );


                if (!data) {
                    return;
                }


                if (ticketIdElement) {

                    ticketIdElement.textContent =
                        data.ticket.id;
                }


                if (successMessage) {

                    successMessage.hidden =
                        false;
                }


                form.reset();


                if (characterCount) {

                    characterCount.textContent =
                        "0";
                }


                if (fileName) {

                    fileName.textContent =
                        "PNG, JPG, PDF, DOC or TXT — Max 5MB";

                    fileName.classList.remove(
                        "file-selected"
                    );
                }


                setTimeout(
                    () => {

                        window.location.href =
                            `ticket-details.html?id=${encodeURIComponent(
                                data.ticket.id
                            )}`;

                    },
                    800
                );


            } catch (error) {

                alert(
                    error.message
                );

            } finally {

                if (submitButton) {

                    submitButton.disabled =
                        false;

                    submitButton.textContent =
                        "Submit Ticket";
                }
            }

        }
    );
}


/* =========================================================
   COMMENT FORM
========================================================= */

/*
   State shared between the support controls and the unified form.
   Set by setupSupportTicketControls() on every ticket render;
   stays null for users who cannot manage tickets (employees).
*/
let supportFormState = null;

/* Which ticket fields has the agent changed since the last load? */

function getPendingTicketChanges() {

    const changes = {};

    if (!supportFormState) {
        return changes;
    }

    const {
        canUpdate,
        canAssign,
        initial
    } = supportFormState;

    if (canUpdate) {

        const status =
            document.getElementById(
                "supportStatus"
            ).value;

        const priority =
            document.getElementById(
                "supportPriority"
            ).value;

        if (status !== initial.status) {
            changes.status = status;
        }

        if (priority !== initial.priority) {
            changes.priority = priority;
        }
    }

    if (canAssign) {

        const agent =
            document.getElementById(
                "supportAgent"
            ).value;

        if (agent !== initial.agent) {

            changes.assigned_agent_id =
                agent === ""
                    ? null
                    : Number(agent);
        }
    }

    return changes;
}

/* Keep the button label honest about what a click will do */

function refreshUnifiedSubmitLabel() {

    const label =
        document.getElementById(
            "commentSubmitLabel"
        );

    const comment =
        document.getElementById(
            "comment"
        );

    const commentLabel =
        document.getElementById(
            "commentLabel"
        );

    if (!label || !comment) {
        return;
    }

    if (!supportFormState) {

        label.textContent =
            "Send Comment";

        return;
    }

    const hasChanges =
        Object.keys(
            getPendingTicketChanges()
        ).length > 0;

    const hasComment =
        comment.value.trim() !== "";

    if (commentLabel) {

        commentLabel.textContent =
            "Add a Comment (optional)";
    }

    if (hasChanges && hasComment) {

        label.textContent =
            "Save & Send Comment";

    } else if (hasChanges) {

        label.textContent =
            "Save Changes";

    } else if (hasComment) {

        label.textContent =
            "Send Comment";

    } else {

        label.textContent =
            "Update Ticket";
    }
}

function setFormMessage(
    text,
    isError = false
) {

    const element =
        document.getElementById(
            "commentFormMessage"
        );

    if (!element) {
        return;
    }

    element.textContent =
        text;

    element.className =
        isError
            ? "form-message error"
            : "form-message";
}

function setupCommentForm() {

    const form =
        document.getElementById(
            "commentForm"
        );

    if (!form) {
        return;
    }

    const comment =
        document.getElementById(
            "comment"
        );

    const commentCount =
        document.getElementById(
            "commentCount"
        );

    const submitButton =
        document.getElementById(
            "commentSubmit"
        );

    const submitLabel =
        document.getElementById(
            "commentSubmitLabel"
        );

    comment.addEventListener(
        "input",
        () => {

            if (commentCount) {

                commentCount.textContent =
                    comment.value.length;
            }

            refreshUnifiedSubmitLabel();
        }
    );

    [
        "supportStatus",
        "supportPriority",
        "supportAgent"
    ].forEach(id => {

        const select =
            document.getElementById(id);

        if (select) {

            select.addEventListener(
                "change",
                refreshUnifiedSubmitLabel
            );
        }
    });

    form.addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            const message =
                comment.value.trim();

            const changes =
                getPendingTicketChanges();

            const hasChanges =
                Object.keys(changes).length > 0;

            if (
                !message &&
                !hasChanges
            ) {

                setFormMessage(
                    supportFormState
                        ? "Change a field or write a comment first."
                        : "Please write a comment first.",
                    true
                );

                return;
            }

            const params =
                new URLSearchParams(
                    window.location.search
                );

            const ticketId =
                params.get(
                    "id"
                );

            if (!ticketId) {
                return;
            }

            /*
               Field changes (with an optional comment) go to the
               ticket PATCH endpoint as ONE atomic request.
               A plain comment keeps using the comments endpoint,
               which is also what employees use.
            */

            let url;
            let method;
            let payload;

            if (hasChanges) {

                url =
                    `/api/tickets/${encodeURIComponent(ticketId)}`;

                method =
                    "PATCH";

                payload =
                    { ...changes };

                if (message) {
                    payload.comment = message;
                }

            } else {

                url =
                    `/api/tickets/${encodeURIComponent(ticketId)}/comments`;

                method =
                    "POST";

                payload =
                    { message };
            }

            const idleLabel =
                submitLabel.textContent;

            submitButton.disabled =
                true;

            submitLabel.textContent =
                "Saving...";

            setFormMessage("");

            try {

                await apiRequest(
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

                comment.value =
                    "";

                if (commentCount) {

                    commentCount.textContent =
                        "0";
                }

                /* Reloads the ticket and resets the change baseline */
                await renderTicketDetails();

                setFormMessage(
                    hasChanges && message
                        ? "Ticket updated and comment sent."
                        : hasChanges
                            ? "Changes saved successfully."
                            : "Comment sent."
                );

            } catch (error) {

                /* Nothing is cleared on failure, so the agent
                   keeps their comment text and field edits. */
                submitLabel.textContent =
                    idleLabel;

                setFormMessage(
                    error.message,
                    true
                );

            } finally {

                submitButton.disabled =
                    false;

                refreshUnifiedSubmitLabel();
            }
        }
    );
}

/* =========================================================
   SECURITY HELPER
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
        }

        if (prioritySelect) {

            prioritySelect.value =
                ticket.priority;

            prioritySelect.disabled =
                !canUpdate;
        }

        if (agentSelect) {

            agentSelect.disabled =
                !canAssign;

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


/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    async () => {

        setupTicketForm();

        setupCommentForm();

        setupTicketUserModal();


        const isDashboard =
            document.getElementById(
                "recentTickets"
            );


        const isMyTickets =
            document.getElementById(
                "ticketsList"
            );


        const isTicketDetails =
            document.getElementById(
                "ticketTitle"
            );


        const isSupportDashboard =
            document.getElementById(
                "supportTicketsList"
            );


        try {

            if (isTicketDetails) {

                await renderTicketDetails();

            } else if (isSupportDashboard) {

                setupSupportDashboard();

            } else if (isDashboard) {

                await setupDashboard();

            } else if (isMyTickets) {

                await setupMyTickets();
            }


        } catch (error) {

            console.error(
                "Unable to initialize page:",
                error
            );


            alert(
                error.message
            );
        }
    }
);