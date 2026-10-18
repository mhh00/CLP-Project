/* =========================================================
   ADMINISTRATOR AUDIT LOGS
========================================================= */

let currentPage = 1;
let totalPages = 1;
let expandedAuditGroups = new Set();


function escapeHtml(value) {

    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");

}


function getAuditActionClass(action) {

    const value = String(action || "")
        .toLowerCase();

    if (
        value.includes("failed") ||
        value.includes("lockout triggered") ||
        value.includes("attempts blocked")
    ) {
        return "danger";
    }

    if (value.includes("lockout lifted")) {
        return "success";
    }

    if (value.includes("password")) {
        return "security";
    }

    if (value.includes("created") || value === "login successful") {
        return "success";
    }

    if (value.includes("changed") || value.includes("updated")) {
        return "changed";
    }

    return "default";

}


function formatAuditDetails(log) {

    const details = String(log.details || "—");

    if (log.action === "User Updated") {
        return details
            .split("; ")
            .map(part => escapeHtml(part))
            .join("<br>");
    }

    return escapeHtml(details);

}


function formatDate(value) {

    if (!value) {
        return "—";
    }

    // The backend stores timestamps in UTC. Older API responses may contain
    // timezone-naive ISO strings (for example 2026-10-18T07:00:00), which
    // JavaScript otherwise interprets as local time instead of UTC.
    let normalizedValue = value;

    if (
        typeof value === "string" &&
        /^\d{4}-\d{2}-\d{2}T.*$/.test(value) &&
        !/(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)
    ) {
        normalizedValue = value + "Z";
    }

    const date = new Date(normalizedValue);

    if (Number.isNaN(date.getTime())) {
        return value;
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



async function loadAuditLogs(page = 1) {

    const searchInput =
        document.getElementById(
            "auditSearch"
        );

    const categoryFilter =
        document.getElementById(
            "auditCategory"
        );

    const search =
        searchInput
            ? searchInput.value.trim()
            : "";

    const category =
        categoryFilter
            ? categoryFilter.value
            : "";

    const params =
        new URLSearchParams();

    params.set(
        "page",
        page
    );

    params.set(
        "perPage",
        "20"
    );

    if (search) {

        params.set(
            "search",
            search
        );

    }

    if (category) {

        params.set(
            "category",
            category
        );

    }

    try {

        const response =
            await fetch(
                "/api/admin/audit-logs?" +
                params.toString(),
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
                "/admin-reauth.html?next=/audit-logs.html";

            return;
        }

        const data =
            await response.json();

        if (
            !response.ok ||
            !data.success
        ) {

            showAuditMessage(
                data.message ||
                "Unable to load audit logs.",
                true
            );

            return;
        }

        currentPage =
            data.pagination.page;

        totalPages =
            data.pagination.totalPages;

        renderAuditLogs(
            data.logs
        );

        updatePagination(
            data.pagination
        );

    } catch (error) {

        console.error(
            "Audit log error:",
            error
        );

        showAuditMessage(
            "Unable to load audit logs.",
            true
        );

    }

}



function renderAuditAction(
    log,
    isGrouped = false
) {

    const category =
        escapeHtml(
            log.category || "Admin"
        );

    const actionText =
        log.action +
        (
            isGrouped
                ? " ×" + log.count
                : ""
        );

    const actionBadge = `
        <span class="audit-action-badge ${getAuditActionClass(log.action)}">
            ${escapeHtml(actionText)}
        </span>
    `;

    if (isGrouped) {

        return `
            <div class="audit-action-cell">

                <span class="audit-category-label">
                    ${category}
                </span>

                <button
                    type="button"
                    class="audit-group-toggle"
                    data-group-key="${escapeHtml(log.groupKey)}"
                    aria-expanded="${expandedAuditGroups.has(log.groupKey)}"
                    aria-controls="audit-group-${escapeHtml(log.groupKey)}"
                >
                    ${actionBadge}

                    <span
                        class="audit-group-chevron"
                        aria-hidden="true"
                    >
                        ${
                            expandedAuditGroups.has(
                                log.groupKey
                            )
                                ? "▴"
                                : "▾"
                        }
                    </span>

                </button>

            </div>
        `;

    }

    return `
        <div class="audit-action-cell">

            <span class="audit-category-label">
                ${category}
            </span>

            ${actionBadge}

        </div>
    `;

}


function renderAuditTableRow(
    log,
    options = {}
) {

    const isChild =
        options.isChild === true;

    const grouped =
        options.grouped === true;

    const extraClass =
        isChild
            ? " audit-group-entry"
            : grouped
                ? " audit-group-summary"
                : "";

    const groupAttribute =
        grouped
            ? ' data-group-key="' +
              escapeHtml(log.groupKey) +
              '"'
            : "";

    return `
        <div
            class="audit-table-row${extraClass}"${groupAttribute}
        >

            <div class="audit-date-cell">
                ${escapeHtml(
                    formatDate(
                        log.createdAt
                    )
                )}
            </div>

            <div class="audit-user-cell">
                <strong>
                    ${escapeHtml(
                        log.username || "System"
                    )}
                </strong>

                <span>
                    ${escapeHtml(
                        log.role || "—"
                    )}
                </span>
            </div>

            <div>
                ${renderAuditAction(
                    log,
                    grouped
                )}
            </div>

            <div class="audit-details-cell">
                ${formatAuditDetails(log)}
            </div>

            <div class="audit-ip-cell">
                ${escapeHtml(
                    log.ipAddress || "—"
                )}
            </div>

        </div>
    `;

}


function renderAuditLogs(
    logs
) {

    const container =
        document.getElementById(
            "auditLogRows"
        );

    if (!container) {
        return;
    }

    if (!logs.length) {

        container.innerHTML = `
            <div class="audit-empty-state">
                No audit log entries found.
            </div>
        `;

        return;
    }

    container.innerHTML =
        logs.map(
            log => {

                if (
                    !log.grouped ||
                    !log.entries ||
                    !log.entries.length
                ) {

                    return renderAuditTableRow(
                        log
                    );

                }

                const expanded =
                    expandedAuditGroups.has(
                        log.groupKey
                    );

                return `
                    <div class="audit-log-group">

                        ${renderAuditTableRow(
                            log,
                            {
                                grouped: true
                            }
                        )}

                        <div
                            id="audit-group-${escapeHtml(log.groupKey)}"
                            class="audit-group-details"
                            ${expanded ? "" : "hidden"}
                        >
                            ${log.entries.map(
                                entry =>
                                    renderAuditTableRow(
                                        entry,
                                        {
                                            isChild: true
                                        }
                                    )
                            ).join("")}
                        </div>

                    </div>
                `;

            }
        ).join("");

}


function updatePagination(pagination) {

    const pageLabel =
        document.getElementById("auditPageLabel");

    const previousButton =
        document.getElementById("auditPrevious");

    const nextButton =
        document.getElementById("auditNext");

    if (pageLabel) {
        pageLabel.textContent =
            `Page ${pagination.page} of ${pagination.totalPages}`;
    }

    if (previousButton) {
        previousButton.disabled =
            !pagination.hasPrevious;
    }

    if (nextButton) {
        nextButton.disabled =
            !pagination.hasNext;
    }

}


function showAuditMessage(message, isError = false) {

    const container =
        document.getElementById("auditLogRows");

    if (!container) {
        return;
    }

    container.innerHTML = `
        <div class="audit-empty-state ${isError ? "error" : ""}">
            ${escapeHtml(message)}
        </div>
    `;

}


function applyAuditFilters() {

    currentPage = 1;
    loadAuditLogs(1);

}


function changeAuditPage(direction) {

    const nextPage =
        currentPage + direction;

    if (
        nextPage < 1 ||
        nextPage > totalPages
    ) {
        return;
    }

    loadAuditLogs(nextPage);

}



function setAuditExportPasswordMessage(
    message
) {

    const element =
        document.getElementById(
            "auditExportPasswordMessage"
        );

    if (!element) {
        return;
    }

    element.textContent =
        message || "";

}


function openAuditExportPasswordModal(
    initialMessage = ""
) {

    return new Promise(
        resolve => {

            const modal =
                document.getElementById(
                    "auditExportPasswordModal"
                );

            const form =
                document.getElementById(
                    "auditExportPasswordForm"
                );

            const passwordInput =
                document.getElementById(
                    "auditExportPassword"
                );

            const confirmButton =
                document.getElementById(
                    "confirmAuditExportPassword"
                );

            const closeButton =
                document.getElementById(
                    "closeAuditExportPassword"
                );

            const cancelButton =
                document.getElementById(
                    "cancelAuditExportPassword"
                );

            if (
                !modal ||
                !form ||
                !passwordInput ||
                !confirmButton
            ) {

                resolve(null);
                return;

            }

            passwordInput.value = "";
            confirmButton.disabled = false;

            setAuditExportPasswordMessage(
                initialMessage
            );

            modal.hidden = false;

            let settled = false;

            const finish = value => {

                if (settled) {
                    return;
                }

                settled = true;

                modal.hidden = true;
                form.onsubmit = null;
                passwordInput.value = "";

                resolve(value);

            };

            closeButton.onclick =
                () => finish(null);

            cancelButton.onclick =
                () => finish(null);

            form.onsubmit =
                event => {

                    event.preventDefault();

                    const password =
                        passwordInput.value;

                    if (!password) {

                        setAuditExportPasswordMessage(
                            "Password is required."
                        );

                        passwordInput.focus();

                        return;

                    }

                    finish(password);

                };

            setTimeout(
                () => passwordInput.focus(),
                0
            );

        }
    );

}


async function exportAuditLogs() {

    const searchInput =
        document.getElementById("auditSearch");

    const categoryFilter =
        document.getElementById(
            "auditCategory"
        );

    const search =
        searchInput
            ? searchInput.value.trim()
            : "";

    const category =
        categoryFilter
            ? categoryFilter.value
            : "";

    const exportButton =
        document.getElementById("auditExport");

    if (exportButton) {
        exportButton.disabled = true;
    }

    let passwordMessage = "";

    while (true) {

        const adminPassword =
            await openAuditExportPasswordModal(
                passwordMessage
            );

        passwordMessage = "";

        if (!adminPassword) {

            if (exportButton) {
                exportButton.disabled = false;
            }

            return;
        }

        if (exportButton) {
            exportButton.textContent = "Preparing...";
        }

        const params =
            new URLSearchParams();

        if (search) {
            params.set("search", search);
        }

        if (category) {
            params.set("category", category);
        }

        try {

            const response =
                await fetch(
                    "/api/admin/audit-logs/export?" +
                    params.toString(),
                    {
                        method: "POST",
                        credentials: "same-origin",
                        headers: {
                            "Content-Type":
                                "application/json"
                        },
                        body: JSON.stringify({
                            adminPassword
                        })
                    }
                );

            if (response.status === 401) {

                let data = null;

                try {
                    data = await response.json();
                } catch (error) {
                    data = null;
                }

                if (
                    data?.code ===
                        "ADMIN_ACTION_PASSWORD_REQUIRED"
                    ||
                    data?.code ===
                        "ADMIN_ACTION_PASSWORD_INVALID"
                ) {

                    passwordMessage =
                        data.message ||
                        "Incorrect administrator password.";

                    continue;

                }

                window.location.href =
                    "/login.html";

                return;

            }

            if (response.status === 403) {

                window.location.href =
                    "/admin-reauth.html?next=/audit-logs.html";

                return;

            }

            if (!response.ok) {

                let message =
                    "Unable to export audit logs.";

                try {

                    const data =
                        await response.json();

                    message =
                        data.message ||
                        message;

                } catch (error) {
                    // Keep the default message.
                }

                showAuditMessage(
                    message,
                    true
                );

                return;

            }

            const blob =
                await response.blob();

            const disposition =
                response.headers.get(
                    "Content-Disposition"
                );

            let filename =
                "audit-logs-export.txt";

            const filenameMatch =
                disposition
                    ? disposition.match(
                        /filename="([^"]+)"/i
                    )
                    : null;

            if (
                filenameMatch &&
                filenameMatch[1]
            ) {
                filename =
                    filenameMatch[1];
            }

            const url =
                URL.createObjectURL(blob);

            const link =
                document.createElement("a");

            link.href = url;
            link.download = filename;

            document.body.appendChild(link);

            link.click();

            link.remove();

            URL.revokeObjectURL(url);

            return;

        } catch (error) {

            console.error(
                "Audit log export error:",
                error
            );

            showAuditMessage(
                "Unable to export audit logs.",
                true
            );

            return;

        } finally {

            if (exportButton) {
                exportButton.disabled = false;
                exportButton.textContent = "Export TXT";
            }

        }

    }

}


document.addEventListener(
    "DOMContentLoaded",
    () => {

        const searchInput =
            document.getElementById("auditSearch");

        const categoryFilter =
            document.getElementById(
                "auditCategory"
            );

        const previousButton =
            document.getElementById("auditPrevious");

        const nextButton =
            document.getElementById("auditNext");


        const auditRowsContainer =
            document.getElementById(
                "auditLogRows"
            );

        if (auditRowsContainer) {

            auditRowsContainer.addEventListener(
                "click",
                event => {

                    const button =
                        event.target.closest(
                            ".audit-group-toggle"
                        );

                    if (!button) {
                        return;
                    }

                    const groupKey =
                        button.dataset.groupKey;

                    const details =
                        document.getElementById(
                            "audit-group-" +
                            groupKey
                        );

                    if (!groupKey || !details) {
                        return;
                    }

                    const expanded =
                        expandedAuditGroups.has(
                            groupKey
                        );

                    if (expanded) {

                        expandedAuditGroups.delete(
                            groupKey
                        );

                    } else {

                        expandedAuditGroups.add(
                            groupKey
                        );

                    }

                    const nextExpanded =
                        !expanded;

                    details.hidden =
                        !nextExpanded;

                    button.setAttribute(
                        "aria-expanded",
                        String(nextExpanded)
                    );

                    const chevron =
                        button.querySelector(
                            ".audit-group-chevron"
                        );

                    if (chevron) {

                        chevron.textContent =
                            nextExpanded
                                ? "▴"
                                : "▾";

                    }

                }
            );

        }


        if (searchInput) {
            searchInput.addEventListener(
                "keydown",
                (event) => {

                    if (event.key === "Enter") {
                        applyAuditFilters();
                    }

                }
            );
        }

        if (categoryFilter) {
            categoryFilter.addEventListener(
                "change",
                applyAuditFilters
            );
        }

        if (previousButton) {
            previousButton.addEventListener(
                "click",
                () => changeAuditPage(-1)
            );
        }

        if (nextButton) {
            nextButton.addEventListener(
                "click",
                () => changeAuditPage(1)
            );
        }

        const exportButton =
            document.getElementById("auditExport");

        if (exportButton) {
            exportButton.addEventListener(
                "click",
                exportAuditLogs
            );
        }


        if (
            typeof startRealtimePolling ===
            "function"
        ) {

            startRealtimePolling(
                async () => {

                    const exportModal =
                        document.getElementById(
                            "auditExportPasswordModal"
                        );

                    if (
                        exportModal &&
                        !exportModal.hidden
                    ) {
                        return;
                    }

                    await loadAuditLogs(
                        currentPage
                    );

                },
                {
                    intervalMs: 5000
                }
            );

        }

        loadAuditLogs();

    }
);