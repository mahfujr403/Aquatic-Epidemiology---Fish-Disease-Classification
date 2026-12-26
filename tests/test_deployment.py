"""The commands in render.yaml must work with the packages in requirements.txt."""

import os
import subprocess
import sys
import unittest

from tests.app_environment import test_environment

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*command):
    return subprocess.run(
        [sys.executable, *command], cwd=PROJECT, capture_output=True, text=True, timeout=60,
        env=test_environment(RENDER="true", SECRET_KEY="only-for-tests-" + "k" * 40))


class DeploymentTests(unittest.TestCase):
    def test_gunicorn_can_load_the_app(self):
        result = run("-m", "gunicorn", "--check-config", "app:app")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_model_download_step_needs_no_extra_package(self):
        result = run("scripts/download_models_hf.py")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
