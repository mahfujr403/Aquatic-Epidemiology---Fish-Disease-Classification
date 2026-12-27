"""The model must get the pixels as it got them in training: raw values from 0 to 255.

The training notebook defines a layer that divides by 255, but never uses it.
"""

import io
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from tests.app_environment import test_environment
from tests.forms import send_form
from tests.stand_in_model import StandInModel

os.environ.clear()
os.environ.update(test_environment())

from app import app, class_names  # noqa: E402
from aquadiag import db  # noqa: E402
from aquadiag.models import User  # noqa: E402

PROJECT = pathlib.Path(__file__).resolve().parent.parent


class RecordingModel(StandInModel):
    def predict(self, photo):
        self.photo = photo
        return super().predict(photo)


class ImagePreparationTests(unittest.TestCase):
    def test_a_white_photo_reaches_the_model_as_255(self):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(email="visitor@example.com", username="visitor", role="user")
            user.set_password("a-visitor-password")
            db.session.add(user)
            db.session.commit()
        client = app.test_client()
        send_form(client, "/login", {"email": "visitor@example.com", "password": "a-visitor-password"})

        photo = io.BytesIO()
        Image.new("RGB", (32, 32), "white").save(photo, "PNG")
        photo.seek(0)
        model = RecordingModel(class_names, "Healthy Fish", 0.95)
        with tempfile.TemporaryDirectory() as uploads, patch.dict(app.config, MODEL=model, UPLOAD_DIR=uploads):
            send_form(client, "/predict", {"image": (photo, "fish.png")}, page="/predict")

        self.assertEqual(model.photo.shape, (1, 224, 224, 3))
        self.assertEqual((model.photo.min(), model.photo.max()), (255, 255))

    def test_only_one_file_loads_a_model(self):
        # A second loader once divided the pixels by 255, against the training.
        loaders = [file.name for file in PROJECT.rglob("*.py")
                   if "tests" not in file.parts and "Interpreter(" in file.read_text()]
        self.assertEqual(loaders, ["model_loader.py"])


if __name__ == "__main__":
    unittest.main()
