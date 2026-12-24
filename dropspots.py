"""Where to set the ship down so the Rhino's scanner reaches a mining site (1.204).

The Rhino's scanner reaches REACH_M. A ship set down at the middle of a
site's deposits keeps every one inside that range; a site wider than the
range needs more than one drop point. This works the points out from the
deposits' positions. Plain data and small functions; no window.
"""
import math

REACH_M = 2000.0
SAFETY = 0.9               # keep off the very edge of the scanner's range
MOST = 6


def _circle(points):
    """The smallest circle round `points` ((x, y) pairs): (x, y, radius)."""
    pts = list(dict.fromkeys((float(x), float(y)) for x, y in points))
    if not pts:
        return None
    if len(pts) == 1:
        return pts[0][0], pts[0][1], 0.0

    def two(a, b):
        return (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0, math.hypot(a[0] - b[0], a[1] - b[1]) / 2.0

    def three(a, b, c):
        ax, ay, bx, by, cx, cy = a[0], a[1], b[0], b[1], c[0], c[1]
        d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        if abs(d) < 1e-9:
            return max((two(a, b), two(a, c), two(b, c)), key=lambda t: t[2])
        ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay)
              + (cx * cx + cy * cy) * (ay - by)) / d
        uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx)
              + (cx * cx + cy * cy) * (bx - ax)) / d
        return ux, uy, math.hypot(ax - ux, ay - uy)

    def holds(c, p):
        return math.hypot(p[0] - c[0], p[1] - c[1]) <= c[2] + 1e-6

    # The classic incremental construction; sites are a few dozen points.
    c = two(pts[0], pts[1])
    for i, p in enumerate(pts):
        if holds(c, p):
            continue
        c = (p[0], p[1], 0.0)
        for j in range(i):
            if holds(c, pts[j]):
                continue
            c = two(p, pts[j])
            for k in range(j):
                if not holds(c, pts[k]):
                    c = three(p, pts[j], pts[k])
    return c


def drop_points(points, reach_m=REACH_M, most=MOST):
    """The ship's drop points for `points`, deposit positions as (east,
    north) metres. A list of {"east", "north", "covers", "farthest_m"} where
    covers is the number of deposits inside the scanner's range from there.
    One point when the whole site fits inside the range; more when not."""
    left = [(float(x), float(y)) for x, y in points]
    reach = float(reach_m) * SAFETY
    drops = []
    while left and len(drops) < most:
        whole = _circle(left)
        if whole[2] <= reach:
            group = left
        else:
            seed = max(left, key=lambda p: sum(
                1 for q in left if math.hypot(p[0] - q[0], p[1] - q[1]) <= reach))
            group = [q for q in left if math.hypot(seed[0] - q[0], seed[1] - q[1]) <= reach]
        x, y, _r = _circle(group)
        inside = [p for p in left if math.hypot(p[0] - x, p[1] - y) <= float(reach_m)]
        drops.append({"east": x, "north": y, "covers": len(inside),
                      "farthest_m": max(math.hypot(p[0] - x, p[1] - y) for p in inside)})
        left = [p for p in left if p not in inside]
    return drops


def words(drops, total):
    """What to say about the drop points."""
    if not drops:
        return "No deposit here has a position to work a drop point from."
    if len(drops) == 1:
        d = drops[0]
        return ("Set the ship down at the mark: all %d deposit%s are inside the Rhino's scanner "
                "range of it (the farthest %d m)." % (
                    d["covers"], "" if d["covers"] == 1 else "s", round(d["farthest_m"])))
    return ("This site is wider than the scanner's range, so it takes %d drop points, marked "
            "1 to %d. Together they cover %d of %d deposits." % (
                len(drops), len(drops), sum(d["covers"] for d in drops), total))
