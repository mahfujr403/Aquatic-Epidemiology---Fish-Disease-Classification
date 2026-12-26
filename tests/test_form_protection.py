"""Another website must not be able to act in the name of a signed-in visitor."""

import glob
import os
import re
import unittest

from tests.app_environment import test_environment
from tests.forms import send_form, token_from

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402
from aquadiag import auth_routes, db  # noqa: E402
from aquadiag.models import Feedback, Prediction, User  # noqa: E402

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
PASSWORD = "a-visitor-password"


class FormCase(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(email="visitor@example.com", username="visitor", role="user")
            user.set_password(PASSWORD)
            db.session.add(user)
            db.session.flush()
            prediction = Prediction(predicted_class="Healthy Fish", confidence=0.9, model_used="test",
                                    image_path="", user_id=user.id)
            db.session.add(prediction)
            db.session.flush()
            feedback = Feedback(corrected_label="Healthy Fish", is_corrected=False, note="n",
                                prediction_id=prediction.id, user_id=user.id)
            db.session.add(feedback)
            db.session.commit()
            self.prediction_id, self.feedback_id = prediction.id, feedback.id
        self.client = app.test_client()

    def send(self, page, path=None, **data):
        self.assertIsNotNone(token_from(self.client, page), f"no form token on {page}")
        return send_form(self.client, path or page, data, page=page)

    def log_in(self):
        return self.send("/login", email="visitor@example.com", password=PASSWORD)

    def log_in_as_owner(self):
        return self.send("/admin/login", email=os.environ["ADMIN_EMAIL"], password=os.environ["ADMIN_PASSWORD"])

    def is_signed_in(self):
        return self.client.get("/history").status_code == 200


class CrossSiteFormTests(FormCase):
    def test_every_form_address_refuses_a_post_without_a_token(self):
        self.log_in_as_owner()
        rules = [r.rule for r in app.url_map.iter_rules() if "POST" in r.methods]
        self.assertGreaterEqual(len(rules), 9)
        for rule in rules:
            with self.subTest(path=rule):
                response = self.client.post(rule.replace("<int:feedback_id>", str(self.feedback_id)))
                self.assertEqual(response.status_code, 400)
        with app.app_context():
            self.assertEqual(Feedback.query.filter_by(handled=True).count(), 0)

    def test_every_form_in_the_templates_carries_a_token(self):
        forms = 0
        for path in glob.glob(os.path.join(TEMPLATES, "*.html")):
            with open(path, encoding="utf-8") as file:
                for form in re.findall(r'<form[^>]*method="post".*?</form>', file.read(), re.S):
                    forms += 1
                    with self.subTest(template=os.path.basename(path), form=form[:80]):
                        self.assertIn('name="csrf_token" value="{{ csrf_token() }}"', form)
        self.assertGreaterEqual(forms, 9)

    def test_refusal_tells_the_visitor_what_to_do(self):
        page = self.client.post("/login").get_data(as_text=True)
        self.assertIn("reload", page.lower())

    def test_other_websites_may_not_read_answers(self):
        response = self.client.get("/health", headers={"Origin": "https://evil.example"})
        self.assertNotIn("Access-Control-Allow-Origin", response.headers)

    def test_session_cookie_is_not_sent_with_cross_site_forms(self):
        cookie = self.log_in().headers["Set-Cookie"]
        self.assertIn("SameSite=Lax", cookie)
        self.assertIn("HttpOnly", cookie)


class NormalUseTests(FormCase):
    def test_register_then_log_in(self):
        self.send("/register", email="new@example.com", username="new_user",
                  password="long-enough-1", confirm_password="long-enough-1", terms="on")
        self.send("/login", email="new@example.com", password="long-enough-1")
        self.assertTrue(self.is_signed_in())

    def test_feedback_from_the_history_page(self):
        self.log_in()
        self.send("/history", "/feedback", prediction_id=self.prediction_id, is_corrected="false")
        with app.app_context():
            self.assertEqual(Feedback.query.count(), 2)

    def test_owner_can_approve(self):
        self.log_in_as_owner()
        self.send("/admin", f"/admin/feedback/{self.feedback_id}/approve")
        with app.app_context():
            self.assertEqual(Feedback.query.filter_by(handled=True).count(), 1)

    def test_demo_admin_is_refused_even_with_a_token(self):
        self.send("/admin/login", email=auth_routes.ADMIN_DEMO_EMAIL, password=auth_routes.ADMIN_DEMO_KEY)
        response = self.send("/predict", f"/admin/feedback/{self.feedback_id}/approve")
        self.assertEqual(response.status_code, 403)

    def test_logout_button_signs_out(self):
        self.log_in()
        response = self.send("/history", "/logout")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.is_signed_in())

    def test_a_plain_link_to_logout_does_not_sign_out(self):
        self.log_in()
        self.client.get("/logout")
        self.assertTrue(self.is_signed_in())


class AdminAddressTakenTests(FormCase):
    """Someone registered the real admin's address first and is still signed in."""

    def setUp(self):
        super().setUp()
        self.send("/register", email=os.environ["ADMIN_EMAIL"], username="squatter",
                  password="squatter-password", confirm_password="squatter-password", terms="on")
        self.send("/login", email=os.environ["ADMIN_EMAIL"], password="squatter-password")
        self.assertTrue(self.is_signed_in())
        self.squatter, self.client = self.client, app.test_client()
        self.log_in_as_owner()

    def test_owner_becomes_admin(self):
        self.assertEqual(self.client.get("/admin").status_code, 200)

    def test_old_session_does_not_become_admin(self):
        self.assertEqual(self.squatter.get("/admin").status_code, 302)

    def test_old_password_stops_working(self):
        self.client = app.test_client()
        self.send("/login", email=os.environ["ADMIN_EMAIL"], password="squatter-password")
        self.assertFalse(self.is_signed_in())


if __name__ == "__main__":
    unittest.main()
