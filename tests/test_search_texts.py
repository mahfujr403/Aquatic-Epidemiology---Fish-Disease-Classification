"""Search engines get a title, a text and a robots.txt."""

import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests.app_environment import test_environment

FOLDER = Path(__file__).resolve().parent.parent


class SearchTextTests(unittest.TestCase):
    def test_the_home_page_has_a_title_and_a_text(self):
        page = (FOLDER / "templates/index.html").read_text(encoding="utf-8")
        text = re.search(r'<meta name="description" content="([^"]+)"', page).group(1)
        self.assertLessEqual(len(re.search(r"<title>([^<]+)", page).group(1)), 60)
        self.assertTrue(110 <= len(text) <= 155, len(text))
        self.assertIn("not a diagnosis", text)
        self.assertIn('<link rel="canonical" href="https://fish-disease.onrender.com/" />', page)

    def test_robots_txt_is_answered(self):
        code = (
            "from app import app\n"
            "answer = app.test_client().get('/robots.txt')\n"
            "assert answer.status_code == 200 and answer.mimetype == 'text/plain', answer\n"
            "assert answer.text.startswith('User-agent: *'), answer.text\n")
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=FOLDER, capture_output=True, text=True, timeout=60,
            env=test_environment(SECRET_KEY="only-for-tests-" + "k" * 40))
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
