"""One very large upload must not be able to fill the server's memory or disk."""

import io
import os
import unittest

from tests.app_environment import test_environment
from tests.forms import send_form, token_from

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402
from aquadiag import db  # noqa: E402
from aquadiag.models import Prediction, User  # noqa: E402

MEGABYTE = 1024 * 1024
LIMIT = 10 * MEGABYTE


class UploadSizeTests(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(email="visitor@example.com", username="visitor", role="user")
            user.set_password("a-visitor-password")
            db.session.add(user)
            db.session.commit()
        self.client = app.test_client()
        send_form(self.client, "/login", {"email": "visitor@example.com", "password": "a-visitor-password"})

    def upload(self, size):
        photo = (io.BytesIO(b"x" * size), "photo.jpg")
        return send_form(self.client, "/predict", {"image": photo}, page="/predict")

    def test_photo_over_the_limit_is_refused_with_the_reason(self):
        response = self.upload(LIMIT + MEGABYTE)
        self.assertEqual(response.status_code, 413)
        self.assertIn("10 MB", response.get_data(as_text=True))
        with app.app_context():
            self.assertEqual(Prediction.query.count(), 0)

    def test_photo_of_exactly_the_limit_is_not_refused_for_its_size(self):
        self.assertNotEqual(self.upload(LIMIT).status_code, 413)

    def test_upload_that_does_not_tell_its_size_is_refused_too(self):
        body = (b'--b\r\nContent-Disposition: form-data; name="csrf_token"\r\n\r\n'
                + token_from(self.client, "/predict").encode()
                + b'\r\n--b\r\nContent-Disposition: form-data; name="image"; filename="photo.jpg"\r\n\r\n'
                + b"x" * (LIMIT + MEGABYTE) + b"\r\n--b--\r\n")
        # A server passes a chunked request on without a length and marks its end.
        response = self.client.post(
            "/predict", input_stream=io.BytesIO(body), content_type="multipart/form-data; boundary=b",
            environ_overrides={"CONTENT_LENGTH": "", "HTTP_TRANSFER_ENCODING": "chunked",
                               "wsgi.input_terminated": True})
        self.assertEqual(response.status_code, 413)

    def test_page_names_the_limit_for_visitors_and_for_its_script(self):
        page = self.client.get("/predict").get_data(as_text=True)
        self.assertIn('data-max-mb="10"', page)
        self.assertIn("Max 10 MB", page)


if __name__ == "__main__":
    unittest.main()
