/* Same-origin CSRF protection for all mutating API fetch calls. */
(function installCsrfFetchProtection() {
    const nativeFetch = window.fetch.bind(window);
    const safeMethods = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);
    let csrfToken = null;
    let csrfTokenPromise = null;

    async function getCsrfToken() {
        if (csrfToken) {
            return csrfToken;
        }

        if (!csrfTokenPromise) {
            csrfTokenPromise = (async () => {
                const response = await nativeFetch("/api/csrf-token", {
                    method: "GET",
                    credentials: "same-origin",
                    cache: "no-store",
                    headers: { "Accept": "application/json" }
                });

                if (!response.ok) {
                    throw new Error("Unable to obtain the request security token.");
                }

                const data = await response.json();

                if (typeof data.csrfToken !== "string" || data.csrfToken.length < 20) {
                    throw new Error("The server returned an invalid request security token.");
                }

                csrfToken = data.csrfToken;
                return csrfToken;
            })().finally(() => {
                csrfTokenPromise = null;
            });
        }

        return csrfTokenPromise;
    }

    async function isCsrfFailure(response) {
        if (response.status !== 400) {
            return false;
        }

        try {
            const body = await response.clone().json();
            return body && body.code === "CSRF_TOKEN_INVALID";
        } catch (error) {
            return false;
        }
    }

    window.fetch = async function csrfAwareFetch(input, init = {}) {
        let requestUrl;

        try {
            requestUrl = new URL(
                input instanceof Request ? input.url : String(input),
                window.location.href
            );
        } catch (error) {
            return nativeFetch(input, init);
        }

        const options = init || {};
        const method = String(
            options.method || (input instanceof Request ? input.method : "GET")
        ).toUpperCase();

        const needsToken = (
            requestUrl.origin === window.location.origin
            && requestUrl.pathname.startsWith("/api/")
            && !safeMethods.has(method)
        );

        if (!needsToken) {
            return nativeFetch(input, init);
        }

        const isRequestObject = input instanceof Request;
        const baseHeaders = new Headers(
            isRequestObject ? input.headers : undefined
        );

        if (options.headers) {
            new Headers(options.headers).forEach((value, key) => {
                baseHeaders.set(key, value);
            });
        }

        const sendWithToken = token => {
            const headers = new Headers(baseHeaders);
            headers.set("X-CSRF-Token", token);
            return nativeFetch(input, { ...options, headers });
        };

        let token = await getCsrfToken();
        let response = await sendWithToken(token);

        // A login replaces the Flask session; logout clears it. Drop the cached
        // token so a later API mutation obtains a token for the new session.
        if (
            response.ok
            && (
                requestUrl.pathname === "/api/auth/login"
                || requestUrl.pathname === "/api/auth/logout"
            )
        ) {
            csrfToken = null;
        }

        // Recover once when a long-open page has a stale token after its session
        // expires. The app currently sends string URLs, so their bodies can be
        // safely reused for this single retry.
        if (!isRequestObject && await isCsrfFailure(response)) {
            csrfToken = null;
            token = await getCsrfToken();
            response = await sendWithToken(token);

            if (
                response.ok
                && (
                    requestUrl.pathname === "/api/auth/login"
                    || requestUrl.pathname === "/api/auth/logout"
                )
            ) {
                csrfToken = null;
            }
        }

        return response;
    };
})();
