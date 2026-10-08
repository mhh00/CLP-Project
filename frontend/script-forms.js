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


            const issue =
                description
                    .value
                    .trim();


            if (
                !title ||
                !category ||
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

        const pendingChanges =
            getPendingTicketChanges();

        commentLabel.textContent =
            pendingChanges.status === "Resolved"
                ? "Resolution Note (required)"
                : "Add a Comment (optional)";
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

function applyClosedTicketCommunicationState(
    ticket
) {

    const isClosed =
        ticket?.status === "Closed";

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

    const commentLabel =
        document.getElementById(
            "commentLabel"
        );

    const management =
        document.getElementById(
            "supportManagement"
        );

    const managementToggle =
        document.getElementById(
            "ticketManagementToggle"
        );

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

    const message =
        document.getElementById(
            "commentFormMessage"
        );

    if (!isClosed) {

        if (comment) {
            comment.disabled = false;
            comment.placeholder =
                "Write a message to the IT support team...";
        }

        if (commentLabel) {
            commentLabel.textContent =
                supportFormState &&
                supportFormState.canUpdate
                    ? "Add a Comment (optional)"
                    : "Add a Comment";
        }

        if (message && message.textContent ===
            "This ticket is closed. Open a new ticket for further assistance.") {
            message.textContent = "";
        }

        if (statusSelect) {
            statusSelect.disabled =
                !supportFormState?.canUpdate;
        }

        if (prioritySelect) {
            prioritySelect.disabled =
                !supportFormState?.canUpdate;
        }

        if (agentSelect) {
            agentSelect.disabled =
                !supportFormState?.canAssign;
        }

        if (managementToggle && supportFormState) {
            managementToggle.hidden =
                !supportFormState.canUpdate &&
                !supportFormState.canAssign;
        }

        refreshUnifiedSubmitLabel();
        return;
    }

    if (comment) {
        comment.value = "";
        comment.disabled = true;
        comment.placeholder =
            "This ticket is closed. Open a new ticket for further assistance.";
    }

    if (commentCount) {
        commentCount.textContent = "0";
    }

    if (commentLabel) {
        commentLabel.textContent =
            "Communication closed";
    }

    if (message) {
        message.textContent =
            "This ticket is closed. Open a new ticket for further assistance.";
        message.className =
            "form-message";
    }

    if (statusSelect) {
        statusSelect.disabled =
            !supportFormState?.canUpdate;
    }

    if (prioritySelect) {
        prioritySelect.disabled = true;
    }

    if (agentSelect) {
        agentSelect.disabled = true;
    }

    if (supportFormState?.canUpdate) {

        if (managementToggle) {
            managementToggle.hidden = false;
        }

        if (management) {
            management.hidden = true;
        }

        refreshUnifiedSubmitLabel();

    } else {

        if (managementToggle) {
            managementToggle.hidden = true;
        }

        if (management) {
            management.hidden = true;
        }

        if (submitButton) {
            submitButton.disabled = true;
        }
    }
}


/* =========================================================
   RESOLUTION NOTE VALIDATION
========================================================= */

function validateResolutionNote(
    changes,
    message
) {

    if (
        changes.status === "Resolved" &&
        !message
    ) {

        setFormMessage(
            "A resolution note is required before marking the ticket as Resolved.",
            true
        );

        return false;
    }

    return true;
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
                hasChanges &&
                !validateResolutionNote(
                    changes,
                    message
                )
            ) {
                return;
            }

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

