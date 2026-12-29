"""The site makes no claim about speed, accuracy or learning that was never measured."""

import html
import re
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent
CLAIMS = re.compile(
    r"\d+\s*(?:s|sec|seconds?)\b|in seconds|two seconds|five seconds|instant|self-improving|in parallel"
    r"|accurately|(?:higher|improv\w*|better)(?: model)? accuracy|improves? the model|reliable|state-of-the-art"
    r"|7 diseases|7 disease classes|legal consequences|LVL-9", re.IGNORECASE)


def visible_text(page):
    """Return the text of a template without code, styles and tags."""
    page = re.sub(r"(?s)<(script|style|svg)\b.*?</\1>|<!--.*?-->|\{#.*?#\}|\{%.*?%\}", " ", page)
    return " ".join(html.unescape(re.sub(r"(?s)<[^>]+>", " ", page)).split())


class SiteTextTests(unittest.TestCase):
    def test_no_page_makes_an_unmeasured_claim(self):
        pages = sorted((FOLDER / "templates").glob("*.html"))
        self.assertGreater(len(pages), 7)
        for page in pages:
            with self.subTest(page=page.name):
                found = CLAIMS.findall(visible_text(page.read_text(encoding="utf-8")))
                self.assertEqual(found, [])

    def test_the_home_page_says_what_the_result_is_for(self):
        text = visible_text((FOLDER / "templates/index.html").read_text(encoding="utf-8"))
        self.assertIn("for screening only", text)

    def test_no_page_links_to_the_old_portfolio(self):
        for page in (FOLDER / "templates").glob("*.html"):
            with self.subTest(page=page.name):
                self.assertNotIn("github.io", page.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
