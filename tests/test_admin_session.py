"""Only a real login may open the admin pages."""

import os
import unittest

from tests.app_environment import test_environment
from tests.forms import send_form

os.environ.clear()
os.environ.update(test_environment())

from flask.sessions import SecureCookieSessionInterface  # noqa: E402

from app import app  # noqa: E402
from aquadiag import auth_routes, db  # noqa: E402
from aquadiag.models import User  # noqa: E402

OLD_DEFAULT_KEY = "change-me"


def cookie_signed_with(key, user_id):
    """Build a session cookie the way someone who knows the key could."""
    signer = SecureCookieSessionInterface().get_signing_serializer(
        type("App", (), {
            "secret_key": key, "config": app.config,
        })()
    )
    return signer.dumps({"_user_id": user_id, "_fresh": True})


class AdminSessionTests(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            db.drop_all()
            db.create_all()
            admin = User(email="first@example.com", username="first", role="admin")
            admin.set_password("not-used")
            db.session.add(admin)
            db.session.commit()
            self.admin_id = admin.get_id()
        self.client = app.test_client()

    def assert_admin_page(self, opens):
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 200 if opens else 302)

    def use_cookie(self, value):
        """The arguments of `set_cookie` changed in Werkzeug 2.3, the header did not."""
        self.client = app.test_client(use_cookies=False)  # Else it drops the header.
        self.client.environ_base["HTTP_COOKIE"] = f"session={value}"

    def log_in(self, page, email, password):
        send_form(self.client, page, {"email": email, "password": password})

    # Forged sessions

    def test_session_signed_with_old_default_key_is_refused(self):
        self.use_cookie(cookie_signed_with(OLD_DEFAULT_KEY, self.admin_id))
        self.assert_admin_page(opens=False)

    def test_session_signed_with_the_real_key_is_accepted(self):
        """Without this, the test above could pass because no cookie was sent."""
        self.use_cookie(cookie_signed_with(app.config["SECRET_KEY"], self.admin_id))
        self.assert_admin_page(opens=True)

    def test_made_up_env_admin_is_refused(self):
        with self.client.session_transaction() as session:
            session["_user_id"] = "env:anyone@example.com"
        self.assert_admin_page(opens=False)

    def test_env_id_of_the_configured_admin_is_refused(self):
        with self.client.session_transaction() as session:
            session["_user_id"] = "env:owner@example.com"
        self.assert_admin_page(opens=False)

    # Real logins

    def test_normal_admin_session_still_works(self):
        with self.client.session_transaction() as session:
            session["_user_id"] = self.admin_id
        self.assert_admin_page(opens=True)

    def test_configured_admin_can_log_in(self):
        self.log_in("/admin/login", os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"])
        self.assert_admin_page(opens=True)

    def test_demo_admin_can_log_in(self):
        self.log_in("/admin/login", auth_routes.ADMIN_DEMO_EMAIL, auth_routes.ADMIN_DEMO_KEY)
        self.assert_admin_page(opens=True)

    def test_demo_recruiter_can_log_in_but_is_not_an_admin(self):
        self.log_in("/login", auth_routes.RECRUITER_DEMO_EMAIL, auth_routes.RECRUITER_DEMO_KEY)
        self.assertEqual(self.client.get("/history").status_code, 200)
        self.assert_admin_page(opens=False)

    def test_wrong_admin_password_is_refused(self):
        self.log_in("/admin/login", os.environ["ADMIN_EMAIL"], "wrong")
        self.assert_admin_page(opens=False)


if __name__ == "__main__":
    unittest.main()
