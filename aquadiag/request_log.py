"""Save one row for each visit to a page, for the admin's request log.

A background thread writes the rows, so that a page never waits for them.
Only a part of the visitor's address is kept, and nothing after a "?" in a link.
"""

import ipaddress
import queue
import threading
import time
from datetime import datetime, timezone

from flask import g, request
from flask_login import current_user

# Page files, and the calls that keep the free server awake.
SKIPPED = ("/static/", "/health", "/favicon.ico")

_waiting = queue.Queue(maxsize=1000)
_starting = threading.Lock()
_writer = None


def init_request_log(app):
    """Call this before anything else that can refuse a request."""

    @app.before_request
    def start_clock():
        g.request_started = time.monotonic()

    @app.after_request
    def save_visit(response):
        if app.config["REQUEST_LOG"] and not request.path.startswith(SKIPPED):
            try:
                _start_writer(app)
                _waiting.put_nowait(_describe(response))
            except queue.Full:
                pass  # The page is more important than its log entry.
            except Exception:
                app.logger.exception("A visit could not be logged")
        return response


def _describe(response):
    return {
        "ip_address": _part_of_address(),
        "user_agent": request.user_agent.string[:512],
        "user_id": current_user.id if current_user.is_authenticated else None,
        "method": request.method[:10],
        "path": request.path[:512],
        "status_code": response.status_code,
        "response_time_ms": round((time.monotonic() - g.request_started) * 1000, 2),
        "referrer": (request.referrer or "").split("?")[0][:512] or None,
        "timestamp": datetime.now(timezone.utc),
    }


def _part_of_address():
    """Return the address without its last part. Render puts the visitor first in this header."""
    sent = request.headers.get("X-Forwarded-For") or request.remote_addr or ""
    try:
        address = ipaddress.ip_address(sent.split(",")[0].strip())
    except ValueError:
        return "unknown"
    if address.version == 4:
        return str(address).rsplit(".", 1)[0] + ".x"
    return f"{ipaddress.ip_network((address, 48), strict=False).network_address}x"


def _start_writer(app):
    global _writer
    with _starting:
        if _writer is None or not _writer.is_alive():
            _writer = threading.Thread(target=_write, args=(app,), daemon=True, name="request-log")
            _writer.start()


def _write(app):
    from . import db
    from .models import RequestLog

    while True:
        visit = _waiting.get()
        try:
            with app.app_context(), db.engine.begin() as connection:
                connection.execute(RequestLog.__table__.insert().values(**visit))
        except Exception:
            app.logger.exception("A visit could not be saved in the request log")
        finally:
            _waiting.task_done()
