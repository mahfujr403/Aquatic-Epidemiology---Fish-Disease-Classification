"""Send a form the way a page of the app does."""

import re

_TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')


def token_from(client, page):
    """Return the form token on a page, or None if the page has none."""
    found = _TOKEN.search(client.get(page).get_data(as_text=True))
    return found.group(1) if found else None


def send_form(client, path, data=None, page="/login"):
    """Open a page first, then send a form with the token from it."""
    return client.post(path, data={**(data or {}), "csrf_token": token_from(client, page)})
