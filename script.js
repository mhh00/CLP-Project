/* =========================================================
   SECURE IT HELPDESK - SHARED FRONTEND DATA
========================================================= */

const STORAGE_KEY = "secureHelpdeskTickets";
const ATTACHMENT_DB_NAME = "secureHelpdeskAttachments";
const ATTACHMENT_DB_VERSION = 1;
const ATTACHMENT_STORE = "attachments";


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

function openAttachmentDB() {

    return new Promise((resolve, reject) => {

        const request = indexedDB.open(
            ATTACHMENT_DB_NAME,
            ATTACHMENT_DB_VERSION
        );

        request.onupgradeneeded = () => {

            const db = request.result;

            if (!db.objectStoreNames.contains(ATTACHMENT_STORE)) {

                db.createObjectStore(
                    ATTACHMENT_STORE,
                    {
                        keyPath: "ticketId"
                    }
                );
            }
        };

        request.onsuccess = () => {
            resolve(request.result);
        };

        request.onerror = () => {
            reject(request.error);
        };
    });
}


function saveAttachment(ticketId, file) {

    return openAttachmentDB().then((db) => {

        return new Promise((resolve, reject) => {

            const transaction = db.transaction(
                ATTACHMENT_STORE,
                "readwrite"
            );

            const store = transaction.objectStore(
                ATTACHMENT_STORE
            );

            store.put({
                ticketId: ticketId,
                blob: file,
                name: file.name,
                type: file.type,
                size: file.size
            });

            transaction.oncomplete = () => {
                db.close();
                resolve();
            };

            transaction.onerror = () => {
                db.close();
                reject(transaction.error);
            };
        });
    });
}


function getAttachment(ticketId) {

    return openAttachmentDB().then((db) => {

        return new Promise((resolve, reject) => {

            const transaction = db.transaction(
                ATTACHMENT_STORE,
                "readonly"
            );

            const store = transaction.objectStore(
                ATTACHMENT_STORE
            );

            const request = store.get(ticketId);

            request.onsuccess = () => {
                db.close();
                resolve(request.result || null);
            };

            request.onerror = () => {
                db.close();
                reject(request.error);
            };
        });
    });
}


/* =========================================================
   INITIAL DEMO DATA
========================================================= */

// const defaultTickets = [
//     {
//         id: "TKT-1024",
//         title: "VPN Connection Problem",
//         category: "Network",
//         priority: "High",
//         status: "Open",
//         date: "28 Sep 2026",
//         description:
//             "I am unable to connect to the company VPN. The connection worked normally yesterday, but today the VPN client fails when I try to connect to the company network.",
//         assignedAgent: "Not Assigned",
//         attachment: null,
//         comments: [
//             {
//                 author: "Employee",
//                 time: "28 Sep 2026, 08:15",
//                 message:
//                     "I am unable to connect to the VPN from my office computer."
//             }
//         ]
//     },

//     {
//         id: "TKT-1023",
//         title: "Company Email Not Working",
//         category: "Software",
//         priority: "Medium",
//         status: "In Progress",
//         date: "27 Sep 2026",
//         description:
//             "I am unable to send emails from my company account. Incoming emails are working normally.",
//         assignedAgent: "IT Support",
//         attachment: null,
//         comments: []
//     },

//     {
//         id: "TKT-1022",
//         title: "Software Installation",
//         category: "Software",
//         priority: "Low",
//         status: "Resolved",
//         date: "26 Sep 2026",
//         description:
//             "I requested the installation of the required software on my workstation.",
//         assignedAgent: "IT Support",
//         attachment: null,
//         comments: []
//     },

//     {
//         id: "TKT-1021",
//         title: "Password Reset Request",
//         category: "Account & Access",
//         priority: "Medium",
//         status: "Resolved",
//         date: "25 Sep 2026",
//         description:
//             "I was unable to access my account and required a password reset.",
//         assignedAgent: "IT Support",
//         attachment: null,
//         comments: []
//     },

//     {
//         id: "TKT-1020",
//         title: "Suspicious Email Received",
//         category: "Security",
//         priority: "High",
//         status: "In Progress",
//         date: "24 Sep 2026",
//         description:
//             "I received a suspicious email that may be a phishing attempt.",
//         assignedAgent: "IT Security",
//         attachment: null,
//         comments: []
//     },

//     {
//         id: "TKT-1019",
//         title: "Account Locked",
//         category: "Account & Access",
//         priority: "Critical",
//         status: "Open",
//         date: "23 Sep 2026",
//         description:
//             "I am unable to access my company account because it has been locked.",
//         assignedAgent: "Not Assigned",
//         attachment: null,
//         comments: []
//     }
// ];


/* =========================================================
   DATA FUNCTIONS
========================================================= */

function getTickets() {

    const savedTickets =
        localStorage.getItem(STORAGE_KEY);

    if (!savedTickets) {

        const initialTickets = [];

        localStorage.setItem(
            STORAGE_KEY,
            JSON.stringify(initialTickets)
        );

        return initialTickets;
    }

    try {

        return JSON.parse(savedTickets);

    } catch (error) {

        console.error(
            "Unable to read saved tickets:",
            error
        );

        localStorage.setItem(
            STORAGE_KEY,
            JSON.stringify([])
        );

        return [];
    }
}


function saveTickets(tickets) {

    localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(tickets)
    );
}


/* =========================================================
   SECURE TICKET ID GENERATION
========================================================= */

/**
 * Generate cryptographically secure random string
 * @param {number} length - Length of random string
 * @returns {string} Random alphanumeric string
 */
function generateSecureRandomString(length) {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
    const bytes = new Uint8Array(length);
    crypto.getRandomValues(bytes);

    let result = '';
    for (let i = 0; i < length; i++) {
        result += chars[bytes[i] % chars.length];
    }
    return result;
}

/**
 * Generate a secure, non-sequential ticket ID
 * Format: TKT-{6 random chars}
 * Example: TKT-K9M7PX
 * 
 * Benefits:
 * - Impossible to enumerate or guess
 * - Cryptographically secure
 * - No sequential pattern
 * - Short and easy to type (10 characters total)
 * - Collision resistance: 1 in ~2.2 billion with 6 chars
 * 
 * @returns {string} Secure ticket ID
 */
function generateSecureTicketId() {
    // Generate 6 random alphanumeric characters
    const randomPart = generateSecureRandomString(6);

    return `TKT-${randomPart}`;
}

/**
 * Validate ticket ID format to prevent tampering
 * @param {string} id - Ticket ID to validate
 * @returns {boolean} True if valid format
 */
function validateTicketId(id) {
    // Must be a string
    if (typeof id !== 'string') {
        return false;
    }

    // Must start with TKT-
    if (!id.startsWith('TKT-')) {
        return false;
    }

    // Extract the part after TKT-
    const idPart = id.substring(4);

    // Must contain only uppercase letters and numbers
    if (!/^[A-Z0-9]+$/.test(idPart)) {
        return false;
    }

    // Must be exactly 6 characters (our format: 6 random chars)
    if (idPart.length !== 6) {
        return false;
    }

    return true;
}

/**
 * Generate ticket ID (drop-in replacement for old function)
 * Much faster - no need to scan all tickets
 * 
 * @param {Array} tickets - Array of existing tickets
 * @returns {string} New secure ticket ID
 */
function generateTicketId(tickets) {
    // Generate new secure ID
    const newId = generateSecureTicketId();

    // Collision detection (extremely unlikely but good practice)
    // Probability of collision: ~1 in 2.2 billion (2^32)
    // Safe for systems with <10M tickets
    if (tickets.some(ticket => ticket.id === newId)) {
        console.warn('Rare collision detected, regenerating ticket ID...');
        return generateTicketId(tickets); // Retry
    }

    return newId;
}


/* =========================================================
   STATISTICS
========================================================= */

function getTicketStatistics(tickets) {

    return {
        total: tickets.length,

        open: tickets.filter(
            ticket => ticket.status === "Open"
        ).length,

        progress: tickets.filter(
            ticket => ticket.status === "In Progress"
        ).length,

        resolved: tickets.filter(
            ticket => ticket.status === "Resolved"
        ).length
    };
}


function updateStatistics(tickets) {

    const stats =
        getTicketStatistics(tickets);


    /* Dashboard */

    const dashboardTotal =
        document.getElementById("dashboardTotal");

    const dashboardOpen =
        document.getElementById("dashboardOpen");

    const dashboardProgress =
        document.getElementById("dashboardProgress");

    const dashboardResolved =
        document.getElementById("dashboardResolved");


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


    /* My Tickets */

    const ticketsTotal =
        document.getElementById("ticketsTotal");

    const ticketsOpen =
        document.getElementById("ticketsOpen");

    const ticketsProgress =
        document.getElementById("ticketsProgress");

    const ticketsResolved =
        document.getElementById("ticketsResolved");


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
        document.getElementById(containerId);


    if (!container) {
        return;
    }


    if (totalItems === 0) {

        container.innerHTML = "";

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
                    
                 page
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

                <div class="pagination-number-list">
                </div>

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

function renderDashboard(tickets) {

    updateStatistics(
        tickets
    );


    const container =
        document.getElementById(
            "recentTickets"
        );


    if (!container) {
        return;
    }


    const totalPages =
        Math.max(
            1,
            Math.ceil(
                tickets.length /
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


    const endIndex =
        startIndex +
        dashboardPagination.pageSize;


    const pageTickets =
        tickets.slice(
            startIndex,
            endIndex
        );


    container.innerHTML =
        "";


    pageTickets.forEach(
        (ticket) => {

            const row =
                document.createElement(
                    "a"
                );


            row.href =
                `ticket-details.html?id=${encodeURIComponent(ticket.id)}`;


            row.className =
                "ticket-row";


            const priorityClass =
                ticket.priority.toLowerCase();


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


    renderPagination(
        "dashboardPagination",
        dashboardPagination,
        tickets.length,
        () => {

            renderDashboard(
                getTickets()
            );
        }
    );
}


/* =========================================================
   MY TICKETS
========================================================= */

function renderMyTickets(tickets) {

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


    const noTickets =
        document.getElementById(
            "noTickets"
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


    const filteredTickets =
        tickets.filter(
            (ticket) => {

                const text =
                    `${ticket.id} ${ticket.title} ${ticket.category}`
                        .toLowerCase();


                const matchesSearch =
                    text.includes(
                        searchValue
                    );


                const ticketStatus =
                    ticket.status ===
                    "In Progress"

                        ? "progress"

                        : ticket.status.toLowerCase();


                const ticketPriority =
                    ticket.priority.toLowerCase();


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


    const endIndex =
        startIndex +
        myTicketsPagination.pageSize;


    const pageTickets =
        filteredTickets.slice(
            startIndex,
            endIndex
        );


    container.innerHTML =
        "";


    pageTickets.forEach(
        (ticket) => {

            const row =
                document.createElement(
                    "a"
                );


            row.href =
                `ticket-details.html?id=${encodeURIComponent(ticket.id)}`;


            row.className =
                "my-ticket-row";


            const priorityClass =
                ticket.priority.toLowerCase();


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

                <div class="ticket-number">
                    #${escapeHTML(ticket.id)}
                </div>

                <div class="my-ticket-subject">

                    <strong>
                        ${escapeHTML(ticket.title)}
                    </strong>

                    <span>

                        ${escapeHTML(
                            ticket.description.substring(
                                0,
                                55
                            )
                        )}

                        ${
                            ticket.description.length >
                            55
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
                getTickets()
            );
        }
    );
}


/* =========================================================
   TICKET DETAILS
========================================================= */

function renderTicketDetails(tickets) {

    const title =
        document.getElementById("ticketTitle");


    if (!title) {
        return;
    }


    const params =
        new URLSearchParams(
            window.location.search
        );


    const requestedId =
        params.get("id");


    // ✅ VALIDATE ticket ID format to prevent tampering
    if (!requestedId || !validateTicketId(requestedId)) {
        title.textContent = "Invalid Ticket ID";

        const description =
            document.getElementById("ticketDescription");

        if (description) {
            description.textContent =
                "The ticket ID format is invalid. Please check the URL.";
        }

        console.warn(`Invalid ticket ID attempted: ${requestedId}`);
        return;
    }


    const ticket =
        tickets.find(
            item => item.id === requestedId
        );


    if (!ticket) {

        title.textContent =
            "Ticket Not Found";


        const description =
            document.getElementById("ticketDescription");


        if (description) {

            description.textContent =
                "The requested ticket could not be found.";
        }


        return;
    }


    /* Header */

    document.getElementById("ticketTitle").textContent =
        ticket.title;


    document.getElementById("ticketId").textContent =
        `#${ticket.id}`;


    document.getElementById("ticketCategory").textContent =
        ticket.category;


    document.getElementById("ticketDate").textContent =
        `Submitted ${ticket.date}`;


    /* Description */

    document.getElementById("ticketDescription").textContent =
        ticket.description;


    /* Header status */

    const statusElement =
        document.getElementById("ticketStatus");


    if (statusElement) {

        let statusClass = "open";


        if (ticket.status === "In Progress") {
            statusClass = "progress";
        }


        if (ticket.status === "Resolved") {
            statusClass = "resolved";
        }


        statusElement.textContent =
            ticket.status;


        statusElement.className =
            `my-ticket-status ${statusClass}`;
    }


    /* Header priority */

    const priorityElement =
        document.getElementById("ticketPriority");


    if (priorityElement) {

        priorityElement.textContent =
            `${ticket.priority} Priority`;


        priorityElement.className =
            `ticket-detail-priority ${ticket.priority.toLowerCase()}`;
    }


    /* Sidebar */

    const sidebarId =
        document.getElementById("sidebarTicketId");

    const sidebarCategory =
        document.getElementById("sidebarCategory");

    const sidebarPriority =
        document.getElementById("sidebarPriority");

    const sidebarStatus =
        document.getElementById("sidebarStatus");

    const assignedAgent =
        document.getElementById("assignedAgent");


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


    /* Comments */

    renderComments(ticket);


    /* Timeline */

    updateTimeline(ticket);

    /* Attachment */

    renderAttachment(ticket);
    }

/* =========================================================
   ATTACHMENT DISPLAY
========================================================= */

function renderAttachment(ticket) {

    const container =
        document.getElementById("attachmentContainer");


    if (!container) {
        return;
    }


    /* No attachment */

    if (!ticket.attachment) {

        container.innerHTML = `
            <div class="attachment-empty">
                <span>📎</span>
                <p>No attachments</p>
            </div>
        `;

        return;
    }


    getAttachment(ticket.id)
        .then((attachment) => {

            if (!attachment || !attachment.blob) {

                container.innerHTML = `
                    <div class="attachment-empty">
                        <span>📎</span>

                        <div>
                            <strong class="attachment-name">
                                ${escapeHTML(ticket.attachment.name)}
                            </strong>

                            <p>
                                Attachment data unavailable.
                            </p>
                        </div>
                    </div>
                `;

                return;
            }


            const file =
                attachment.blob;


            const fileURL =
                URL.createObjectURL(file);


            const fileName =
                attachment.name ||
                ticket.attachment.name;


            const fileType =
                attachment.type ||
                ticket.attachment.type ||
                "";


            const fileSize =
                attachment.size ||
                ticket.attachment.size ||
                0;


            /* =================================================
               IMAGE
            ================================================= */

            if (
                fileType.startsWith("image/")
            ) {

                container.innerHTML = `
                    <div class="attachment-preview-box">

                        <img
                            src="${fileURL}"
                            alt="${escapeHTML(fileName)}"
                            class="attachment-preview"
                            style="cursor: pointer;"
                            id="previewImage"
                        >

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

                    <div class="image-modal" id="imageModal" style="display: none;">
                        <div class="image-modal-content">
                            <button class="image-modal-close" id="closeImageModal">✕</button>
                            <img src="${fileURL}" alt="${escapeHTML(fileName)}" class="image-modal-image" id="fullImage">
                            <div class="image-modal-actions">
                                <button type="button" class="attachment-button" id="downloadFromModal">Download</button>
                            </div>
                        </div>
                    </div>
                `;


                const image =
                    document.getElementById(
                        "previewImage"
                    );

                const modal =
                    document.getElementById(
                        "imageModal"
                    );

                const closeButton =
                    document.getElementById(
                        "closeImageModal"
                    );

                const downloadButton =
                    document.getElementById(
                        "downloadFromModal"
                    );


                if (image) {

                    image.addEventListener(
                        "click",
                        () => {

                            modal.style.display =
                                "flex";
                        }
                    );
                }


                if (closeButton) {

                    closeButton.addEventListener(
                        "click",
                        () => {

                            modal.style.display =
                                "none";
                        }
                    );
                }


                if (modal) {

                    modal.addEventListener(
                        "click",
                        (event) => {

                            if (
                                event.target === modal
                            ) {

                                modal.style.display =
                                    "none";
                            }
                        }
                    );
                }


                if (downloadButton) {

                    downloadButton.addEventListener(
                        "click",
                        () => {

                            downloadAttachment(
                                fileURL,
                                fileName
                            );
                        }
                    );
                }


                return;
            }


            /* =================================================
               PDF
            ================================================= */

            if (
                fileType === "application/pdf" ||
                fileName.toLowerCase().endsWith(".pdf")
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


                const openButton =
                    document.getElementById(
                        "openAttachmentButton"
                    );


                const downloadButton =
                    document.getElementById(
                        "downloadAttachmentButton"
                    );


                if (openButton) {

                    openButton.addEventListener(
                        "click",
                        () => {

                            window.open(
                                fileURL,
                                "_blank"
                            );
                        }
                    );
                }


                if (downloadButton) {

                    downloadButton.addEventListener(
                        "click",
                        () => {

                            downloadAttachment(
                                fileURL,
                                fileName
                            );
                        }
                    );
                }


                return;
            }


            /* =================================================
               TEXT FILE
            ================================================= */

            if (
                fileType === "text/plain" ||
                fileName.toLowerCase().endsWith(".txt")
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


                const openButton =
                    document.getElementById(
                        "openAttachmentButton"
                    );


                const downloadButton =
                    document.getElementById(
                        "downloadAttachmentButton"
                    );


                if (openButton) {

                    openButton.addEventListener(
                        "click",
                        () => {

                            window.open(
                                fileURL,
                                "_blank"
                            );
                        }
                    );
                }


                if (downloadButton) {

                    downloadButton.addEventListener(
                        "click",
                        () => {

                            downloadAttachment(
                                fileURL,
                                fileName
                            );
                        }
                    );
                }


                return;
            }


            /* =================================================
               WORD DOCUMENT
            ================================================= */

            const lowerFileName =
                fileName.toLowerCase();


            if (
                fileType === "application/msword" ||
                fileType ===
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document" ||
                lowerFileName.endsWith(".doc") ||
                lowerFileName.endsWith(".docx")
            ) {

                container.innerHTML = `
                    <div class="attachment-file-box">

                        <div class="attachment-file-icon">
                            📘
                        </div>

                        <div class="attachment-info">

                            <strong class="attachment-name">
                                ${escapeHTML(fileName)}
                            </strong>

                            <p>
                                Word Document
                                •
                                ${formatFileSize(fileSize)}
                            </p>

                            <div class="attachment-actions">

                                <button
                                    type="button"
                                    class="attachment-button"
                                    id="downloadAttachmentButton"
                                >
                                    Download Word Document
                                </button>

                            </div>

                        </div>

                    </div>
                `;


                const downloadButton =
                    document.getElementById(
                        "downloadAttachmentButton"
                    );


                if (downloadButton) {

                    downloadButton.addEventListener(
                        "click",
                        () => {

                            downloadAttachment(
                                fileURL,
                                fileName
                            );
                        }
                    );
                }


                return;
            }


            /* =================================================
               OTHER FILE TYPES
            ================================================= */

            container.innerHTML = `
                <div class="attachment-file-box">

                    <div class="attachment-file-icon">
                        📎
                    </div>

                    <div class="attachment-info">

                        <strong class="attachment-name">
                            ${escapeHTML(fileName)}
                        </strong>

                        <p>
                            ${escapeHTML(
                                fileType ||
                                "Unknown file type"
                            )}
                            •
                            ${formatFileSize(fileSize)}
                        </p>

                        <div class="attachment-actions">

                            <button
                                type="button"
                                class="attachment-button"
                                id="downloadAttachmentButton"
                            >
                                Download File
                            </button>

                        </div>

                    </div>

                </div>
            `;


            const downloadButton =
                document.getElementById(
                    "downloadAttachmentButton"
                );


            if (downloadButton) {

                downloadButton.addEventListener(
                    "click",
                    () => {

                        downloadAttachment(
                            fileURL,
                            fileName
                        );
                    }
                );
            }

        })
        .catch((error) => {

            console.error(
                "Unable to load attachment:",
                error
            );


            container.innerHTML = `
                <div class="attachment-empty">
                    <span>⚠️</span>
                    <p>Unable to load attachment.</p>
                </div>
            `;
        });
}


/* =========================================================
   ATTACHMENT DOWNLOAD
========================================================= */

function downloadAttachment(fileURL, fileName) {

    const link =
        document.createElement("a");


    link.href =
        fileURL;


    link.download =
        fileName;


    document.body.appendChild(
        link
    );


    link.click();


    document.body.removeChild(
        link
    );
}


/* =========================================================
   FORMAT FILE SIZE
========================================================= */

function formatFileSize(bytes) {

    if (!bytes) {
        return "0 B";
    }


    if (bytes < 1024) {
        return `${bytes} B`;
    }


    if (bytes < 1024 * 1024) {
        return `${(bytes / 1024).toFixed(1)} KB`;
    }


    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}


/* =========================================================
   COMMENTS
========================================================= */

function renderComments(ticket) {

    const container =
        document.getElementById("commentsContainer");


    if (!container) {
        return;
    }


    container.innerHTML = "";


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


    ticket.comments.forEach((comment) => {

        const element =
            document.createElement("div");


        element.className =
            "comment";


        element.innerHTML = `
            <div class="comment-avatar">
                U
            </div>

            <div class="comment-body">

                <div class="comment-header">

                    <strong>
                        ${escapeHTML(comment.author)}
                    </strong>

                    <span>
                        ${escapeHTML(comment.time)}
                    </span>

                </div>

                <p></p>

            </div>
        `;


        element
            .querySelector("p")
            .textContent =
                comment.message;


        container.appendChild(element);
    });
}


/* =========================================================
   TICKET TIMELINE
========================================================= */

function updateTimeline(ticket) {

    const timelineItems =
        document.querySelectorAll(".timeline-item");


    if (!timelineItems.length) {
        return;
    }


    let completedCount = 1;


    if (ticket.status === "Open") {

        completedCount = 1;

    } else if (ticket.status === "In Progress") {

        completedCount = 2;

    } else if (ticket.status === "Resolved") {

        completedCount = 4;
    }


    timelineItems.forEach(
        (item, index) => {

            item.classList.remove(
                "completed",
                "current"
            );


            if (index < completedCount) {

                item.classList.add(
                    "completed"
                );

            } else if (
                index === completedCount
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
        document.getElementById("ticketForm");


    if (!form) {
        return;
    }


    const description =
        document.getElementById("description");


    const characterCount =
        document.getElementById("characterCount");


    const attachment =
        document.getElementById("attachment");


    const fileName =
        document.getElementById("fileName");


    const successMessage =
        document.getElementById("successMessage");


    const ticketIdElement =
        document.getElementById("ticketId");


    const clearButton =
        document.getElementById("clearButton");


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


    /* Attachment selection */

    if (
        attachment &&
        fileName
    ) {

    attachment.addEventListener(
        "change",
        () => {

            if (!attachment.files.length) {

                fileName.textContent =
                    "PNG, JPG, PDF, DOC or TXT — Max 5MB";

                fileName.classList.remove("file-selected");  // Add this

                return;
            }


            const file =
                attachment.files[0];


            const maxSize =
                5 * 1024 * 1024;


            if (file.size > maxSize) {

                alert(
                    "File is too large. Maximum file size is 5MB."
                );


                attachment.value =
                    "";


                fileName.textContent =
                    "PNG, JPG, PDF, DOC or TXT — Max 5MB";

                fileName.classList.remove("file-selected");  // Add this

                return;
            }


            fileName.textContent =
                file.name;

            fileName.classList.add("file-selected");  // Add this
        }
    );
}


    /* Clear button */

    if (clearButton) {

        clearButton.addEventListener(
            "click",
            () => {

                form.reset();

                fileName.classList.remove("file-selected");  // Add this

                if (characterCount) {
                    characterCount.textContent =
                        "0";
                }

                if (fileName) {
                    fileName.textContent =
                        "PNG, JPG, PDF, DOC or TXT — Max 5MB";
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
        async (event) => {

            event.preventDefault();


            const title =
                document.getElementById("title")
                    .value
                    .trim();


            const category =
                document.getElementById("category")
                    .value;


            const priority =
                document.getElementById("priority")
                    .value;


            const issue =
                description.value.trim();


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


            const tickets =
                getTickets();


            const id =
                generateTicketId(tickets);


            /* Selected file information */

            const selectedFile =
                attachment &&
                attachment.files.length
                    ? attachment.files[0]
                    : null;


            const newTicket = {

                id: id,

                title: title,

                category: category,

                priority:
                    priority.charAt(0).toUpperCase() +
                    priority.slice(1),

                status: "Open",

                date:
                    new Date().toLocaleDateString(
                        "en-GB",
                        {
                            day: "2-digit",
                            month: "short",
                            year: "numeric"
                        }
                    ),

                description: issue,

                assignedAgent:
                    "Not Assigned",

                attachment: selectedFile
                    ? {
                        name: selectedFile.name,
                        type: selectedFile.type,
                        size: selectedFile.size
                    }
                    : null,

                comments: []

            };

            /* Save the actual attachment */

            if (selectedFile) {

                try {

                    await saveAttachment(
                        id,
                        selectedFile
                    );

                } catch (error) {

                    console.error(
                        "Unable to save attachment:",
                        error
                    );

                    alert(
                        "The ticket was not submitted because the attachment could not be saved."
                    );

                    return;
                }
            }

            tickets.unshift(
                newTicket
            );


            saveTickets(
                tickets
            );


            if (ticketIdElement) {

                ticketIdElement.textContent =
                    id;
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
            }


            setTimeout(
                () => {

                    window.location.href =
                        `ticket-details.html?id=${encodeURIComponent(id)}`;

                },
                1200
            );
        }
    );
}


/* =========================================================
   COMMENT FORM
========================================================= */

function setupCommentForm() {

    const form =
        document.getElementById("commentForm");


    if (!form) {
        return;
    }


    const comment =
        document.getElementById("comment");


    const commentCount =
        document.getElementById("commentCount");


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
        (event) => {

            event.preventDefault();


            const message =
                comment.value.trim();


            if (!message) {
                return;
            }


            const params =
                new URLSearchParams(
                    window.location.search
                );


            const requestedId =
                params.get("id");


            // ✅ VALIDATE ticket ID before processing comment
            if (!validateTicketId(requestedId)) {
                console.warn('Invalid ticket ID in comment form');
                return;
            }


            const tickets =
                getTickets();


            const ticket =
                tickets.find(
                    item => item.id === requestedId
                );


            if (!ticket) {
                return;
            }


            if (!ticket.comments) {

                ticket.comments = [];
            }


            ticket.comments.push({

                author: "Employee",

                time:
                    new Date().toLocaleString(
                        "en-GB",
                        {
                            day: "2-digit",
                            month: "short",
                            year: "numeric",
                            hour: "2-digit",
                            minute: "2-digit"
                        }
                    ),

                message: message

            });


            saveTickets(
                tickets
            );


            comment.value =
                "";


            if (commentCount) {

                commentCount.textContent =
                    "0";
            }


            renderComments(
                ticket
            );
        }
    );
}


/* =========================================================
   SECURITY HELPER
========================================================= */

function escapeHTML(value) {

    const element =
        document.createElement("div");


    element.textContent =
        String(value);


    return element.innerHTML;
}


/* =========================================================
   PAGE INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        const tickets =
            getTickets();


        renderDashboard(
            tickets
        );


        renderMyTickets(
            tickets
        );


        renderTicketDetails(
            tickets
        );


        setupTicketForm();


        setupCommentForm();


        /* Search / filter listeners */

        const search =
            document.getElementById("ticketSearch");


        const status =
            document.getElementById("statusFilter");


        const priority =
            document.getElementById("priorityFilter");


        if (search) {

            search.addEventListener(
                "input",
                () => {

                    myTicketsPagination.currentPage =
                        1;

                    renderMyTickets(
                        getTickets()
                    );
                }
            );
        }


        if (status) {

            status.addEventListener(
                "change",
                () => {

                    myTicketsPagination.currentPage =
                        1;

                    renderMyTickets(
                        getTickets()
                    );
                }
            );
        }


        if (priority) {

            priority.addEventListener(
                "change",
                () => {

                    myTicketsPagination.currentPage =
                        1;

                    renderMyTickets(
                        getTickets()
                    );
                }
            );
        }
    }
);