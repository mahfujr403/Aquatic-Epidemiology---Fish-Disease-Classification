"""The real model cannot run in the tests. This one gives the scores that a test asks for."""

import io

import numpy as np
from PIL import Image


class StandInModel:
    """Gives one class the score, and the rest an equal share of what is left."""

    def __init__(self, class_names, name, score):
        self.scores = np.full(len(class_names), (1 - score) / (len(class_names) - 1), dtype=np.float32)
        self.scores[class_names.index(name)] = score

    def predict(self, _photo):
        return self.scores[None, :]


def small_photo():
    """Return a photo as a form field."""
    photo = io.BytesIO()
    Image.new("RGB", (32, 32)).save(photo, "PNG")
    photo.seek(0)
    return photo, "fish.png"
