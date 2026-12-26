"""The app must never sign sessions with a key that others can know."""

import os
import subprocess
import sys
import unittest

from tests.app_environment import test_environment

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRONG_KEY = "only-for-tests-" + "k" * 40


def start_app(**environment):
    return subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=PROJECT, env=test_environment(**environment),
        capture_output=True, text=True, timeout=60,
    )


class ProductionStartTests(unittest.TestCase):
    def assert_refuses_to_start(self, **environment):
        result = start_app(RENDER="true", **environment)
        self.assertNotEqual(result.returncode, 0, "the app started")
        self.assertIn("SECRET_KEY", result.stderr)
        return result

    def test_missing_key_stops_the_app(self):
        self.assert_refuses_to_start()

    def test_empty_key_stops_the_app(self):
        self.assert_refuses_to_start(SECRET_KEY="   ")

    def test_old_default_key_stops_the_app(self):
        self.assert_refuses_to_start(SECRET_KEY="change-me")

    def test_short_key_stops_the_app_and_is_not_printed(self):
        result = self.assert_refuses_to_start(SECRET_KEY="short-key-71")
        self.assertNotIn("short-key-71", result.stdout + result.stderr)

    def test_app_env_production_is_also_checked(self):
        result = start_app(APP_ENV="production")
        self.assertNotEqual(result.returncode, 0, "the app started")

    def test_strong_key_starts_the_app(self):
        result = start_app(RENDER="true", SECRET_KEY=STRONG_KEY)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
