"""A photo that the model does not recognise is not a sick fish."""

import os
import re
import tempfile
import unittest
from unittest.mock import patch

from tests.app_environment import test_environment
from tests.forms import send_form
from tests.stand_in_model import StandInModel, small_photo

os.environ.clear()
os.environ.update(test_environment())

from app import app, class_names  # noqa: E402
from aquadiag import db  # noqa: E402
from aquadiag.models import User  # noqa: E402


class UnknownResultTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.uploads = folder.name
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(email="visitor@example.com", username="visitor", role="user")
            user.set_password("a-visitor-password")
            db.session.add(user)
            db.session.commit()
        self.client = app.test_client()
        send_form(self.client, "/login", {"email": "visitor@example.com", "password": "a-visitor-password"})

    def analyse(self, name, score):
        with patch.dict(app.config, MODEL=StandInModel(class_names, name, score), UPLOAD_DIR=self.uploads):
            response = send_form(self.client, "/predict", {"image": small_photo()}, page="/predict")
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_result_page_says_not_recognised_instead_of_disease(self):
        page = self.analyse("Parasitic diseases", 0.4)
        self.assertNotIn("Disease detected", page)
        self.assertNotIn("No disease detected", page)
        self.assertIn("not recognised", page)

    def test_result_page_still_names_disease_and_health(self):
        self.assertIn("Disease detected", self.analyse("Parasitic diseases", 0.95))
        self.assertIn("No disease detected", self.analyse("Healthy Fish", 0.95))

    def test_history_counts_the_three_kinds_apart(self):
        self.analyse("Healthy Fish", 0.95)
        self.analyse("Parasitic diseases", 0.95)
        self.analyse("Parasitic diseases", 0.4)

        page = self.client.get("/history").get_data(as_text=True)

        counts = {label: int(value) for value, label in re.findall(
            r'class="stat-val"[^>]*>(\d+)</div>\s*<div class="stat-lbl">([^<]+)<', page)}
        self.assertEqual(counts, {"Total Scans": 3, "Healthy": 1, "Diseases": 1, "Not recognised": 1})
        self.assertEqual(page.count("Disease detected —"), 1)
        self.assertEqual(sorted(re.findall(r'data-class="(\w+)"', page)), ["disease", "healthy", "unknown"])
        self.assertIn('data-filter="unknown"', page)


if __name__ == "__main__":
    unittest.main()
