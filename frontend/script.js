/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    async () => {

        if (
            typeof setupTicketForm ===
            "function"
        ) {

            setupTicketForm();
        }


        if (
            typeof setupCommentForm ===
            "function"
        ) {

            setupCommentForm();
        }


        if (
            typeof setupTicketUserModal ===
            "function"
        ) {

            setupTicketUserModal();
        }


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


                if (
                    typeof startRealtimePolling ===
                    "function"
                ) {

                    startRealtimePolling(
                        refreshTicketDetailsRealtime,
                        {
                            intervalMs: 5000,
                            shouldPoll: () => {

                                const errorContainer =
                                    document.getElementById(
                                        "ticketLoadError"
                                    );

                                return !(
                                    errorContainer &&
                                    !errorContainer.hidden
                                );

                            }
                        }
                    );

                }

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