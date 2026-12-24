"""Free markers on the map (1.204).

A right-click on the map puts a numbered marker down: a spot to come back
to, a rock to steer round, the place the ship is to land. Each is kept as a
place on its body, so it stays where it was put while you drive, and the map
says how far and which way it is.

Plain logic: no window.
"""
import math
import re

import planring as PRG
import planview as PV

MOST = 20                   # on one body
NAME_MOST = 18
ON_SITE_M = 30.0            # this near a marker, you are at it


_DEG = re.compile("\u00b0|\u00ba|\u02da|\\bdeg(?:rees?)?\\b")
_NOT_DEGREES = re.compile("['\"\u2032\u2033\u2019\u201d]")
_PARTS = re.compile(r"(?P<num>[+-]?\d+(?:[.,]\d+)?)"
                    r"|\b(?P<side>north|south|east|west|[nsew])(?![a-z])"
                    r"|\b(?P<label>lat|lon|long|lng)(?:itude)?(?![a-z])"
                    r"|(?<=\d)(?P<stuck>[nsew])(?![a-z])")


def read_position(text):
    """(latitude, longitude) from what a commander types: "-21.4, 63.9",
    "21.4 S 63.9 E", "S 21,4; E 63,9". Raises ValueError for anything that
    is not certainly one position."""
    raw = _DEG.sub(" ", str(text or "").lower()).replace("\u2212", "-")
    # Minutes and seconds, or a dash standing on its own, would be misread.
    if _NOT_DEGREES.search(raw) or re.search(r"-\s+\d", raw):
        raise ValueError("not a position")
    numbers, sides, labels, order = [], [], [], ""
    for found in _PARTS.finditer(raw):
        kind = found.lastgroup
        if kind == "num":
            numbers.append(found.group(kind))
            order += "n"
        elif kind == "label":
            labels.append(found.group(kind)[:3] == "lat")
        else:
            sides.append(found.group(kind)[0])
            order += "s"
    if len(numbers) == 1 and numbers[0].count(",") == 1 and not sides:
        numbers = numbers[0].split(",")
    if len(numbers) != 2:
        raise ValueError("not a latitude and a longitude")
    pair = [float(n.replace(",", ".")) for n in numbers]
    if not sides:
        if labels == [False, True]:
            pair.reverse()
        return pair[0], pair[1]
    # A letter for each, both before their numbers or both after.
    if order not in ("snsn", "nsns") or (sides[0] in "ns") == (sides[1] in "ns"):
        raise ValueError("one letter of N or S, and one of E or W")
    signed = []
    for value, side in zip(pair, sides):
        if value < 0 and side in "ne":
            raise ValueError("a minus and a letter that disagree")
        signed.append(-abs(value) if side in "sw" else value)
    if sides[0] in "ew":
        signed.reverse()
    return signed[0], signed[1]


def _on(mark, system, body):
    return isinstance(mark, dict) and mark.get("system") == system \
        and mark.get("body") == body


def clean(marks):
    """The kept list with anything that is not a marker left out."""
    out = []
    for mark in marks if isinstance(marks, list) else []:
        try:
            if not isinstance(mark, dict) or not mark.get("system") or not mark.get("body"):
                continue
            out.append({"system": str(mark["system"]), "body": str(mark["body"]),
                        "n": int(mark["n"]), "lat": float(mark["lat"]),
                        "lon": float(mark["lon"]),
                        "name": str(mark.get("name") or "")[:NAME_MOST]})
        except (KeyError, TypeError, ValueError):
            continue
    return out


def here(marks, system, body):
    return [m for m in clean(marks) if _on(m, system, body)]


def next_number(marks, system, body):
    used = {m["n"] for m in here(marks, system, body)}
    n = 1
    while n in used:
        n += 1
    return n


def add(marks, system, body, lat, lon, name=""):
    """(the list with a marker added, the marker), or (the list as it was,
    None) when it has no place or the body already has MOST."""
    kept = clean(marks)
    spot = PRG.make(system, body, lat, lon)
    if spot is None or len(here(kept, system, body)) >= MOST:
        return kept, None
    mark = dict(spot, n=next_number(kept, system, body), name=str(name or "")[:NAME_MOST])
    return kept + [mark], mark


def add_at(marks, system, body, east_m, north_m, lat, lon, radius_m, name=""):
    """A marker `east_m`, `north_m` from (lat, lon): where a right-click on
    the map landed, measured from you."""
    spot = PRG.place_at(system, body, east_m, north_m, lat, lon, radius_m)
    if spot is None:
        return clean(marks), None
    return add(marks, system, body, spot["lat"], spot["lon"], name)


def remove(marks, system, body, n):
    """The list without marker `n` on this body."""
    return [m for m in clean(marks) if not (_on(m, system, body) and m["n"] == int(n))]


def clear(marks, system, body):
    """The list without any marker on this body."""
    return [m for m in clean(marks) if not _on(m, system, body)]


def offsets(marks, system, body, lat, lon, radius_m):
    """This body's markers as the map draws them: number, name, metres east
    and north of (lat, lon), and how far and which way that is."""
    out = []
    for mark in here(marks, system, body):
        place = PRG.offset(mark, system, body, lat, lon, radius_m)
        if place is None:
            continue
        metres, bearing = PV.to_polar(place[0], place[1])
        out.append({"n": mark["n"], "name": mark["name"], "east": place[0],
                    "north": place[1], "range_m": metres, "bearing": bearing})
    return sorted(out, key=lambda m: m["n"])


def tag(mark):
    """"M3", or the marker's own name when it has one."""
    return mark.get("name") or "M%d" % int(mark.get("n") or 0)


def on_site(mark):
    """Whether you are at this marker. Not known is not there."""
    try:
        return float(mark["range_m"]) <= ON_SITE_M
    except (KeyError, TypeError, ValueError):
        return False


def words(mark):
    """"M3  412 m  NE 047 deg", and "M3  ON SITE" once you are at it: that
    near, a bearing swings about and says nothing."""
    metres = float(mark.get("range_m") or 0.0)
    if on_site(mark):
        return "%s  ON SITE" % tag(mark)
    far = "%.2f km" % (metres / 1000.0) if metres >= 1000.0 else "%d m" % int(round(metres))
    bearing = float(mark.get("bearing") or 0.0)
    return "%s  %s  %s %03d deg" % (tag(mark), far, PV.compass_point(bearing),
                                    int(round(bearing)) % 360)


def near(marks, x, y, to_canvas, reach=10):
    """Which drawn marker is under (x, y), or None. `marks` are `offsets`
    rows and `to_canvas` the map's own transform."""
    best = None
    for mark in marks or []:
        mx, my = to_canvas(mark["east"], mark["north"])
        away = math.hypot(mx - x, my - y)
        if away <= reach and (best is None or away < best[0]):
            best = (away, mark)
    return best[1] if best else None
