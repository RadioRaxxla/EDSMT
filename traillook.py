"""How the driven line on the map is drawn (1.204): which part of it is since
the deposit marked last, and which part is well behind you.

Points are (east, north) in metres, oldest first, ending where you are. The
line keeps no times, so "since" is since it last passed the deposit.
"""
import math

# The line passed a deposit when it came this near.
NEAR_M = 60.0
# Further back along the line than this is drawn dimmer.
FADE_M = 5000
# Since the last mark; the same well behind you; the usual line well behind.
SINCE = "#ff7a18"
SINCE_OLD = "#8a4a1c"
OLD = "#2b5a60"


def length(points):
    """How long a line is, in metres."""
    return sum(math.hypot(b[0] - a[0], b[1] - a[1])
               for a, b in zip(points, points[1:]))


def _nearest_on(a, b, spot):
    """(how far along a to b, 0 to 1; how far off) of the point nearest."""
    de, dn = b[0] - a[0], b[1] - a[1]
    square = de * de + dn * dn
    along = 0.0 if not square else max(0.0, min(1.0, (
        (spot[0] - a[0]) * de + (spot[1] - a[1]) * dn) / square))
    return along, math.hypot(a[0] + along * de - spot[0], a[1] + along * dn - spot[1])


def _marks(points, mark):
    """Metres along the line where it last passed the mark, or None."""
    done, passed, best = 0.0, None, None
    for a, b in zip(points, points[1:]):
        step = math.hypot(b[0] - a[0], b[1] - a[1])
        along, off = _nearest_on(a, b, mark)
        if off <= NEAR_M:
            if best is None or off <= best:
                passed, best = done + along * step, off
        else:
            # Away again: the next time near is a new pass.
            best = None
        done += step
    return passed


def _cut(points, at):
    """The line in two at `at` metres along it; the halves share the point."""
    done = 0.0
    for k, (a, b) in enumerate(zip(points, points[1:])):
        step = math.hypot(b[0] - a[0], b[1] - a[1])
        if step and done + step >= at:
            part = (at - done) / step
            spot = (a[0] + part * (b[0] - a[0]), a[1] + part * (b[1] - a[1]))
            head = points[:k + 1] + ([spot] if part > 0 else [])
            tail = [spot] + (points[k + 1:] if part < 1 else points[k + 2:])
            return head, tail
        done += step
    return points, []


def pieces(line, mark=None):
    """The line in the pieces it is drawn in, oldest first: [{"points",
    "since": after the mark, "old": well behind you}]. [] for no line."""
    try:
        points = [(float(e), float(n)) for e, n in line or []]
    except (TypeError, ValueError):
        return []
    whole = length(points)
    if len(points) < 2 or not whole:
        return []
    try:
        mark = (float(mark[0]), float(mark[1])) if mark else None
    except (TypeError, ValueError, IndexError):
        mark = None
    since = _marks(points, mark) if mark else None
    since = whole if since is None else since
    old = whole - FADE_M
    found, start, rest = [], 0.0, points
    for end in sorted({at for at in (since, old) if 0 < at < whole}) + [whole]:
        head, rest = _cut(rest, end - start) if end < whole else (rest, [])
        found.append({"points": head, "since": start >= since, "old": end <= old})
        start = end
    return found
