"""A request is never silently changed on the way (1.202).

When a server answers a POST with "moved" (301 or 302), Python sends it again
as a GET with nothing in it. A service moved its address to the same one with
a slash on the end, and from that day every send arrived there empty and came
back empty, for days, reading as if the service were down.

KeepPost sends a redirected POST again as a POST, with its body and its
headers, and only to the same host: to any other host it is refused, so a key
never follows a redirect off the site it was meant for. A 303 is the server
asking for a GET of another page, and is left as Python does it, as is every
request that carries nothing.

Pure: a handler for urllib, with no window and no settings.
"""
import urllib.error
import urllib.parse
import urllib.request

# The statuses that mean "the same request, at this other address".
SAME_AGAIN = (301, 302, 307, 308)


def _where(url):
    """(host, port) of an address, lower case, with the scheme's own port."""
    parts = urllib.parse.urlsplit(str(url or ""))
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        port = None
    if port is None:
        port = {"http": 80, "https": 443}.get((parts.scheme or "").lower())
    return host, port


def same_host(first, second):
    """True when both addresses are the same host and port, and the second
    is not a step down from HTTPS to plain HTTP."""
    one, two = urllib.parse.urlsplit(str(first or "")), urllib.parse.urlsplit(str(second or ""))
    if one.scheme.lower() == "https" and two.scheme.lower() != "https":
        return False
    return bool(_where(first)[0]) and _where(first) == _where(second)


class KeepPost(urllib.request.HTTPRedirectHandler):
    """Redirects as Python follows them, but a request with a body keeps it."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.data is None or code not in SAME_AGAIN:
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        if not same_host(req.full_url, newurl):
            raise urllib.error.HTTPError(
                req.full_url, code,
                "sent on to another site (%s): not followed" % (_where(newurl)[0] or "?"),
                headers, fp)
        return urllib.request.Request(
            newurl, data=req.data, headers=dict(req.headers),
            origin_req_host=req.origin_req_host, unverifiable=True,
            method=req.get_method())
