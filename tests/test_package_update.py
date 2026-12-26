"""Behaviour that depends on the pinned Flask and Werkzeug versions."""

import io
import os
import unittest

from tests.app_environment import test_environment
from tests.forms import send_form

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402
from aquadiag import db  # noqa: E402
from aquadiag.models import User  # noqa: E402

OLD_PASSWORD = "stored-before-the-update"
# Made with Werkzeug 2.2.3, the version before the update.
OLD_HASH = (
    "pbkdf2:sha256:"
    "260000$ifnMlhmMaqpsdIqr$27d473359caf5d5db43c24be0bd3af7aa46aab01ca6f3deaa774b1bed992b8ea"
)
MEGABYTE = 1024 * 1024


class PackageUpdateTests(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            db.drop_all()
            db.create_all()
            db.session.add(User(email="old@example.com", username="old", role="user", password_hash=OLD_HASH))
            db.session.commit()
        self.client = app.test_client()

    def test_password_stored_by_the_old_version_still_works(self):
        send_form(self.client, "/login", {"email": "old@example.com", "password": OLD_PASSWORD})
        self.assertEqual(self.client.get("/history").status_code, 200)

    def test_huge_text_field_in_an_upload_form_is_refused(self):
        photo = (io.BytesIO(b"x"), "photo.jpg")
        response = send_form(self.client, "/login", {"photo": photo, "email": "a" * 2 * MEGABYTE})
        self.assertEqual(response.status_code, 413)

    def test_photo_of_normal_size_is_not_refused(self):
        photo = (io.BytesIO(b"x" * 3 * MEGABYTE), "photo.jpg")
        response = send_form(self.client, "/login", {"photo": photo, "email": "old@example.com"})
        self.assertNotEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
