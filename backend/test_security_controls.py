#!/usr/bin/env python3
"""Smoke-test the CSRF and browser security headers through the Nginx entrypoint."""

import argparse
import json
import re
import sys
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener


class HttpClient:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))

    def request(self, method, path, data=None, headers=None):
        request_headers = dict(headers or {})
        body = None

        if data is not None:
            body = json.dumps(data).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")

        req = Request(
            self.base_url + path,
            data=body,
            headers=request_headers,
            method=method
        )

        try:
            response = self.opener.open(req, timeout=10)
        except HTTPError as error:
            response = error

        payload = response.read()
        return response.status, response.headers, payload


def parse_json(body):
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}


def main():
    parser = argparse.ArgumentParser(
        description="Check CSRF enforcement and browser security headers."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8080",
        help="Application URL served through Nginx (default: %(default)s)"
    )
    args = parser.parse_args()
    client = HttpClient(args.base_url)
    results = []

    def check(name, passed, details=""):
        results.append(bool(passed))
        suffix = f" — {details}" if details else ""
        print(f"[{'PASS' if passed else 'FAIL'}] {name}{suffix}")

    try:
        status, headers, _ = client.request("GET", "/")
        csp = headers.get("Content-Security-Policy", "")
        check("Application page is reachable", status == 200, f"HTTP {status}")
        check(
            "X-Frame-Options prevents framing",
            headers.get("X-Frame-Options", "").lower() == "deny",
            headers.get("X-Frame-Options", "(missing)")
        )
        check(
            "MIME-sniffing protection is enabled",
            headers.get("X-Content-Type-Options", "").lower() == "nosniff",
            headers.get("X-Content-Type-Options", "(missing)")
        )
        script_src = next(
            (directive.strip() for directive in csp.split(";")
             if directive.strip().startswith("script-src ")),
            ""
        )
        style_src = next(
            (directive.strip() for directive in csp.split(";")
             if directive.strip().startswith("style-src ")),
            ""
        )
        check(
            "CSP restricts content and blocks inline scripts and styles",
            (
                "default-src 'self'" in csp
                and "frame-ancestors 'none'" in csp
                and script_src == "script-src 'self'"
                and style_src == "style-src 'self'"
                and "style-src-attr 'none'" in csp
                and "'unsafe-inline'" not in script_src
                and "'unsafe-inline'" not in style_src
            ),
            csp or "Content-Security-Policy header is missing"
        )
        permissions_policy = headers.get("Permissions-Policy", "")
        check(
            "Browser camera, microphone, and geolocation features are disabled",
            all(
                directive in permissions_policy
                for directive in ("camera=()", "microphone=()", "geolocation=()")
            ),
            permissions_policy or "Permissions-Policy header is missing"
        )

        status, _, page_body = client.request("GET", "/login.html")
        login_page = page_body.decode("utf-8", errors="replace")
        has_inline_script = re.search(
            r"<script\b(?![^>]*\bsrc=)[^>]*>",
            login_page,
            flags=re.IGNORECASE
        ) is not None
        has_inline_handler = re.search(
            r"\bon[a-z]+\s*=",
            login_page,
            flags=re.IGNORECASE
        ) is not None
        has_inline_style = re.search(
            r"\bstyle\s*=",
            login_page,
            flags=re.IGNORECASE
        ) is not None
        check(
            "Login page is compatible with strict script/style CSP",
            (
                status == 200
                and 'src="security.js?v=20261025-01"' in login_page
                and not has_inline_script
                and not has_inline_handler
                and not has_inline_style
            ),
            f"HTTP {status}"
        )

        status, _, body = client.request("GET", "/security.js")
        script = body.decode("utf-8", errors="replace")
        check(
            "Shared frontend CSRF helper is served",
            status == 200 and "X-CSRF-Token" in script,
            f"HTTP {status}"
        )

        status, token_headers, body = client.request("GET", "/api/csrf-token")
        token_data = parse_json(body)
        csrf_token = token_data.get("csrfToken")
        check(
            "Server issues a non-cacheable session CSRF token",
            (
                status == 200
                and isinstance(csrf_token, str)
                and len(csrf_token) >= 20
                and "no-store" in token_headers.get("Cache-Control", "").lower()
            ),
            f"HTTP {status}"
        )

        # Flask's session cookie must remain HttpOnly and SameSite=Lax.
        set_cookie = token_headers.get("Set-Cookie", "")
        cookie_attributes = {
            attribute.strip().lower()
            for attribute in set_cookie.split(";")[1:]
        }
        check(
            "Session cookie is HttpOnly",
            "httponly" in cookie_attributes,
            set_cookie or "Set-Cookie header is missing"
        )
        check(
            "Session cookie uses SameSite=Lax",
            "samesite=lax" in cookie_attributes,
            set_cookie or "Set-Cookie header is missing"
        )
        status, _, body = client.request("POST", "/api/auth/logout")
        missing_data = parse_json(body)
        check(
            "Mutation without a CSRF token is rejected",
            status == 400 and missing_data.get("code") == "CSRF_TOKEN_INVALID",
            f"HTTP {status}"
        )

        status, _, body = client.request(
            "POST",
            "/api/auth/logout",
            headers={"X-CSRF-Token": csrf_token or ""}
        )
        valid_data = parse_json(body)
        check(
            "Mutation with the session CSRF token is accepted",
            status == 200 and valid_data.get("success") is True,
            f"HTTP {status}"
        )

        status, _, body = client.request(
            "POST",
            "/api/auth/login",
            data={"username": "csrf-smoke-test", "password": "not-used"}
        )
        login_data = parse_json(body)
        check(
            "Login endpoint requires a CSRF token",
            status == 400 and login_data.get("code") == "CSRF_TOKEN_INVALID",
            f"HTTP {status}"
        )

    except (URLError, TimeoutError, OSError) as error:
        print(f"[FAIL] Could not reach {args.base_url}: {error}")
        return 2

    passed = sum(results)
    failed = len(results) - passed
    print(f"\nSecurity smoke tests: {passed} passed, {failed} failed.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
