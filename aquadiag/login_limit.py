"""Slow down password guessing: a few tries for each account, then a pause.

The counts are kept in memory. They start again when the app restarts, and each
worker process has its own.
"""

from threading import Lock
from time import monotonic

MAX_TRIES = 10
PAUSE_SECONDS = 15 * 60
MAX_ACCOUNTS = 10_000  # Made-up addresses must not fill the memory.

_attempts = {}
_lock = Lock()


def may_try(email):
    """Count one try for this account. Return False if it has used all of them."""
    with _lock:
        now = monotonic()
        recent = [moment for moment in _attempts.pop(email, []) if now - moment < PAUSE_SECONDS]
        allowed = len(recent) < MAX_TRIES
        if allowed:
            recent.append(now)
        _attempts[email] = recent
        if len(_attempts) > MAX_ACCOUNTS:
            del _attempts[next(iter(_attempts))]  # The one that was used longest ago.
        return allowed


def forget(email):
    """Start the count again after a right password."""
    with _lock:
        _attempts.pop(email, None)
