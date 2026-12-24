"""Where to set the ship down to scan a whole mining location (1.204).

The Rhino's scanner reaches REACH_M from where it stands. This lays stops out
in rings round the middle of a location and says how much of its ground is
within reach of one of them. It is about ground, not about finds. Plain data
and small functions; no window.
"""
import functools
import math

from dropspots import REACH_M

TITLE = "Where to land to scan a whole location"
SIZES = (("5 km", 5000.0), ("7 km", 7000.0))
# How many stops, and the rings they make: every ring divides by three, so
# a third of the circle stands for all of it.
RINGS = {1: (), 4: (3,), 7: (6,), 13: (6, 6), 19: (6, 12)}
COUNTS = tuple(sorted(RINGS))
# The count offered first is the smallest that covers this much, in percent.
ENOUGH = 90
MOST_M = 50000.0


def percent(share):
    """A share as whole percent, rounded down: nearly all is never all."""
    return int(math.floor(share * 100.0 + 1e-9))


def _samples(radius, rings):
    """Points spread evenly over a third of the location."""
    out = []
    for k in range(rings):
        away = radius * (k + 0.5) / rings
        n = max(1, int(round(2.0 * math.pi / 3.0 * (k + 0.5))))
        for j in range(n):
            angle = 2.0 * math.pi / 3.0 * (j + 0.5) / n
            out.append((away * math.sin(angle), away * math.cos(angle)))
    return out


def _places(rings, radii, turn):
    """The stops as (distance, bearing in degrees): the centre, then rings."""
    out = [(0.0, 0.0)]
    for k, (n, away) in enumerate(zip(rings, radii)):
        first = turn if k else 0.0
        out.extend((away, (first + 360.0 * j / n) % 360.0) for j in range(n))
    return out


def _flat(places):
    return [(d * math.sin(math.radians(b)), d * math.cos(math.radians(b)))
            for d, b in places]


def _share(spots, samples):
    reach = REACH_M ** 2
    hit = sum(1 for x, y in samples
              if any((x - e) ** 2 + (y - n) ** 2 <= reach for e, n in spots))
    return hit / float(len(samples))


@functools.lru_cache(maxsize=64)
def _best(radius, count):
    """The rings that put most of the location within reach; for the same
    cover, the ones nearest in."""
    rings = RINGS[count]
    if not rings:
        return _places((), (), 0.0)
    rough = _samples(radius, 14)
    steps = [REACH_M * k / 10.0 for k in range(8, 61) if REACH_M * k / 10.0 <= radius] \
        or [radius / 2.0]
    if len(rings) == 1:
        tries = [((a,), 0.0) for a in steps]
    else:
        turns = (0.0, 15.0) if rings[1] == 12 else (0.0, 30.0)
        tries = [((a, b), turn) for a in steps if a <= 2.2 * REACH_M
                 for b in steps if b >= a + REACH_M / 2.0 for turn in turns] \
            or [((radius / 3.0, radius * 2.0 / 3.0), turns[1])]
    return max((_places(rings, radii, turn) for radii, turn in tries),
               key=lambda p: (_share(_flat(p), rough), -sum(d for d, _b in p)))


@functools.lru_cache(maxsize=64)
def _plan(radius, count):
    places = _best(radius, count)
    spots = _flat(places)
    # A location inside the reach of the middle is covered, whatever the grid.
    if count == 1 or radius <= REACH_M:
        share = min(1.0, (REACH_M / radius) ** 2)
    else:
        share = _share(spots, _samples(radius, 60))
    stops = tuple({"n": k, "distance_m": d, "bearing": b, "east": e, "north": n}
                  for k, ((d, b), (e, n)) in enumerate(zip(places, spots), 1))
    return {"radius_m": radius, "count": count, "percent": percent(share), "stops": stops}


def plan(radius_m, count):
    """{"radius_m", "count", "percent" of the ground within reach, "stops"}
    or None for a size or a count there is no plan for."""
    try:
        radius = float(radius_m)
    except (TypeError, ValueError):
        return None
    if not 0.0 < radius <= MOST_M or count not in RINGS:
        return None
    return _plan(radius, count)


def suggested(radius_m):
    """The fewest stops that cover ENOUGH percent, else the most there are."""
    for count in COUNTS:
        found = plan(radius_m, count)
        if found and found["percent"] >= ENOUGH:
            return count
    return COUNTS[-1]


def lines(found):
    """One line for each stop: its number, how far and which way."""
    return ["%d  the centre" % s["n"] if not s["distance_m"] else
            "%d  %.1f km at %03d\u00b0" % (s["n"], s["distance_m"] / 1000.0,
                                      int(round(s["bearing"])) % 360)
            for s in found["stops"]]


def note(found):
    """What the figure is, in one sentence."""
    return ("%d stop%s: %d%% of the ground within reach of the Rhino's scanner "
            "(%g km) in a location %g km from centre to edge." % (
                found["count"], "" if found["count"] == 1 else "s", found["percent"],
                REACH_M / 1000.0, round(found["radius_m"] / 1000.0, 2)))


def text(found):
    """The whole plan as text to paste."""
    return "\n".join([note(found), "Distance and bearing from the centre:"] + lines(found))
