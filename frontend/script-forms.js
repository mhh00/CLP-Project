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

/* Changes made in the Ticket Information panel but not yet submitted. */

function getPendingTicketChanges() {

    if (!supportFormState) {
        return {};
    }

    const changes = {};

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

    if (supportFormState.canUpdate) {

        if (
            categorySelect &&
            categorySelect.value !==
                supportFormState.initial.category
        ) {
            changes.category =
                categorySelect.value;
        }

        if (
            prioritySelect &&
            prioritySelect.value !==
                supportFormState.initial.priority
        ) {
            changes.priority =
                prioritySelect.value;
        }

        if (
            statusSelect &&
            statusSelect.value !==
                supportFormState.initial.status
        ) {
            changes.status =
                statusSelect.value;
        }

    }

    if (
        supportFormState.canAssign &&
        agentSelect &&
        agentSelect.value !==
            supportFormState.initial.agent
    ) {
        changes.assigned_agent_id =
            agentSelect.value === ""
                ? null
                : Number(agentSelect.value);
    }

    return changes;

}

function refreshUnifiedSubmitLabel() {

    const label =
        document.getElementById(
            "commentSubmitLabel"
        );

    if (label) {
        label.textContent =
            "Send Comment";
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
        text || "";

    element.className =
        isError
            ? "form-message error"
            : "form-message";

}

function applyClosedTicketCommunicationState(
    ticket
) {

    const isClosed =
        ticket?.isClosed === true;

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

    if (!isClosed) {

        if (comment) {
            comment.disabled = false;
            comment.placeholder =
                "Write a message to the IT support team...";
        }

        if (commentLabel) {
            commentLabel.textContent =
                "Add a Comment";
        }

        if (categorySelect) {
            categorySelect.disabled =
                !supportFormState?.canUpdate;
        }

        if (prioritySelect) {
            prioritySelect.disabled =
                !supportFormState?.canUpdate;
        }

        if (statusSelect) {
            statusSelect.disabled =
                !supportFormState?.canUpdate;
        }

        if (agentSelect) {
            agentSelect.disabled =
                !supportFormState?.canAssign;
        }

        return;

    }

    if (comment) {
        comment.value = "";
        comment.disabled = true;
        comment.placeholder =
            "This ticket is resolved. Open a new ticket for further assistance.";
    }

    if (commentCount) {
        commentCount.textContent = "0";
    }

    if (commentLabel) {
        commentLabel.textContent =
            "Communication closed";
    }

    if (categorySelect) {
        categorySelect.disabled = true;
    }

    if (prioritySelect) {
        prioritySelect.disabled = true;
    }

    if (statusSelect) {
        statusSelect.disabled =
            !supportFormState?.canUpdate;
    }

    if (agentSelect) {
        agentSelect.disabled = true;
    }

    if (submitButton) {
        submitButton.disabled = true;
    }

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

    if (!comment) {
        return;
    }

    comment.addEventListener(
        "input",
        () => {
            if (commentCount) {
                commentCount.textContent =
                    comment.value.length;
            }
        }
    );

    form.addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            const message =
                comment.value.trim();

            if (!message) {
                setFormMessage(
                    "Please write a comment first.",
                    true
                );
                return;
            }

            if (supportFormState) {
                const pendingChanges =
                    getPendingTicketChanges();

                if (
                    Object.keys(
                        pendingChanges
                    ).length > 0
                ) {
                    setFormMessage(
                        "Submit the ticket update before sending this comment.",
                        true
                    );
                    return;
                }
            }

            const ticketId =
                new URLSearchParams(
                    window.location.search
                ).get("id");

            if (!ticketId) {
                return;
            }

            submitButton.disabled = true;
            setFormMessage("");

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
                                message
                            })
                    }
                );

                comment.value = "";

                if (commentCount) {
                    commentCount.textContent =
                        "0";
                }

                setFormMessage(
                    "Comment sent."
                );

            } catch (error) {

                setFormMessage(
                    error.message ||
                        "Unable to send the comment.",
                    true
                );

            } finally {

                applyClosedTicketCommunicationState(
                    window.currentTicketForForm ||
                        null
                );
,
                submitButton.disabled =
                    false;

            }

        }
    );

}
