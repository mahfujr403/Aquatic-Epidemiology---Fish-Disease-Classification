"""Download the model during the build, so that the first start is fast.

Run from the project folder: python scripts/download_models_hf.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aquadiag.model_loader import download_model  # noqa: E402

if __name__ == "__main__":
    download_model()
