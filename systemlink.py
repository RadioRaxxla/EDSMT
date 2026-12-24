"""A system's page in the browser, at the address set in Settings."""

import re
import urllib.parse

MARK = "{system}"


def page_url(template, system):
    """The address with the system's name in it, or "" when there is no
    system, or the address is not a web one with {system} in it."""
    template, system = str(template or "").strip(), str(system or "").strip()
    if not system or MARK not in template or not re.match(r"https?://", template, re.I):
        return ""
    return template.replace(MARK, urllib.parse.quote_plus(system))
