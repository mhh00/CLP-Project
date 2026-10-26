"""Regression tests for the local-only HTTP helper used by security test scripts."""

import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from local_http_test_client import local_http_request, validate_local_http_url


class _TestHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        body = b'{"code":"RATE_LIMITED"}'
        self.send_response(429)
        self.send_header("Content-Type", "application/json")
        self.send_header("Retry-After", "5")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_string, *args):
        # Keep the test output focused on assertions.
        return


class LocalHttpTestClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _TestHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/test?source=unit"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_rejects_non_http_and_non_loopback_targets(self):
        for url in (
            "file:///etc/passwd",
            "https://127.0.0.1:8080/",
            "ftp://127.0.0.1/file",
            "http://192.0.2.10:8080/",
            "http://example.com/",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_local_http_url(url)

    def test_accepts_only_numeric_loopback_hosts(self):
        self.assertEqual(
            validate_local_http_url("http://127.0.0.1:8080/").hostname,
            "127.0.0.1",
        )
        self.assertEqual(
            validate_local_http_url("http://[::1]:8080/").hostname,
            "::1",
        )

    def test_http_status_and_headers_are_returned_without_urlopen(self):
        status, headers, body = local_http_request(
            self.url,
            method="POST",
            data=b"test",
            headers={"Content-Type": "text/plain"},
            timeout=2,
            max_body_bytes=512,
        )
        self.assertEqual(status, 429)
        self.assertEqual(headers.get("Retry-After"), "5")
        self.assertEqual(body, b'{"code":"RATE_LIMITED"}')


if __name__ == "__main__":
    unittest.main(verbosity=2)
