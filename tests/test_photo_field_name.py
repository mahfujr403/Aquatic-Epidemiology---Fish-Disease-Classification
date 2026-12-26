"""A screen reader must be able to say what the photo field is for."""

import os
import re
import unittest

from tests.app_environment import test_environment

os.environ.clear()
os.environ.update(test_environment())

from app import app  # noqa: E402

TEMPLATES = os.path.join(app.root_path, "templates")


class PhotoFieldNameTest(unittest.TestCase):
    def test_photo_field_has_a_name(self):
        with open(os.path.join(TEMPLATES, "prediction.html"), encoding="utf-8") as page:
            field = re.search(r'<input type="file"[^>]*id="imageInput"[^>]*>', page.read())
        self.assertRegex(field.group(0), r'aria-label="[^"]+"')

    def test_logout_picture_is_decoration(self):
        with open(os.path.join(TEMPLATES, "logout_button.html"), encoding="utf-8") as page:
            self.assertIn('<svg aria-hidden="true"', page.read())


if __name__ == "__main__":
    unittest.main()
