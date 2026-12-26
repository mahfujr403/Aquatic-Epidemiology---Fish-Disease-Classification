"""The public demo admin may look around, but not change data or see real users."""

import os
import unittest
from unittest import mock

from tests.app_environment import test_environment
from tests.forms import send_form

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402
from aquadiag import auth_routes, db  # noqa: E402
from aquadiag.models import (  # noqa: E402
    DatasetSample, Feedback, ModelRegistry, Prediction, RequestLog, User,
)

REAL_NOTE = "note-from-a-real-visitor"
DEMO_NOTE = "note-from-the-demo-account"


def add_user(email, role="user"):
    user = User(email=email, username=email.replace("@", "_"), role=role)
    user.set_password("not-used")
    db.session.add(user)
    db.session.flush()
    return user


def add_prediction(owner):
    prediction = Prediction(
        predicted_class="Healthy Fish", confidence=0.9, model_used="test",
        image_path=f"static/uploads/of-user-{owner.id}.png", user_id=owner.id)
    db.session.add(prediction)
    db.session.flush()
    return prediction


def add_feedback(author, prediction, note):
    feedback = Feedback(
        corrected_label="Parasitic diseases", is_corrected=True, note=note,
        prediction_id=prediction.id, user_id=author.id)
    db.session.add(feedback)
    db.session.flush()
    return feedback


def add_log(user, address):
    db.session.add(RequestLog(
        ip_address=address, user_agent="Visitor Browser", user_id=user.id if user else None,
        method="GET", path="/predict", query_string="q=private", status_code=200,
        referrer="https://example.com/private"))


class DemoAdminCase(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            db.drop_all()
            db.create_all()
            real = add_user("visitor@example.com")
            recruiter = add_user(auth_routes.RECRUITER_DEMO_EMAIL)
            real_prediction = add_prediction(real)
            demo_prediction = add_prediction(recruiter)
            self.real_prediction = real_prediction.id
            self.real_feedback = add_feedback(real, real_prediction, REAL_NOTE).id
            self.demo_feedback = add_feedback(recruiter, demo_prediction, DEMO_NOTE).id
            self.real_image = real_prediction.image_path
            self.real_id, self.recruiter_id = real.id, recruiter.id
            demo_photo = demo_prediction.id
            add_log(real, "203.0.113.x")
            add_log(None, "198.51.100.x")
            add_log(recruiter, "192.0.2.x")
            db.session.commit()
        self.demo = app.test_client()
        send_form(self.demo, "/admin/login", {
            "email": auth_routes.ADMIN_DEMO_EMAIL, "password": auth_routes.ADMIN_DEMO_KEY})
        with self.demo.session_transaction() as visit:  # As if this visitor had uploaded it.
            visit["demo_photos"] = [demo_photo]
        self.owner = app.test_client()
        send_form(self.owner, "/admin/login", {
            "email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})

    def count(self, model, **where):
        with app.app_context():
            return model.query.filter_by(**where).count()


class DemoAdminViewTests(DemoAdminCase):
    def test_sees_demo_feedback_only(self):
        page = self.demo.get("/admin").get_data(as_text=True)
        self.assertIn(DEMO_NOTE, page)
        self.assertNotIn(REAL_NOTE, page)
        self.assertNotIn(self.real_image, page)

    def test_totals_count_demo_feedback_only(self):
        with app.test_request_context(), mock.patch("aquadiag.admin_routes.render_template") as render:
            render.return_value = "page"
            self.demo.get("/admin")
        stats = render.call_args.kwargs["stats"]
        self.assertEqual((stats["total"], stats["unreviewed"], stats["wrong"], stats["reviewed"]), (1, 1, 1, 0))

    def test_demo_feedback_about_a_real_prediction_stays_hidden(self):
        with app.app_context():
            add_feedback(db.session.get(User, self.recruiter_id),
                         db.session.get(Prediction, self.real_prediction), "crossed-note")
            db.session.commit()
        page = self.demo.get("/admin").get_data(as_text=True)
        self.assertNotIn("crossed-note", page)
        self.assertNotIn(self.real_image, page)

    def test_same_limits_after_the_normal_login_page(self):
        client = app.test_client()
        send_form(client, "/login", {
            "email": auth_routes.ADMIN_DEMO_EMAIL, "password": auth_routes.ADMIN_DEMO_KEY})
        response = client.get("/admin")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(REAL_NOTE, response.get_data(as_text=True))

    def test_published_demo_account_stays_limited_if_the_setting_changes(self):
        with mock.patch.object(auth_routes, "ADMIN_DEMO_EMAIL", "new-demo@example.com"):
            self.assertNotIn(REAL_NOTE, self.demo.get("/admin").get_data(as_text=True))

    def test_page_says_view_only_and_buttons_are_off(self):
        page = self.demo.get("/admin").get_data(as_text=True)
        self.assertIn("View-only demo", page)
        self.assertIn("Approve", page)
        self.assertNotIn(f"/admin/feedback/{self.demo_feedback}/approve", page)
        self.assertNotIn(f"/admin/feedback/{self.demo_feedback}/reject", page)

    def test_request_logs_hide_real_visitors(self):
        response = self.demo.get("/admin/analytics/logs")
        logs = response.get_json()["logs"]
        self.assertEqual([row["user_id"] for row in logs], [self.recruiter_id])
        for field in ("ip_address", "user_agent", "query_string", "referrer"):
            self.assertIsNone(logs[0][field], field)

    def test_request_summary_hides_real_visitors(self):
        summary = self.demo.get("/admin/analytics/summary").get_json()
        self.assertEqual(summary["totals"]["all_time"], 1)
        self.assertEqual(summary["top_ips"], [])
        self.assertEqual(summary["top_paths"], [{"path": "/predict", "hits": 1}])
        self.assertEqual(summary["status_codes"], [{"code": 200, "count": 1}])


class DemoAdminSaveTests(DemoAdminCase):
    def test_every_admin_save_is_refused(self):
        saves = [r for r in app.url_map.iter_rules()
                 if r.endpoint.startswith("admin.") and "POST" in r.methods]
        self.assertGreaterEqual(len(saves), 3)
        for rule in saves:
            path = rule.rule.replace("<int:feedback_id>", str(self.demo_feedback))
            with self.subTest(path=path):
                response = send_form(self.demo, path, {
                    "name": "x", "version": "1", "filename": "x.tflite"})
                self.assertEqual(response.status_code, 403)
        self.assertEqual(self.count(DatasetSample), 0)
        self.assertEqual(self.count(ModelRegistry), 0)
        self.assertEqual(self.count(Feedback, handled=True), 0)

    def test_cannot_write_feedback_on_someone_elses_prediction(self):
        send_form(self.demo, "/feedback", {
            "prediction_id": self.real_prediction, "is_corrected": "false"})
        self.assertEqual(self.count(Feedback, prediction_id=self.real_prediction), 1)


class OwnerAdminTests(DemoAdminCase):
    def test_sees_everything(self):
        page = self.owner.get("/admin").get_data(as_text=True)
        self.assertIn(REAL_NOTE, page)
        self.assertIn(DEMO_NOTE, page)
        self.assertNotIn("View-only demo", page)
        self.assertIn(f"/admin/feedback/{self.real_feedback}/approve", page)

    def test_can_approve(self):
        send_form(self.owner, f"/admin/feedback/{self.real_feedback}/approve")
        self.assertEqual(self.count(Feedback, handled=True), 1)
        self.assertEqual(self.count(DatasetSample), 1)

    def test_can_correct_any_prediction(self):
        send_form(self.owner, "/feedback", {
            "prediction_id": self.real_prediction, "is_corrected": "false"})
        self.assertEqual(self.count(Feedback, prediction_id=self.real_prediction), 2)

    def test_sees_full_logs(self):
        logs = self.owner.get("/admin/analytics/logs").get_json()["logs"]
        self.assertEqual(len(logs), 3)
        self.assertIn("203.0.113.x", {row["ip_address"] for row in logs})


class InitDbTests(DemoAdminCase):
    def test_init_db_is_not_on_the_web(self):
        self.assertEqual(app.test_client().get("/init-db").status_code, 404)


class SampleFeedbackTests(DemoAdminCase):
    def test_sample_feedback_is_labelled_and_added_once(self):
        from scripts.seed_sample_feedback import SAMPLE_EMAIL, add_sample_feedback
        with app.app_context():
            added = add_sample_feedback()
            self.assertGreaterEqual(added, 4)
            self.assertEqual(add_sample_feedback(), 0)
            sample = User.query.filter_by(email=SAMPLE_EMAIL).one()
            self.assertEqual(sample.role, "user")
            rows = Feedback.query.filter_by(user_id=sample.id).all()
            self.assertEqual(len(rows), added)
            self.assertTrue(all(r.note.startswith("Sample") for r in rows))
            self.assertTrue(any(r.handled for r in rows) and any(not r.handled for r in rows))
        page = self.demo.get("/admin").get_data(as_text=True)
        self.assertIn(rows[0].note, page)


if __name__ == "__main__":
    unittest.main()
