"""Limits for the public demo admin.

Its password is shown on the login page, so everyone can use it. It may open
every admin page, but it sees demo and sample accounts only and saves nothing.
"""

from flask_login import current_user

from . import auth_routes, models

# This address and its password are in the public code. It stays limited even
# if ADMIN_DEMO_EMAIL is changed later.
PUBLISHED_ADMIN_EMAIL = "admin@demo.com"

# Made by scripts/seed_sample_feedback.py. ".invalid" can never receive mail.
SAMPLE_EMAIL = "sample.user@aquadiag.invalid"


def _demo_admin_emails():
    return {auth_routes.ADMIN_DEMO_EMAIL, PUBLISHED_ADMIN_EMAIL}


def is_demo_admin():
    return getattr(current_user, "email", None) in _demo_admin_emails()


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
            models.Feedback.user_id.in_(ids), models.Prediction.user_id.in_(ids))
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
