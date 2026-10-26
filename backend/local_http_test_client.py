"""HTTP-only test client for local security integration tests.

The helpers intentionally accept only plain HTTP loopback URLs. They are for
local test tooling, not for application request handling.
"""

import http.client
from urllib.parse import urlsplit, urlunsplit

_ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "::1"}


def validate_local_http_url(url):
    """Return parsed URL only when it targets an allowed numeric loopback IP."""
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except (TypeError, ValueError) as error:
        raise ValueError("Invalid local test URL.") from error

    if (
        parsed.scheme.lower() != "http"
        or parsed.hostname not in _ALLOWED_LOOPBACK_HOSTS
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError(
            "Safety stop: tests accept only http://127.0.0.1 or http://[::1] URLs."
        )

    return parsed


def local_http_request(
    url,
    method="GET",
    data=None,
    headers=None,
    timeout=5,
    max_body_bytes=None,
):
    """Send one plain-HTTP request to a loopback address without URL handlers."""
    parsed = validate_local_http_url(url)
    target = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
    connection = http.client.HTTPConnection(
        parsed.hostname,
        parsed.port or 80,
        timeout=timeout,
    )

    try:
        connection.request(
            method,
            target,
            body=data,
            headers=headers or {},
        )
        response = connection.getresponse()
        body = (
            response.read()
            if max_body_bytes is None
            else response.read(max_body_bytes)
        )
        return response.status, response.headers, body
    finally:
        connection.close()
