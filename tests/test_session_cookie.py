"""On the live site the browser may send the sign-in cookie over HTTPS only."""

import subprocess
import sys
import unittest

from tests.app_environment import test_environment
from tests.test_secret_key import PROJECT, STRONG_KEY

# The sign-in page always sets the session cookie, because its form is protected.
SHOW_COOKIE = "from app import app; print(app.test_client().get('/login').headers['Set-Cookie'])"


def cookie_parts(**environment):
    result = subprocess.run(
        [sys.executable, "-c", SHOW_COOKIE],
        cwd=PROJECT, env=test_environment(SECRET_KEY=STRONG_KEY, **environment),
        capture_output=True, text=True, timeout=60, check=True,
    )
    return result.stdout.strip().splitlines()[-1].split("; ")


class SessionCookieTests(unittest.TestCase):
    def test_live_cookie_is_secure(self):
        parts = cookie_parts(RENDER="true")
        self.assertTrue(parts[0].startswith("session="))
        self.assertLessEqual({"Secure", "HttpOnly", "SameSite=Lax"}, set(parts))

    def test_cookie_still_works_without_https_on_a_developers_computer(self):
        self.assertNotIn("Secure", cookie_parts())


if __name__ == "__main__":
    unittest.main()
