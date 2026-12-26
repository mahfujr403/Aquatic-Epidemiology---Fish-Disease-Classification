"""Limits for the public demo logins.

Their passwords are shown on the login pages, so many visitors share them. Each
visitor sees only the photos of their own visit, which the session remembers.
The demo admin may open every admin page, but it sees sample data and its own
visit only, and saves nothing.
"""

from flask import session
from flask_login import current_user
from sqlalchemy import or_, select

from . import auth_routes, models

# These addresses and their passwords are in the public code. They stay limited
# even if the settings are changed later.
PUBLISHED_ADMIN_EMAIL = "admin@demo.com"
PUBLISHED_RECRUITER_EMAIL = "recruiter@demo.com"

# Made by scripts/seed_sample_feedback.py. ".invalid" can never receive mail.
SAMPLE_EMAIL = "sample.user@aquadiag.invalid"

MAX_PHOTOS = 100  # The browser keeps the list in a cookie, which cannot be large.


def _demo_admin_emails():
    return {auth_routes.ADMIN_DEMO_EMAIL, PUBLISHED_ADMIN_EMAIL}


def is_demo_admin():
    return getattr(current_user, "email", None) in _demo_admin_emails()


def is_shared_account():
    recruiters = {auth_routes.RECRUITER_DEMO_EMAIL, PUBLISHED_RECRUITER_EMAIL}
    return getattr(current_user, "email", None) in _demo_admin_emails() | recruiters


def photos_of_this_visit():
    return session.get("demo_photos", [])


def remember_photo(prediction_id):
    session["demo_photos"] = [*photos_of_this_visit(), prediction_id][-MAX_PHOTOS:]


def own_predictions():
    """Return the predictions of the current user, or of this visit in a shared account."""
    query = models.Prediction.query.filter_by(user_id=current_user.id)
    if is_shared_account():
        query = query.filter(models.Prediction.id.in_(photos_of_this_visit()))
    return query


def demo_user_ids():
    """Return the accounts whose data the demo admin may see."""
    emails = _demo_admin_emails() | {auth_routes.RECRUITER_DEMO_EMAIL, SAMPLE_EMAIL}
    rows = models.User.query.filter(models.User.email.in_(emails)).with_entities(models.User.id)
    return [user_id for (user_id,) in rows]


def visible_feedback():
    """Return the feedback that the current admin may see."""
    query = models.Feedback.query
    if is_demo_admin():
        ids = demo_user_ids()
        # The prediction holds the image, so its owner must be a demo account too.
        query = query.join(models.Feedback.prediction).filter(
            models.Feedback.user_id.in_(ids), models.Prediction.user_id.in_(ids),
            or_(models.Prediction.id.in_(photos_of_this_visit()),
                models.Prediction.user_id.in_(select(models.User.id).filter_by(email=SAMPLE_EMAIL))))
    return query


def visible_logs():
    """Return the request logs that the current admin may see."""
    query = models.RequestLog.query
    if is_demo_admin():
        query = query.filter(models.RequestLog.user_id.in_(demo_user_ids()))
    return query


def hide_visitor_details(row):
    """Remove what could identify a visitor from one log entry."""
    return {**row, "ip_address": None, "user_agent": None, "query_string": None, "referrer": None}
