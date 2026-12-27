"""Run the real model once on a plain grey picture, the same way the website does.

Needs tflite-runtime. Run from the project folder: python scripts/run_prediction_test.py
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aquadiag.model_loader import get_model  # noqa: E402

if __name__ == "__main__":
    scores = get_model().predict(np.full((1, 224, 224, 3), 128, dtype=np.float32))[0]
    print(f"Best class: number {int(np.argmax(scores))}, score {float(np.max(scores)):.4f}")
    print("All scores:", scores.tolist())
