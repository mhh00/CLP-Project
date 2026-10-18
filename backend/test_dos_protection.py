"""Local smoke test for the Flask application's rate-limit response.

Run from the backend directory after installing backend/requirements.txt:
    python test_dos_protection.py

This adds a test-only route to this process; it is not registered in production
unless this test module itself is imported.
"""

import secrets
import unittest

from flask import jsonify

from app import app
from extensions import limiter


_TEST_SCOPE = "dos-protection-smoke-" + secrets.token_hex(8)


@app.get("/__tests__/rate-limit-smoke")
@limiter.limit(
    "2 per minute",
    override_defaults=False,
    scope=_TEST_SCOPE
)
def _rate_limit_smoke_probe():
    return jsonify({"success": True}), 200


class RateLimitSmokeTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()

    def test_excess_requests_get_json_429_response(self):
        # Use a reserved documentation address and a unique path scope so the
        # test does not collide with a real client or an earlier test run.
        remote_addr = "198.51.100.23"

        first = self.client.get(
            "/__tests__/rate-limit-smoke",
            environ_overrides={"REMOTE_ADDR": remote_addr}
        )
        second = self.client.get(
            "/__tests__/rate-limit-smoke",
            environ_overrides={"REMOTE_ADDR": remote_addr}
        )
        third = self.client.get(
            "/__tests__/rate-limit-smoke",
            environ_overrides={"REMOTE_ADDR": remote_addr}
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(third.status_code, 429)

        payload = third.get_json()
        self.assertIsNotNone(payload)
        self.assertEqual(payload.get("code"), "RATE_LIMITED")
        self.assertIn("message", payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
