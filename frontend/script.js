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

                <div class="ticket-id">
                    #${escapeHTML(ticket.id)}
                </div>

                <div class="ticket-details">

                    <strong>
                        ${escapeHTML(ticket.title)}
                    </strong>

                    <span>
                        ${escapeHTML(ticket.category)}
                        •
                        ${escapeHTML(ticket.date)}
                    </span>

                </div>

                <div class="ticket-priority ${priorityClass}">
                    ${escapeHTML(ticket.priority)}
                </div>

                <div class="ticket-status ${statusClass}">
                    ${escapeHTML(ticket.status)}
                </div>

                <div class="ticket-arrow">
                    →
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

                    <span>

                        ${escapeHTML(
                            description.substring(
                                0,
                                55
                            )
                        )}

                        ${
                            description.length > 55
                                ? "..."
                                : ""
                        }

                    </span>

                </div>

                <div class="my-ticket-category">
                    ${escapeHTML(ticket.category)}
                </div>

                <div class="my-ticket-priority ${priorityClass}">
                    ${escapeHTML(ticket.priority)}
                </div>

                <div>

                    <span class="my-ticket-status ${statusClass}">
                        ${escapeHTML(ticket.status)}
                    </span>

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


        renderComments(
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

function updateTimeline(
    ticket
) {

    const timelineItems =
        document.querySelectorAll(
            ".timeline-item"
        );


    if (
        !timelineItems.length
    ) {
        return;
    }


    let completedCount =
        1;


    if (
        ticket.status ===
        "In Progress"
    ) {

        completedCount =
            2;

    } else if (
        ticket.status ===
        "Resolved"
    ) {

        completedCount =
            4;
    }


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


    if (
        comment &&
        commentCount
    ) {

        comment.addEventListener(
            "input",
            () => {

                commentCount.textContent =
                    comment.value.length;
            }
        );
    }


    form.addEventListener(
        "submit",
        async event => {

            event.preventDefault();


            const message =
                comment.value
                    .trim();


            if (!message) {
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


            try {

                await apiRequest(
                    `/api/tickets/${encodeURIComponent(
                        ticketId
                    )}/comments`,
                    {
                        method: "POST",

                        headers: {
                            "Content-Type":
                                "application/json"
                        },

                        body:
                            JSON.stringify({
                                message:
                                    message
                            })
                    }
                );


                comment.value =
                    "";


                if (commentCount) {

                    commentCount.textContent =
                        "0";
                }


                await renderTicketDetails();


            } catch (error) {

                alert(
                    error.message
                );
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


        if (
            !canUpdate &&
            !canAssign
        ) {

            management.hidden =
                true;

            return;
        }


        management.hidden =
            false;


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


        const saveButton =
            document.getElementById(
                "saveSupportChanges"
            );


        const message =
            document.getElementById(
                "supportUpdateMessage"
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

                    agentSelect.innerHTML = `

                        <option value="">
                            Not Assigned
                        </option>

                    `;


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
                                ticket.assignedAgent ===
                                agent.username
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


        if (
            !canUpdate &&
            !canAssign
        ) {

            management.hidden =
                true;

            return;
        }


        if (!saveButton) {

            console.error(
                "Support management save button was not found."
            );

            return;
        }


        /*
           renderTicketDetails() can run more than once.
           Do not attach multiple click handlers to
           the same Save Changes button.
        */

        if (
            saveButton.dataset.managementBound ===
            "true"
        ) {

            return;
        }


        saveButton.dataset.managementBound =
            "true";


        saveButton.addEventListener(
            "click",
            async () => {

                const updateData =
                    {};


                if (canUpdate) {

                    updateData.status =
                        statusSelect.value;

                    updateData.priority =
                        prioritySelect.value;
                }


                if (canAssign) {

                    updateData.assigned_agent_id =
                        agentSelect.value === ""
                            ? null
                            : Number(
                                agentSelect.value
                            );
                }


                saveButton.disabled =
                    true;


                saveButton.textContent =
                    "Saving...";


                if (message) {

                    message.textContent =
                        "";
                }


                try {

                    await apiRequest(
                        `/api/tickets/${encodeURIComponent(
                            ticket.id
                        )}`,
                        {
                            method: "PATCH",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            body:
                                JSON.stringify(
                                    updateData
                                )
                        }
                    );


                    if (message) {

                        message.textContent =
                            "Changes saved successfully.";
                    }


                    await renderTicketDetails();


                } catch (error) {

                    if (message) {

                        message.textContent =
                            error.message;
                    }

                } finally {

                    saveButton.disabled =
                        false;

                    saveButton.textContent =
                        "Save Changes";
                }

            }
        );


    } catch (error) {

        console.error(
            "Unable to load support controls:",
            error
        );


        management.hidden =
            true;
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