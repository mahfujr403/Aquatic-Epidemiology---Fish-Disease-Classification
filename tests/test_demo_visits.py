"""The demo logins are shared, but each visitor sees only the photos of their own visit."""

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
from aquadiag import auth_routes, db, demo_admin  # noqa: E402
from aquadiag.models import Feedback, Prediction, User  # noqa: E402

RECRUITER = (auth_routes.RECRUITER_DEMO_EMAIL, auth_routes.RECRUITER_DEMO_KEY, "/login")
DEMO_ADMIN = (auth_routes.ADMIN_DEMO_EMAIL, auth_routes.ADMIN_DEMO_KEY, "/admin/login")
OWNER = (os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"], "/admin/login")


class DemoVisitTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.uploads = folder.name
        with app.app_context():
            db.drop_all()
            db.create_all()

    def visitor(self, account=RECRUITER):
        client = app.test_client()
        self.sign_in(client, account)
        return client

    def sign_in(self, client, account):
        email, password, page = account
        send_form(client, page, {"email": email, "password": password}, page=page)

    def upload(self, client):
        with patch.dict(app.config, MODEL=StandInModel(class_names, "Healthy Fish", 0.95), UPLOAD_DIR=self.uploads):
            response = send_form(client, "/predict", {"image": small_photo()}, page="/predict")
        self.assertEqual(response.status_code, 200)
        with app.app_context():
            newest = Prediction.query.order_by(Prediction.id.desc()).first()
            return newest.id, newest.image_path

    def give_feedback(self, client, photo, note):
        send_form(client, "/feedback", {"prediction_id": photo, "is_corrected": "false", "note": note},
                  page="/predict")

    def totals(self, client):
        page = client.get("/history").get_data(as_text=True)
        return page, [int(n) for n in re.findall(r'class="stat-val"[^>]*>(\d+)</div>', page)]

    def test_two_visitors_see_only_their_own_photos(self):
        for account in (RECRUITER, DEMO_ADMIN):
            with self.subTest(account=account[0]):
                first, second = self.visitor(account), self.visitor(account)
                _, photo_of_first = self.upload(first)
                _, photo_of_second = self.upload(second)

                page, totals = self.totals(first)
                self.assertIn(photo_of_first, page)
                self.assertNotIn(photo_of_second, page)
                self.assertEqual(totals, [1, 1, 0, 0])
                self.assertIn("shared demo account", page)

    def test_a_new_visit_starts_empty(self):
        self.upload(self.visitor())
        page, _ = self.totals(self.visitor())
        self.assertIn("No diagnoses yet", page)

    def test_cannot_give_feedback_on_the_photo_of_another_visitor(self):
        first, second = self.visitor(), self.visitor()
        photo, _ = self.upload(first)
        self.give_feedback(second, photo, "from-someone-else")
        self.give_feedback(first, photo, "from-the-visitor")
        with app.app_context():
            self.assertEqual([f.note for f in Feedback.query.all()], ["from-the-visitor"])

    def test_demo_admin_sees_the_feedback_of_the_same_visit_only(self):
        visitor = self.visitor()
        photo, path = self.upload(visitor)
        self.give_feedback(visitor, photo, "my-own-note")
        self.sign_in(visitor, DEMO_ADMIN)
        self.assertIn("my-own-note", visitor.get("/admin").get_data(as_text=True))

        someone_else = self.visitor(DEMO_ADMIN).get("/admin").get_data(as_text=True)
        self.assertNotIn("my-own-note", someone_else)
        self.assertNotIn(path, someone_else)

    def test_the_real_admin_still_sees_all_feedback(self):
        visitor = self.visitor()
        photo, _ = self.upload(visitor)
        self.give_feedback(visitor, photo, "a-demo-note")
        self.assertIn("a-demo-note", self.visitor(OWNER).get("/admin").get_data(as_text=True))

    def test_a_personal_account_keeps_its_history_after_a_new_sign_in(self):
        with app.app_context():
            user = User(email="visitor@example.com", username="visitor", role="user")
            user.set_password("a-visitor-password")
            db.session.add(user)
            db.session.commit()
        account = ("visitor@example.com", "a-visitor-password", "/login")
        _, path = self.upload(self.visitor(account))
        page, _ = self.totals(self.visitor(account))
        self.assertIn(path, page)
        self.assertNotIn("shared demo account", page)

    def test_the_cookie_does_not_grow_without_end(self):
        with app.test_request_context():
            for number in range(demo_admin.MAX_PHOTOS + 20):
                demo_admin.remember_photo(number)
            photos = demo_admin.photos_of_this_visit()
        self.assertEqual(len(photos), demo_admin.MAX_PHOTOS)
        self.assertEqual(photos[-1], demo_admin.MAX_PHOTOS + 19)


if __name__ == "__main__":
    unittest.main()
