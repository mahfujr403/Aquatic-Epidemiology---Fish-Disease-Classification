"""One very large upload must not be able to fill the server's memory or disk."""

import io
import os
import struct
import unittest
import zlib

from tests.app_environment import test_environment
from tests.forms import send_form, token_from

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402
from aquadiag import db  # noqa: E402
from aquadiag.models import Prediction, User  # noqa: E402

MEGABYTE = 1024 * 1024
LIMIT = 10 * MEGABYTE


def png_that_claims(width, height):
    """A PNG with a size but no picture data. Decoding it fails, so a clean refusal came first."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", b"") + chunk(b"IEND", b"")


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
        return self.send_photo(b"x" * size, "photo.jpg")

    def send_photo(self, content, name="photo.png"):
        return send_form(self.client, "/predict", {"image": (io.BytesIO(content), name)}, page="/predict")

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

    def test_photo_with_too_many_pixels_is_refused_before_it_is_opened(self):
        # The last one is so large that Pillow itself refuses it.
        for width, height in ((5001, 5000), (12000, 12000), (20000, 20000)):
            with self.subTest(width=width, height=height):
                response = self.send_photo(png_that_claims(width, height))
                self.assertEqual(response.status_code, 413)
                self.assertIn("25 megapixels", response.get_data(as_text=True))

    def test_photo_with_exactly_the_most_pixels_is_opened(self):
        self.assertNotEqual(self.send_photo(png_that_claims(5000, 5000)).status_code, 413)

    def test_page_names_the_limit_for_visitors_and_for_its_script(self):
        page = self.client.get("/predict").get_data(as_text=True)
        self.assertIn('data-max-mb="10"', page)
        self.assertIn('data-max-megapixels="25"', page)
        self.assertIn("Max 10 MB", page)


if __name__ == "__main__":
    unittest.main()
