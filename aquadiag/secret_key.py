"""Choose the key that signs login sessions.

Anyone who knows this key can sign their own admin session, so the app must
never fall back to a value written in the public code.
"""

import secrets

MINIMUM_LENGTH = 32

_HELP = (
    "SECRET_KEY must be set to a private value of at least "
    f"{MINIMUM_LENGTH} characters. Create one with: "
    'python -c "import secrets; print(secrets.token_urlsafe(48))"'
)


def is_production(environment):
    """Render sets RENDER by itself. Other hosts can set APP_ENV=production."""
    return (
        environment.get("RENDER", "").strip().lower() == "true"
        or environment.get("APP_ENV", "").strip().lower() == "production"
    )


def load_secret_key(environment):
    """Return a safe key, or stop the app in production if there is none.

    On a developer's computer a missing or weak key is replaced by a random
    one. Logins then end at each restart.
    """
    key = environment.get("SECRET_KEY", "").strip()
    if len(key) >= MINIMUM_LENGTH:
        return key
    if is_production(environment):
        raise RuntimeError(_HELP)
    return secrets.token_urlsafe(48)
