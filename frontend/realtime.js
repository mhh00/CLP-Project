/* =========================================================
   SECURE IT HELPDESK - REAL-TIME POLLING
========================================================= */

/*
   Deliberately uses lightweight polling instead of WebSockets.

   Why:
   - Keeps the existing Flask architecture unchanged.
   - Requires no new backend service or dependency.
   - Avoids connection/session complexity.
   - Prevents overlapping refresh requests.
   - Pauses while the browser tab is hidden.

   Polling is near-real-time rather than instant. The default
   interval is 5 seconds, which is appropriate for this project.
========================================================= */

function startRealtimePolling(
    callback,
    {
        intervalMs = 5000,
        shouldPoll = () => true
    } = {}
) {

    if (
        typeof callback !==
        "function"
    ) {
        return () => {};
    }


    let stopped = false;
    let busy = false;


    const run =
        async () => {

            if (
                stopped ||
                busy ||
                document.hidden ||
                !shouldPoll()
            ) {
                return;
            }


            busy = true;


            try {

                await callback();

            } catch (error) {

                console.error(
                    "Real-time refresh error:",
                    error
                );

            } finally {

                busy = false;

            }

        };


    const timer =
        window.setInterval(
            run,
            intervalMs
        );


    const handleVisibilityChange =
        () => {

            if (
                !document.hidden
            ) {

                run();

            }

        };


    document.addEventListener(
        "visibilitychange",
        handleVisibilityChange
    );


    const stop =
        () => {

            if (stopped) {
                return;
            }


            stopped = true;


            window.clearInterval(
                timer
            );


            document.removeEventListener(
                "visibilitychange",
                handleVisibilityChange
            );

        };


    window.addEventListener(
        "pagehide",
        stop,
        {
            once: true
        }
    );


    return stop;
}
