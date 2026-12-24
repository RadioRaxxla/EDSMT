"""Where to mine along a route (1.204).

The Find window's Many systems search asked along a line instead of round
one system. The line is the route plotted in the galaxy map, which the game
writes beside its journal, or a straight line to a system you name. The
community server answers "within so far of a point", so it is asked at the
stops along the way, and what comes back is put together here: each body
once, at the stop it is nearest to, in the order you would come to it.

"Off route" is the distance from that stop. On a plotted route the stops are
the systems you jump to; on a straight line they are points STEP apart, no
further than the distance searched, so it may be a little over the distance
from the line itself.

Pure but for read_plotted(), which reads one file.
"""
import json
import math
import os

import widefind as WF

AROUND, ALONG = "Around a system", "Along a route"
CHOICES = (AROUND, ALONG)
FILE_NAME = "NavRoute.json"

# How far off the route, when Within says Anywhere, and the furthest. A route
# is searched at no more than MOST_STOPS places: one request each.
DEFAULT_OFF_LY = 50
MOST_OFF_LY = 500
MOST_STOPS = 20

HEADERS_BODY = ("System", "Body", "Off route", "Along") + WF.HEADERS_BODY[3:]
HEADERS_SYSTEM = ("System", "Bodies", "Off route", "Along") + WF.HEADERS_SYSTEM[3:]


def _point(value):
    try:
        got = tuple(float(v) for v in value)
    except (TypeError, ValueError):
        return None
    return got if len(got) == 3 and all(math.isfinite(v) for v in got) else None


def parse_plotted(text):
    """[(system, (x, y, z)), ...] from the game's route file, [] for a route
    that was cleared, or for half a file."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return []
    legs = data.get("Route") if isinstance(data, dict) else None
    out = []
    for leg in legs if isinstance(legs, list) else ():
        if isinstance(leg, dict):
            name, at = str(leg.get("StarSystem") or "").strip(), _point(leg.get("StarPos"))
            if name and at:
                out.append((name, at))
    return out if len(out) > 1 else []


def read_plotted(folder):
    """The route plotted now, from the game's folder. [] with none."""
    try:
        with open(os.path.join(str(folder or ""), FILE_NAME), encoding="utf-8") as handle:
            return parse_plotted(handle.read())
    except (OSError, UnicodeDecodeError):
        return []


def ahead(route, system=""):
    """What is left of a route: from the system you are in, when it is on it."""
    wanted = " ".join(str(system or "").split()).lower()
    for index, (name, _at) in enumerate(route):
        if name.lower() == wanted:
            return list(route[index:])
    return list(route)


def off_ly(within):
    """How far off the route to look, from the Within box (0 is Anywhere)."""
    try:
        got = float(within or 0)
    except (TypeError, ValueError):
        got = 0.0
    return min(got, MOST_OFF_LY) if got > 0 else float(DEFAULT_OFF_LY)


def line(start, end, step):
    """Stops on the straight line from one place to another, both ends in,
    no more than `step` apart: [("", (x, y, z)), ...]."""
    far = math.dist(start, end)
    parts = max(1, int(math.ceil(far / max(1.0, float(step)))))
    return [("", tuple(a + (b - a) * n / parts for a, b in zip(start, end)))
            for n in range(parts + 1)]


def stops(route, off):
    """The places to ask at: [{"name", "at", "along", "jump"}], in order, and
    whether they reach the end of the route. A jump closer to the last stop
    than half of `off` is passed over; the end is always one when it fits."""
    out, along, last, whole = [], 0.0, None, True
    for jump, (name, at) in enumerate(route):
        if last is not None:
            along += math.dist(last, at)
        last = at
        near = out and math.dist(out[-1]["at"], at) < off / 2.0
        if near and jump != len(route) - 1:
            continue
        if len(out) >= MOST_STOPS:
            whole = False
            break
        out.append({"name": name, "at": at, "along": along, "jump": jump})
    return out, whole


def merge(asked, answers, off, whole=True, to=""):
    """One answer, shaped as the Many systems one, out of the answer for each
    stop. Each row carries "along_ly" and "stop" beside its "distance_ly"."""
    best, partial = {}, not whole
    first = answers[0] if answers and isinstance(answers[0], dict) else {}
    for stop, answer in zip(asked, answers):
        answer = answer if isinstance(answer, dict) else {}
        partial = partial or answer.get("complete") is False or bool(answer.get("more"))
        for row in WF.rows(answer):
            far = WF._number(row.get("distance_ly"))
            if far is None:
                continue
            key = (str(row.get("system") or "").lower(), str(row.get("body") or "").lower())
            kept = best.get(key)
            if kept is None or far < kept["distance_ly"]:
                best[key] = dict(row, distance_ly=far, along_ly=stop["along"],
                                 stop=stop["name"], jump=stop["jump"])
    found = sorted(best.values(), key=lambda r: (r["along_ly"], r["distance_ly"]))
    out = {"rows": found, "count": len(found), "total": len(found), "within_ly": off,
           "group": first.get("group") or "body", "complete": not partial,
           "route": {"to": to, "length_ly": asked[-1]["along"] if asked else 0.0,
                     "whole": bool(whole), "plotted": bool(asked and asked[0]["name"])}}
    for name in ("powerplay", "note"):
        if name in first:
            out[name] = first[name]
    return out


def search(ask, off, plotted=None, start=None, to=""):
    """Run the whole search. `ask(near, within)` is one question to the
    server, answered as a dict. `plotted` is a route; without one it is the
    straight line from `start` to the system `to`, whose place the server is
    asked for first. Anything but a list of finds comes back as it was sent."""
    if plotted:
        route, to = plotted, plotted[-1][0]
    else:
        answer = ask(to, off)
        if not isinstance(answer, dict) or answer.get("missing") or answer.get("unplaced"):
            return answer
        centre = answer.get("centre") or {}
        end = _point([centre.get(axis) for axis in "xyz"])
        if end is None:
            return {"rows": [], "unplaced": to}
        route = line(start, end, off)
    asked, whole = stops(route, off)
    answers = []
    for stop in asked:
        answer = ask(stop["at"], off)
        if isinstance(answer, dict) and answer.get("missing"):
            return answer
        answers.append(answer)
    return merge(asked, answers, off, whole, to)


def is_route(answer):
    return isinstance(answer, dict) and isinstance(answer.get("route"), dict)


def headers(answer):
    return HEADERS_SYSTEM if WF.by_system(answer) else HEADERS_BODY


def cells(row, system_rows=False, now=None):
    """One row of cells, in headers() order."""
    out = WF.cells(row, system_rows, now)
    along = WF._number(row.get("along_ly")) or 0.0
    text = "%d Ly" % round(along)
    if row.get("stop"):
        jump = int(row.get("jump") or 0)
        text += " - %s" % ("where you start" if not jump else "jump %d, %s" % (jump, row["stop"]))
    return out[:3] + [(text, "", along)] + out[3:]


def headline(answer):
    """The sentence over the table."""
    route = answer["route"]
    found = WF.rows(answer)
    way = "%s to %s (%d Ly)" % ("the plotted route" if route["plotted"] else "a straight line",
                               route["to"], round(route["length_ly"]))
    off = round(answer.get("within_ly") or DEFAULT_OFF_LY)
    if not found:
        words = ("Nothing shared within %d Ly of %s matches those filters. Widen "
                 "the distance, or tick fewer filters." % (off, way))
    else:
        what = "system" if WF.by_system(answer) else "body"
        many = "systems" if what == "system" else "bodies"
        words = "%d %s within %d Ly of %s, in the order you come to them." % (
            len(found), what if len(found) == 1 else many, off, way)
    if not route["whole"]:
        words = words.replace(" (%d Ly)" % round(route["length_ly"]), "", 1)
        words += " Only the first %d Ly were searched: widen the distance for more of it." % \
            round(route["length_ly"])
    elif answer.get("complete") is False:
        words += " There was more than the server reads in one go: narrow it for the rest."
    return words
