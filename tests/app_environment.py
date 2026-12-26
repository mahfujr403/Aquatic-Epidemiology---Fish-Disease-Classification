"""Settings that let the tests load the app without a model or a real database."""

import os
import tempfile

_FOLDER = tempfile.TemporaryDirectory(prefix="aquadiag-tests-")

# Never read from the developer's own shell or .env file.
_REMOVED = (
    "SECRET_KEY", "RENDER", "APP_ENV", "ADMIN_USERNAME",
    "RECRUITER_DEMO_EMAIL", "RECRUITER_DEMO_KEY", "ADMIN_DEMO_EMAIL", "ADMIN_DEMO_KEY",
    "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET", "CLOUDINARY_URL",
)


def test_environment(**extra):
    """Return a full environment for one copy of the app."""
    model = os.path.join(_FOLDER.name, "placeholder.tflite")
    open(model, "ab").close()

    environment = {k: v for k, v in os.environ.items() if k not in _REMOVED}
    environment.update(
        PYTHON_DOTENV_DISABLED="1",
        PYTHONDONTWRITEBYTECODE="1",
        DATABASE_URL="sqlite:///" + os.path.join(_FOLDER.name, "app.db"),
        HF_MODEL_FILE=model,  # The file exists, so nothing is downloaded.
        REQUEST_LOG="0",  # It writes in the background, while the tests reset the tables.
        ADMIN_EMAIL="owner@example.com",
        ADMIN_PASSWORD="a-password-used-only-in-tests",
    )
    environment.update(extra)
    return environment
