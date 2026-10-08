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

    const phone =
        document.getElementById(
            "ticketUserPhone"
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

    if (phone) {
        phone.textContent =
            ticket.creatorPhone ||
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
   TICKET DETAILS ERROR STATE
========================================================= */

function showTicketLoadError(
    message
) {

    const errorContainer =
        document.getElementById(
            "ticketLoadError"
        );

    const errorMessage =
        document.getElementById(
            "ticketLoadErrorMessage"
        );

    const ticketHeader =
        document.querySelector(
            ".ticket-details-header"
        );

    const ticketGrid =
        document.querySelector(
            ".ticket-details-grid"
        );


    if (ticketHeader) {

        ticketHeader.hidden =
            true;
    }


    if (ticketGrid) {

        ticketGrid.hidden =
            true;
    }


    if (errorMessage) {

        errorMessage.textContent =
            message ||
            "The requested ticket could not be loaded.";
    }


    if (errorContainer) {

        errorContainer.hidden =
            false;
    }
}


/* =========================================================
   REAL-TIME TICKET STATE
========================================================= */

let currentTicketRealtimeFingerprint = null;


function getTicketRealtimeFingerprint(
    ticket
) {

    return JSON.stringify({
        id: ticket.id,
        title: ticket.title,
        category: ticket.category,
        description: ticket.description,
        status: ticket.status,
        priority: ticket.priority,
        assignedAgent: ticket.assignedAgent,
        isClosed: ticket.isClosed === true,
        assignedAgentId: ticket.assignedAgentId,
        comments: ticket.comments,
        history: ticket.history,
        aiPrediction: ticket.aiPrediction,
        attachment: ticket.attachment
            ? {
                name: ticket.attachment.name,
                type: ticket.attachment.type,
                size: ticket.attachment.size,
                url: ticket.attachment.url,
                downloadUrl:
                    ticket.attachment.downloadUrl
            }
            : null
    });

}


/* =========================================================
   AI SEVERITY + STAFF FEEDBACK
========================================================= */

function renderAISeverity(ticket) {

    const panel =
        document.getElementById(
            "aiSeverityPanel"
        );

    if (!panel) {
        return;
    }

    const prediction =
        ticket &&
        ticket.aiPrediction;

    const allowedSeverities = new Set([
        "Low",
        "Medium",
        "High",
        "Critical"
    ]);

    const hasPrediction =
        Boolean(
            prediction &&
            allowedSeverities.has(
                prediction.severity
            )
        );

    const canRunAssessment =
        ticket &&
        ticket.canRunAIAssessment === true;

    const severityBadge =
        document.getElementById(
            "aiSeverityBadge"
        );

    const confidence =
        document.getElementById(
            "aiConfidence"
        );

    const unavailable =
        document.getElementById(
            "aiAssessmentUnavailable"
        );

    const details =
        document.getElementById(
            "aiAssessmentDetails"
        );

    const modelVersion =
        document.getElementById(
            "aiModelVersion"
        );

    const reviewStatus =
        document.getElementById(
            "aiReviewStatus"
        );

    const safetyStatus =
        document.getElementById(
            "aiSafetyStatus"
        );

    const reviewNote =
        document.getElementById(
            "aiReviewNote"
        );

    const overrideNote =
        document.getElementById(
            "aiOverrideNote"
        );

    const hazardNote =
        document.getElementById(
            "aiHazardNote"
        );

    const actionRow =
        document.getElementById(
            "aiAssessmentActionRow"
        );

    const runButton =
        document.getElementById(
            "aiRunAssessmentButton"
        );

    const message =
        document.getElementById(
            "aiAssessmentMessage"
        );

    const feedbackRow =
        document.getElementById(
            "aiFeedbackRow"
        );

    const correctionRow =
        document.getElementById(
            "aiCorrectionRow"
        );

    const reviewedNote =
        document.getElementById(
            "aiReviewedNote"
        );

    if (!hasPrediction) {

        if (severityBadge) {
            severityBadge.textContent =
                "Unavailable";

            severityBadge.className =
                "ai-severity-badge unavailable";
        }

        if (confidence) {
            confidence.textContent =
                "Assessment not available";
        }

        if (unavailable) {
            unavailable.hidden = false;
        }

        if (details) {
            details.hidden = true;
        }

        if (reviewNote) {
            reviewNote.hidden = true;
        }

        if (overrideNote) {
            overrideNote.hidden = true;
        }

        if (hazardNote) {
            hazardNote.hidden = true;
        }

        if (feedbackRow) {
            feedbackRow.hidden = true;
        }

        if (correctionRow) {
            correctionRow.hidden = true;
        }

        if (reviewedNote) {
            reviewedNote.hidden = true;
        }

        if (actionRow) {
            actionRow.hidden =
                !canRunAssessment;
        }

        if (runButton && canRunAssessment) {

            runButton.disabled = false;
            runButton.textContent =
                "Run AI Assessment";

            runButton.onclick = async () => {

                runButton.disabled = true;

                if (message) {
                    message.hidden = false;
                    message.textContent =
                        "Running AI assessment...";
                }

                try {

                    await apiRequest(
                        `/api/tickets/${encodeURIComponent(ticket.id)}/ai-assess`,
                        {
                            method: "POST"
                        }
                    );

                    await renderTicketDetails();

                } catch (error) {

                    runButton.disabled = false;

                    if (message) {
                        message.hidden = false;
                        message.textContent =
                            error && error.message
                                ? error.message
                                : "Could not run the AI assessment.";
                    }
                }
            };
        }

        panel.hidden =
            !canRunAssessment;

        return;
    }

    if (unavailable) {
        unavailable.hidden = true;
    }

    if (severityBadge) {

        severityBadge.textContent =
            prediction.severity;

        severityBadge.className =
            "ai-severity-badge " +
            prediction.severity.toLowerCase();
    }

    if (confidence) {

        const score =
            Number(
                prediction.confidence
            );

        confidence.textContent =
            Number.isFinite(score)
                ? `${(score * 100).toFixed(1)}% confidence`
                : "Confidence unavailable";
    }

    if (details) {
        details.hidden = false;
    }

    if (modelVersion) {
        modelVersion.textContent =
            prediction.modelVersion ||
            "Unavailable";
    }

    if (reviewStatus) {
        reviewStatus.textContent =
            prediction.needsReview === true
                ? "Human review recommended"
                : "No review flag";
    }

    if (safetyStatus) {
        safetyStatus.textContent =
            prediction.safetyHazard === true
                ? "Possible hazard detected"
                : "No safety hazard detected";
    }

    if (reviewNote) {
        reviewNote.hidden =
            prediction.needsReview !== true;
    }

    if (overrideNote) {
        overrideNote.hidden =
            ticket.priority ===
            prediction.severity;
    }

    if (hazardNote) {
        hazardNote.hidden =
            prediction.safetyHazard !== true;
    }

    if (actionRow) {
        actionRow.hidden = true;
    }

    renderAIFeedback(ticket);

    panel.hidden = false;
}


function renderAIFeedback(ticket) {

    const row =
        document.getElementById(
            "aiFeedbackRow"
        );

    const correctButton =
        document.getElementById(
            "aiCorrectButton"
        );

    const incorrectButton =
        document.getElementById(
            "aiIncorrectButton"
        );

    const correctionRow =
        document.getElementById(
            "aiCorrectionRow"
        );

    const correctionSelect =
        document.getElementById(
            "aiCorrectionPriority"
        );

    const submitCorrectionButton =
        document.getElementById(
            "aiSubmitCorrectionButton"
        );

    const reviewedNote =
        document.getElementById(
            "aiReviewedNote"
        );

    const reviewed =
        ticket.priorityReviewed === true;

    const canFeedback =
        ticket.canConfirmPriority === true &&
        !reviewed;

    if (reviewedNote) {
        reviewedNote.hidden =
            !reviewed;
    }

    if (!row) {
        return;
    }

    row.hidden =
        !canFeedback;

    if (correctionRow) {
        correctionRow.hidden = true;
    }

    if (!canFeedback) {
        return;
    }

    if (correctButton) {

        correctButton.disabled = false;

        correctButton.onclick =
            async () => {

                correctButton.disabled =
                    true;

                try {

                    await apiRequest(
                        `/api/tickets/${encodeURIComponent(ticket.id)}/ai-feedback`,
                        {
                            method: "POST",
                            headers: {
                                "Content-Type":
                                    "application/json"
                            },
                            body: JSON.stringify({
                                feedback:
                                    "correct"
                            })
                        }
                    );

                    await renderTicketDetails();

                } catch (error) {

                    correctButton.disabled =
                        false;

                    showAIFeedbackMessage(
                        error
                    );
                }
            };
    }

    if (incorrectButton) {

        incorrectButton.disabled = false;

        incorrectButton.onclick =
            () => {

                if (correctionSelect) {

                    correctionSelect.value =
                        ticket.priority;
                }

                if (correctionRow) {
                    correctionRow.hidden =
                        false;
                }
            };
    }

    if (submitCorrectionButton) {

        submitCorrectionButton.disabled =
            false;

        submitCorrectionButton.onclick =
            async () => {

                const correctedPriority =
                    correctionSelect
                        ? correctionSelect.value
                        : "";

                if (
                    !correctedPriority ||
                    correctedPriority ===
                    ticket.priority
                ) {

                    showAIFeedbackMessage({
                        message:
                            "Choose a different priority to record an incorrect AI prediction."
                    });

                    return;
                }

                submitCorrectionButton.disabled =
                    true;

                try {

                    await apiRequest(
                        `/api/tickets/${encodeURIComponent(ticket.id)}/ai-feedback`,
                        {
                            method: "POST",
                            headers: {
                                "Content-Type":
                                    "application/json"
                            },
                            body: JSON.stringify({
                                feedback:
                                    "incorrect",
                                corrected_priority:
                                    correctedPriority
                            })
                        }
                    );

                    await renderTicketDetails();

                } catch (error) {

                    submitCorrectionButton.disabled =
                        false;

                    showAIFeedbackMessage(
                        error
                    );
                }
            };
    }
}


function showAIFeedbackMessage(error) {

    const message =
        document.getElementById(
            "aiAssessmentMessage"
        );

    if (!message) {
        return;
    }

    message.textContent =
        error && error.message
            ? error.message
            : "Could not save AI feedback.";

    message.hidden = false;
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

        showTicketLoadError(
            "No ticket ID was provided."
        );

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


        currentTicketRealtimeFingerprint =
            getTicketRealtimeFingerprint(
                ticket
            );


        const errorContainer =
            document.getElementById(
                "ticketLoadError"
            );


        const ticketHeader =
            document.querySelector(
                ".ticket-details-header"
            );


        const ticketGrid =
            document.querySelector(
                ".ticket-details-grid"
            );


        if (errorContainer) {

            errorContainer.hidden =
                true;
        }


        if (ticketHeader) {

            ticketHeader.hidden =
                false;
        }


        if (ticketGrid) {

            ticketGrid.hidden =
                false;
        }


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

        renderAISeverity(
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

        if (
            typeof applyClosedTicketCommunicationState ===
            "function"
        ) {
            applyClosedTicketCommunicationState(
                ticket
            );
        }

        if (
            typeof setupTicketWorkflowActions ===
            "function"
        ) {
            setupTicketWorkflowActions(
                ticket
            );
        }


    } catch (error) {

        console.error(
            "Unable to load ticket:",
            error
        );


        showTicketLoadError(
            error.message ||
            "The requested ticket could not be loaded."
        );
    }
}


/* =========================================================
   REAL-TIME TICKET DETAILS
========================================================= */

async function refreshTicketDetailsRealtime() {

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
        return;
    }


    const data =
        await apiRequest(
            `/api/tickets/${encodeURIComponent(ticketId)}`
        );


    if (!data || !data.ticket) {
        return;
    }


    const ticket =
        data.ticket;


    const fingerprint =
        getTicketRealtimeFingerprint(
            ticket
        );


    if (
        fingerprint ===
        currentTicketRealtimeFingerprint
    ) {
        return;
    }


    currentTicketRealtimeFingerprint =
        fingerprint;


    const ticketTitle =
        document.getElementById(
            "ticketTitle"
        );

    const ticketIdElement =
        document.getElementById(
            "ticketId"
        );

    const ticketCategory =
        document.getElementById(
            "ticketCategory"
        );

    const ticketDate =
        document.getElementById(
            "ticketDate"
        );

    const ticketDescription =
        document.getElementById(
            "ticketDescription"
        );


    if (ticketTitle) {
        ticketTitle.textContent =
            ticket.title;
    }


    if (ticketIdElement) {
        ticketIdElement.textContent =
            `#${ticket.id}`;
    }


    if (ticketCategory) {
        ticketCategory.textContent =
            ticket.category;
    }


    if (ticketDate) {
        ticketDate.textContent =
            `Submitted ${ticket.date}`;
    }


    if (ticketDescription) {
        ticketDescription.textContent =
            ticket.description;
    }


    const statusElement =
        document.getElementById(
            "ticketStatus"
        );

    const sidebarStatus =
        document.getElementById(
            "sidebarStatus"
        );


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

    if (statusElement) {

        statusElement.textContent =
            ticket.status;

        statusElement.className =
            `my-ticket-status ${statusClass}`;
    }


    if (sidebarStatus) {
        sidebarStatus.textContent =
            ticket.status;
    }


    const priorityElement =
        document.getElementById(
            "ticketPriority"
        );

    const sidebarPriority =
        document.getElementById(
            "sidebarPriority"
        );


    if (priorityElement) {

        priorityElement.textContent =
            `${ticket.priority} Priority`;

        priorityElement.className =
            `ticket-detail-priority ${ticket.priority.toLowerCase()}`;
    }


    if (sidebarPriority) {

        sidebarPriority.textContent =
            ticket.priority;

        sidebarPriority.className =
            `detail-value-${ticket.priority.toLowerCase()}`;
    }


    const assignedAgent =
        document.getElementById(
            "assignedAgent"
        );


    if (assignedAgent) {
        assignedAgent.textContent =
            ticket.assignedAgent ||
            "Not Assigned";
    }


    setupTicketUser(
        ticket
    );


    renderComments(
        ticket
    );


    renderActivity(
        ticket
    );


    renderAISeverity(
        ticket
    );


    updateTimeline(
        ticket
    );


    renderAttachment(
        ticket
    );

    if (
        typeof applyClosedTicketCommunicationState ===
        "function"
    ) {
        applyClosedTicketCommunicationState(
            ticket
        );
    }

    if (
        typeof setupTicketWorkflowActions ===
        "function"
    ) {
        setupTicketWorkflowActions(
            ticket
        );
    }


    /*
       Never overwrite support-control edits while the agent
       is preparing an update or typing a comment.
    */

    const comment =
        document.getElementById(
            "comment"
        );


    const hasComment =
        comment &&
        comment.value.trim() !== "";


    let hasPendingChanges =
        false;


    if (
        typeof getPendingTicketChanges ===
        "function"
    ) {

        hasPendingChanges =
            Object.keys(
                getPendingTicketChanges()
            ).length > 0;

    }


    if (
        !hasComment &&
        !hasPendingChanges &&
        supportFormState
    ) {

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
        }


        if (agentSelect) {

            agentSelect.value =
                ticket.assignedAgentId
                    === null ||
                ticket.assignedAgentId
                    === undefined
                    ? ""
                    : String(
                        ticket.assignedAgentId
                    );
        }


        supportFormState.initial = {

            priority:
                prioritySelect
                    ? prioritySelect.value
                    : "",

            agent:
                agentSelect
                    ? agentSelect.value
                    : ""
        };


        refreshUnifiedSubmitLabel();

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

        case "Category Changed":

            return {
                marker: "◆",
                title: `Category changed to ${newValue}`,
                text: `${user} changed the category from ${oldValue} to ${newValue}.`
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

        return {
            title: "Resolved",
            text: "The issue has been marked as resolved."
        };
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

    if (timelineItems.length < 4) {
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

    let completedCount = 1;

    if (
        assigned ||
        status !== "Open"
    ) {
        completedCount = 2;
    }

    if (status === "In Progress") {
        completedCount = 3;
    }

    if (
        status === "Resolved" ||
        ticket.isClosed === true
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
                status === "Resolved" ||
                ticket.isClosed === true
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

            if (index < completedCount) {
                item.classList.add("completed");
            } else if (index === completedCount) {
                item.classList.add("current");
            }

            const dot =
                item.querySelector(
                    ".timeline-dot"
                );

            const title =
                item.querySelector(
                    "strong"
                );

            const textElement =
                item.querySelector(
                    "span"
                );

            if (dot) {
                dot.textContent =
                    index < completedCount
                        ? "✓"
                        : String(index + 1);
            }

            if (title) {
                title.textContent =
                    steps[index].title;
            }

            if (textElement) {
                textElement.textContent =
                    steps[index].text;
            }

        }
    );

}




