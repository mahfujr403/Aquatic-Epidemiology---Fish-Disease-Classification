"""Add labelled sample feedback, so that the demo admin page is not empty.

Run from the project folder: python -m scripts.seed_sample_feedback
It adds one sample account that nobody can log in to. Running it again adds nothing.
"""

import secrets

from aquadiag import db
from aquadiag.demo_admin import SAMPLE_EMAIL
from aquadiag.models import Feedback, Prediction, User

# predicted class, confidence, corrected class (None = correct), already reviewed, note
SAMPLES = (
    ("Healthy Fish", 0.94, None, False, "Sample: the result matches."),
    ("Parasitic diseases", 0.81, "Fungal diseases Saprolegniasis", False, "Sample: white growth on the fin, not parasites."),
    ("Bacterial gill disease", 0.88, None, True, "Sample: confirmed and reviewed."),
    ("Viral diseases White tail disease", 0.77, "Healthy Fish", True, "Sample: light reflection on the tail."),
    ("Unknown", 0.52, "Bacterial Red disease", False, "Sample: blurred photo, low confidence."),
)


def add_sample_feedback():
    """Add the samples once. Return how many were added."""
    if User.query.filter_by(email=SAMPLE_EMAIL).first():
        return 0
    user = User(email=SAMPLE_EMAIL, username="SampleVisitor", role="user")
    user.set_password(secrets.token_urlsafe(32))
    db.session.add(user)
    db.session.flush()
    for predicted, confidence, corrected, reviewed, note in SAMPLES:
        prediction = Prediction(
            predicted_class=predicted, confidence=confidence, model_used="Sample data",
            image_path="", user_id=user.id)
        db.session.add(prediction)
        db.session.flush()
        db.session.add(Feedback(
            corrected_label=corrected or predicted, is_corrected=corrected is not None,
            note=note, prediction_id=prediction.id, user_id=user.id, handled=reviewed))
    db.session.commit()
    return len(SAMPLES)


if __name__ == "__main__":
    from app import app

    with app.app_context():
        print(f"Added {add_sample_feedback()} sample feedback items.")
