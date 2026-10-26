"""Local-only integration tests for the Nginx DoS safeguards.

Run with the protected Docker stack already running:
    python backend/test_nginx_hardening.py

The script refuses non-numeric-loopback URLs and uses only a short local burst, one
oversized request, four slow clients, and a 52-connection local check. Do not
point it at a public or third-party server.
"""

import argparse
import collections
import json
import select
import socket
import time
import urllib.parse

from local_http_test_client import local_http_request, validate_local_http_url


def http_request(url, method="GET", data=None, headers=None, timeout=5):
    try:
        return local_http_request(
            url,
            method=method,
            data=data,
            headers=headers,
            timeout=timeout,
            max_body_bytes=1024,
        )
    except Exception as error:
        return None, {}, str(error).encode("utf-8", errors="replace")


def assert_loopback(base_url):
    try:
        validate_local_http_url(base_url)
    except ValueError as error:
        raise SystemExit(str(error)) from error




def check_security_headers(headers, context):
    """Validate browser security headers on normal and Nginx error responses."""
    ok = True
    if headers.get("X-Frame-Options", "").lower() != "deny":
        print(f"FAIL: {context} missing X-Frame-Options: DENY.")
        ok = False
    if headers.get("X-Content-Type-Options", "").lower() != "nosniff":
        print(f"FAIL: {context} missing X-Content-Type-Options: nosniff.")
        ok = False

    csp = headers.get("Content-Security-Policy", "")
    directives = [part.strip() for part in csp.split(";") if part.strip()]
    script_directive = next((item for item in directives if item.startswith("script-src ")), "")
    style_directive = next((item for item in directives if item.startswith("style-src ")), "")
    permissions_policy = headers.get("Permissions-Policy", "")
    for header, expected in (
        ("Cross-Origin-Opener-Policy", "same-origin"),
        ("Cross-Origin-Embedder-Policy", "require-corp"),
        ("Cross-Origin-Resource-Policy", "same-origin"),
    ):
        if headers.get(header, "").lower() != expected:
            print(f"FAIL: {context} missing {header}: {expected}.")
            ok = False

    if (
        "default-src 'self'" not in csp
        or "frame-ancestors 'none'" not in csp
        or script_directive != "script-src 'self'"
        or style_directive != "style-src 'self'"
        or "style-src-attr 'none'" not in csp
    ):
        print(f"FAIL: {context} has a missing or weak Content-Security-Policy.")
        ok = False

    if any(token in script_directive or token in style_directive for token in ("'unsafe-inline'", "'unsafe-eval'")):
        print(f"FAIL: {context} permits unsafe inline/eval content in CSP.")
        ok = False

    if not all(token in permissions_policy for token in ("camera=()", "microphone=()", "geolocation=()")):
        print(f"FAIL: {context} missing restrictive Permissions-Policy.")
        ok = False

    if ok:
        print(f"PASS: {context} includes X-Frame-Options, nosniff, strict CSP, and Permissions-Policy.")
    return ok


def test_rate_limit_and_recovery(base_url):
    url = base_url.rstrip("/") + "/"
    time.sleep(6)
    first, _, _ = http_request(url)
    if first != 200:
        print(f"FAIL homepage pre-check: expected 200, got {first}")
        return False

    def one_request(_):
        status, headers, body = http_request(url, timeout=5)
        return status, headers.get("Content-Type", ""), headers.get("Retry-After", ""), body, headers

    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as pool:
        results = list(pool.map(one_request, range(120)))

    counts = collections.Counter(item[0] for item in results)
    blocked = [item for item in results if item[0] == 429]
    print("Homepage burst (120 requests):", dict(counts))

    unexpected = [item[0] for item in results if item[0] not in {200, 429}]
    ok = bool(blocked) and not unexpected
    if unexpected:
        print("FAIL: unexpected HTTP statuses during burst:", dict(collections.Counter(unexpected)))
    if not blocked:
        print("FAIL: no HTTP 429 responses were observed.")
    else:
        sample = blocked[0]
        print(
            "Blocked-response sample:",
            f"Content-Type={sample[1]!r}, Retry-After={sample[2]!r},",
            sample[3].decode("utf-8", errors="replace")
        )
        if not check_security_headers(sample[4], "Nginx-generated 429"):
            ok = False
        if not sample[1].lower().startswith("application/json"):
            print("FAIL: Nginx-generated 429 response is not JSON.")
            ok = False
        if sample[2] != "5":
            print("FAIL: Nginx-generated 429 response did not include Retry-After: 5.")
            ok = False
        try:
            payload = json.loads(sample[3].decode("utf-8"))
            if payload.get("code") != "RATE_LIMITED":
                print("FAIL: JSON response did not include code RATE_LIMITED.")
                ok = False
        except Exception:
            print("FAIL: 429 body was not valid JSON.")
            ok = False

    time.sleep(6)
    recovered, _, _ = http_request(url)
    print("Homepage after quiet period:", recovered)
    if recovered != 200:
        print("FAIL: homepage did not return HTTP 200 after the quiet period.")
        ok = False

    print("PASS" if ok else "FAIL", "rate-limit JSON and recovery test")
    return ok


def test_request_size_limit(base_url):
    # 6 MiB + one byte is above both the Nginx and Flask total-request caps.
    body = b"x" * (6 * 1024 * 1024 + 1)
    url = base_url.rstrip("/") + "/api/auth/login"
    time.sleep(6)
    status, headers, response_body = http_request(
        url,
        method="POST",
        data=body,
        headers={"Content-Type": "application/json"},
        timeout=15
    )
    print(
        "Oversized request:",
        status,
        f"Content-Type={headers.get('Content-Type', '-')}",
        response_body[:100].decode("utf-8", errors="replace")
    )
    passed = status == 413
    if not check_security_headers(headers, "Nginx-generated 413"):
        passed = False
    if not headers.get("Content-Type", "").lower().startswith("application/json"):
        print("FAIL: Nginx 413 response should be JSON for frontend compatibility.")
        passed = False
    else:
        try:
            payload = json.loads(response_body.decode("utf-8"))
            if payload.get("code") != "REQUEST_TOO_LARGE":
                print("FAIL: JSON 413 response is missing code REQUEST_TOO_LARGE.")
                passed = False
        except Exception:
            print("FAIL: 413 response body is not valid JSON.")
            passed = False
    print("PASS" if passed else "FAIL", "6 MiB + 1 byte request-size test (expected JSON 413)")
    return passed


def open_partial_header(host, port):
    sock = socket.create_connection((host, port), timeout=3)
    sock.sendall(
        b"GET / HTTP/1.1\r\n"
        b"Host: localhost\r\n"
        b"X-Intentionally-Incomplete: "
    )
    return sock


def open_partial_body(host, port):
    sock = socket.create_connection((host, port), timeout=3)
    sock.sendall(
        b"POST /api/auth/login HTTP/1.1\r\n"
        b"Host: localhost\r\n"
        b"Content-Type: application/json\r\n"
        b"Content-Length: 100000\r\n"
        b"Connection: keep-alive\r\n"
        b"\r\n"
        b"{"
    )
    return sock


def test_slow_client_timeouts(base_url):
    parsed = urllib.parse.urlparse(base_url)
    host = parsed.hostname
    port = parsed.port or 80
    socks = []
    labels = []

    try:
        time.sleep(6)
        for _ in range(2):
            socks.append(open_partial_header(host, port))
            labels.append("client_header_timeout")
        for _ in range(2):
            socks.append(open_partial_body(host, port))
            labels.append("client_body_timeout")

        print("Opened 2 incomplete-header and 2 incomplete-body local connections; waiting 12 seconds.")
        time.sleep(12)

        results = []
        for label, sock in zip(labels, socks):
            sock.settimeout(2)
            try:
                data = sock.recv(512)
                passed = (data == b"" or b"408" in data[:100])
                detail = (
                    "closed by proxy" if data == b""
                    else data.split(b"\r\n", 1)[0].decode("ascii", errors="replace")
                )
            except (ConnectionResetError, BrokenPipeError):
                passed = True
                detail = "connection reset/closed"
            except socket.timeout:
                passed = False
                detail = "still open after 12 seconds"
            except OSError as error:
                passed = True
                detail = f"socket closed: {error}"

            results.append(passed)
            print(f"{label}: {'PASS' if passed else 'FAIL'} ({detail})")

        ok = all(results)
        print("PASS" if ok else "FAIL", "slow-client timeout test")
        return ok
    finally:
        for sock in socks:
            try:
                sock.close()
            except OSError:
                pass


def test_connection_limit(base_url):
    parsed = urllib.parse.urlparse(base_url)
    host = parsed.hostname
    port = parsed.port or 80
    socks = []

    try:
        time.sleep(6)
        # These have complete headers but an intentionally incomplete body,
        # so Nginx keeps each request active while counting per-IP concurrency.
        for _ in range(52):
            sock = socket.create_connection((host, port), timeout=3)
            sock.sendall(
                b"POST / HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Content-Type: application/octet-stream\r\n"
                b"Content-Length: 100000\r\n"
                b"Connection: keep-alive\r\n"
                b"\r\n"
                b"x"
            )
            socks.append(sock)

        readable, _, _ = select.select(socks, [], [], 2)
        rejected = []
        for sock in readable:
            try:
                data = sock.recv(1024)
            except OSError:
                continue
            if b" 429 " in data.split(b"\r\n", 1)[0]:
                rejected.append(data)

        print(f"Connection cap test: 52 partial-body requests; observed {len(rejected)} HTTP 429 responses.")
        if rejected:
            print("Connection-limit response sample:", rejected[0].split(b"\r\n", 1)[0].decode("ascii", errors="replace"))
            print("PASS: per-IP concurrent-request limit rejected excess connections.")
            return True

        print(
            "NOT CONFIRMED: no 429 response was immediately observed. Ensure no other local "
            "client is using port 8080, inspect Nginx logs, and re-run once."
        )
        return False
    finally:
        for sock in socks:
            try:
                sock.close()
            except OSError:
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8080",
        help="Local Docker Nginx URL only (default: http://127.0.0.1:8080)"
    )
    args = parser.parse_args()
    assert_loopback(args.base_url)

    print("LOCAL-ONLY NGINX HARDENING VALIDATION")
    print("Target:", args.base_url)
    print("Do not run this script against a public server.\n")

    results = [
        ("rate limit and recovery", test_rate_limit_and_recovery(args.base_url)),
        ("request size limit", test_request_size_limit(args.base_url)),
        ("slow-client timeouts", test_slow_client_timeouts(args.base_url)),
        ("connection limit", test_connection_limit(args.base_url))
    ]

    print("\nSUMMARY")
    for name, passed in results:
        print(f"{'PASS' if passed else 'CHECK'} - {name}")
    if not all(passed for _, passed in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
