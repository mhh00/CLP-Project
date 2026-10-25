"""Local HTTP integration test for the real login endpoint behind Nginx.

Use a dedicated temporary Employee account only. This test intentionally causes
that account to enter its first 15-minute lockout. Never test with the real
Administrator account.

Run from backend:
    python test_login_rate_limit.py --base-url http://127.0.0.1:8080
"""

import argparse
import collections
import getpass
import json
import time
import urllib.error
import urllib.request


def send_login(base_url, username, password):
    url = base_url.rstrip("/") + "/api/auth/login"
    payload = json.dumps({
        "username": username,
        "password": password
    }).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            status = response.status
            headers = response.headers
            body = response.read()
    except urllib.error.HTTPError as error:
        status = error.code
        headers = error.headers
        body = error.read()
    except Exception as error:
        return None, {}, str(error)

    try:
        response_body = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        response_body = {"raw": body[:200].decode("utf-8", errors="replace")}

    return status, headers, response_body


def check_login_route(base_url):
    url = base_url.rstrip("/") + "/api/auth/login"
    # GET is not a reliable route-existence check in this app: Flask's static
    # catch-all serves GET paths and returns 404 when no matching file exists.
    # POST an empty credential object instead. The real login endpoint returns
    # 400 during input validation before any account/IP failures are recorded.
    payload = json.dumps({
        "username": "",
        "password": ""
    }).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            status = response.status
            body = response.read()
    except urllib.error.HTTPError as error:
        status = error.code
        body = error.read()

    try:
        response_body = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        response_body = {"raw": body[:200].decode("utf-8", errors="replace")}

    expected_message = "Username and password are required."
    if (
        status != 400
        or not isinstance(response_body, dict)
        or response_body.get("message") != expected_message
    ):
        raise SystemExit(
            "Preflight failed: POST /api/auth/login with empty credentials "
            f"returned HTTP {status} and {response_body!r}; expected HTTP 400 "
            f"with message {expected_message!r}. No wrong-password attempts "
            "were sent. Check the URL, Compose app image, and app.url_map."
        )

    print(
        "Login route preflight: PASS (empty credentials were rejected by the "
        "login endpoint; no login failures were recorded)."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8080",
        help="Local protected site base URL (default: http://127.0.0.1:8080)"
    )
    parser.add_argument(
        "--attempts",
        type=int,
        default=30,
        help="Number of wrong-password requests (default: 30)"
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.4,
        help="Seconds between requests (default: 0.4)"
    )
    args = parser.parse_args()

    if args.attempts < 10 or args.attempts > 30:
        raise SystemExit("--attempts must be between 10 and 30.")
    if args.interval < 0.3:
        raise SystemExit("--interval must be at least 0.3 seconds for a low-rate local test.")

    # Let Nginx's per-IP login burst bucket recover from earlier local tests
    # so the route preflight doesn't mistake a still-hot test window for a bad route.
    print("Waiting 10 seconds for prior local login-rate-limit tests to cool down...")
    time.sleep(10)
    check_login_route(args.base_url)

    username = input(
        "Dedicated temporary Employee test-account username (NOT admin): "
    ).strip()
    if not username:
        raise SystemExit("A test-account username is required.")
    if username.casefold() in {"admin", "administrator", "root", "sysadmin"}:
        raise SystemExit(
            "Refusing a common administrator username. Create/use a dedicated "
            "temporary Employee test account."
        )

    confirmation = input(
        "This will lock that test account for 15 minutes. Type LOCK TEST ACCOUNT to continue: "
    ).strip()
    if confirmation != "LOCK TEST ACCOUNT":
        raise SystemExit("Cancelled; no wrong-password attempts were sent.")

    print(
        f"Sending {args.attempts} local wrong-password POSTs to "
        f"{args.base_url.rstrip('/')}/api/auth/login at "
        f"{args.interval:.1f}s intervals."
    )
    results = []

    for number in range(1, args.attempts + 1):
        status, headers, body = send_login(
            args.base_url,
            username,
            f"deliberately-wrong-test-password-{number}"
        )
        results.append(status)
        retry_after = headers.get("Retry-After", "-")
        message = (
            body.get("message", body.get("raw", ""))
            if isinstance(body, dict)
            else str(body)
        )
        print(
            f"{number:02d}: HTTP {status} "
            f"Retry-After={retry_after}s "
            f"{str(message)[:100]}"
        )

        if number < args.attempts:
            time.sleep(args.interval)

    print("\nStatus counts:", dict(collections.Counter(results)))
    if any(status == 401 for status in results) and any(status == 429 for status in results):
        print("PASS: wrong-password requests reached authentication and were then rejected.")
    else:
        print("CHECK REQUIRED: expected both HTTP 401 and HTTP 429; inspect the route and rate-limit logs.")

    print(
        "\nThe first account lockout lasts 15 minutes. Wait at least 15 minutes "
        "from the first lockout response before attempting recovery. The login "
        "endpoint's own 20-per-minute limiter may also return 429 with a shorter "
        "Retry-After; that does not cancel the account lockout."
    )
    choice = input(
        "After waiting the full 15 minutes, type RECOVERY to test a correct login now; anything else exits: "
    ).strip()
    if choice == "RECOVERY":
        password = getpass.getpass("Correct password for the same temporary test account: ")
        status, headers, body = send_login(args.base_url, username, password)
        print(
            f"Recovery login: HTTP {status}, "
            f"Retry-After={headers.get('Retry-After', '-')}"
        )
        if isinstance(body, dict):
            print("Response:", body)
        if status == 200:
            print("PASS: the test account can log in after its lockout expires.")
        else:
            print("CHECK REQUIRED: confirm the password/account and that the full lockout interval elapsed.")


if __name__ == "__main__":
    main()
