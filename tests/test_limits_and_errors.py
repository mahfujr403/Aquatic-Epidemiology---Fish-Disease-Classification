"""Password guessing is slowed down, weak passwords are refused, and errors show no internal text."""

import io
import os
import unittest
from time import monotonic
from unittest.mock import patch

from tests.app_environment import test_environment
from tests.forms import send_form

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402
from aquadiag import auth_routes, db, login_limit  # noqa: E402
from aquadiag.models import User  # noqa: E402

EMAIL, PASSWORD = "visitor@example.com", "a-visitor-password"
SECRET = "SECRET-DETAIL at db.internal"


class LimitCase(unittest.TestCase):
    def setUp(self):
        login_limit._attempts.clear()
        self.addCleanup(login_limit._attempts.clear)
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(email=EMAIL, username="visitor", role="user")
            user.set_password(PASSWORD)
            db.session.add(user)
            db.session.commit()
        self.client = app.test_client()

    def sign_in(self, email=EMAIL, password=PASSWORD, page="/login"):
        return send_form(self.client, page, {"email": email, "password": password}, page=page)

    def guess(self, times, **where):
        return [self.sign_in(password=f"wrong-{n}", **where).status_code for n in range(times)]


class SignInLimitTests(LimitCase):
    def test_after_ten_wrong_passwords_even_the_right_one_must_wait(self):
        self.assertEqual(self.guess(11), [302] * 10 + [429])
        response = self.sign_in()
        self.assertEqual(response.status_code, 429)
        self.assertIn("Too many attempts", response.get_data(as_text=True))

        later = monotonic() + 15 * 60 + 1
        with patch.object(login_limit, "monotonic", lambda: later):
            self.assertIn("/predict", self.sign_in().location)

    def test_a_right_password_starts_the_count_again(self):
        self.guess(9)
        self.assertIn("/predict", self.sign_in().location)
        self.assertEqual(self.guess(10), [302] * 10)

    def test_the_admin_page_has_the_same_limit(self):
        owner = {"email": os.environ["ADMIN_EMAIL"], "page": "/admin/login"}
        self.assertEqual(self.guess(11, **owner), [302] * 10 + [429])
        self.assertEqual(self.sign_in(password=os.environ["ADMIN_PASSWORD"], **owner).status_code, 429)
        self.assertEqual(self.sign_in(email=os.environ["ADMIN_EMAIL"].upper()).status_code, 429)

    def test_nobody_can_lock_the_public_demo_logins(self):
        demo = {"email": auth_routes.RECRUITER_DEMO_EMAIL}
        self.guess(12, **demo)
        self.assertIn("/predict", self.sign_in(password=auth_routes.RECRUITER_DEMO_KEY, **demo).location)
        admin = {"email": auth_routes.ADMIN_DEMO_EMAIL, "page": "/admin/login"}
        self.guess(12, **admin)
        self.assertTrue(self.sign_in(password=auth_routes.ADMIN_DEMO_KEY, **admin).location.endswith("/admin"))

    def test_guessing_many_addresses_does_not_fill_the_memory(self):
        for number in range(login_limit.MAX_ACCOUNTS + 50):
            login_limit.may_try(f"{number}@example.com")
        self.assertLessEqual(len(login_limit._attempts), login_limit.MAX_ACCOUNTS)


class PasswordRuleTests(LimitCase):
    def register(self, password, confirm):
        return send_form(self.client, "/register", {
            "email": "new@example.com", "username": "new_user", "password": password,
            "confirm_password": confirm, "terms": "on"}, page="/register")

    def test_short_and_mistyped_passwords_are_refused_with_the_reason(self):
        for password, confirm, reason in (("", "", "at least 8 characters"), ("seven77", "seven77", "at least 8 characters"),
                                          ("long-enough-1", "long-enough-2", "do not match")):
            with self.subTest(password=password):
                page = self.register(password, confirm).get_data(as_text=True)
                self.assertIn(f"⚠ Password{'s' if 'match' in reason else ''}", page)
                self.assertIn(reason, page)
        with app.app_context():
            self.assertIsNone(User.query.filter_by(email="new@example.com").first())

    def test_a_password_of_eight_characters_is_accepted(self):
        self.assertEqual(self.register("eight888", "eight888").status_code, 302)


class ErrorTextTests(LimitCase):
    def upload(self, content):
        self.sign_in()
        return send_form(self.client, "/predict", {"image": (io.BytesIO(content), "fish.png")}, page="/predict")

    def test_a_broken_photo_gets_a_plain_message(self):
        response = self.upload(b"not a photo")
        self.assertEqual(response.status_code, 400)
        page = response.get_data(as_text=True)
        self.assertIn("could not be read", page)
        self.assertNotIn("BytesIO", page)

    def test_an_internal_error_is_logged_but_not_shown(self):
        from PIL import Image
        photo = io.BytesIO()
        Image.new("RGB", (8, 8)).save(photo, "PNG")
        with patch("aquadiag.prediction_routes.get_model", side_effect=RuntimeError(SECRET)), \
                self.assertLogs(app.logger, "ERROR") as log:
            response = self.upload(photo.getvalue())
        self.assertEqual(response.status_code, 500)
        self.assertNotIn(SECRET, response.get_data(as_text=True))
        self.assertIn(SECRET, "".join(log.output))

    def test_the_request_logs_do_not_show_database_errors(self):
        self.sign_in(email=os.environ["ADMIN_EMAIL"], password=os.environ["ADMIN_PASSWORD"], page="/admin/login")
        for path in ("/admin/analytics/logs", "/admin/analytics/summary"):
            with self.subTest(path=path), patch("app.visible_logs", side_effect=RuntimeError(SECRET)), \
                    self.assertLogs(app.logger, "ERROR"):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 500)
                self.assertNotIn(SECRET, response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
