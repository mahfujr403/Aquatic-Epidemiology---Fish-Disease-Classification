"""The request log works again, and keeps no full address and no private text."""

import os
import unittest
from unittest.mock import patch

from tests.app_environment import test_environment
from tests.forms import send_form

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402
from aquadiag import db, request_log  # noqa: E402
from aquadiag.models import RequestLog  # noqa: E402


class RequestLogTests(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            db.drop_all()
            db.create_all()
        self.client = app.test_client()
        on = patch.dict(app.config, REQUEST_LOG=True)
        on.start()
        self.addCleanup(on.stop)
        self.addCleanup(request_log._waiting.join)

    def rows(self):
        request_log._waiting.join()
        with app.app_context():
            return RequestLog.query.order_by(RequestLog.id).all()

    def test_a_visit_is_saved(self):
        self.client.get("/login", headers={"User-Agent": "Test Browser"})
        (row,) = self.rows()
        self.assertEqual((row.method, row.path, row.status_code, row.user_agent, row.user_id),
                         ("GET", "/login", 200, "Test Browser", None))
        self.assertGreaterEqual(row.response_time_ms, 0)

    def test_only_a_part_of_the_address_is_saved(self):
        for address, saved in (("203.0.113.42", "203.0.113.x"), ("203.0.113.42, 10.0.0.1", "203.0.113.x"),
                               ("2001:db8:12:34:56:78:9a:bc", "2001:db8:12::x"), ("not an address", "unknown")):
            with self.subTest(address=address):
                self.client.get("/login", headers={"X-Forwarded-For": address})
                self.assertEqual(self.rows()[-1].ip_address, saved)

    def test_text_after_the_question_mark_is_not_saved(self):
        self.client.get("/login?email=private@example.com",
                        headers={"Referer": "https://example.com/page?token=private"})
        (row,) = self.rows()
        self.assertIsNone(row.query_string)
        self.assertEqual(row.referrer, "https://example.com/page")

    def test_the_signed_in_account_is_saved(self):
        send_form(self.client, "/admin/login", {
            "email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]}, page="/admin/login")
        self.client.get("/admin")
        self.assertIsNotNone(self.rows()[-1].user_id)
        logs = self.client.get("/admin/analytics/logs").get_json()["logs"]
        self.assertIn("/admin", {row["path"] for row in logs})

    def test_a_refused_form_is_saved_too(self):
        self.client.post("/login", data={})
        self.assertEqual([row.status_code for row in self.rows()], [400])

    def test_wake_up_calls_and_page_files_are_not_saved(self):
        for path in ("/health", "/health/ready", "/static/css/index.css", "/favicon.ico"):
            self.client.get(path).close()
        self.assertEqual(self.rows(), [])

    def test_a_database_problem_does_not_break_the_page(self):
        with app.app_context():
            RequestLog.__table__.drop(db.engine)
        with self.assertLogs(app.logger, "ERROR"):
            self.assertEqual(self.client.get("/login").status_code, 200)
            request_log._waiting.join()
        with app.app_context():
            db.create_all()
        self.client.get("/login")
        self.assertEqual(len(self.rows()), 1)

    def test_it_can_be_switched_off(self):
        with patch.dict(app.config, REQUEST_LOG=False):
            self.client.get("/login")
        self.assertEqual(self.rows(), [])


if __name__ == "__main__":
    unittest.main()
