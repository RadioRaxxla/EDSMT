"""1.204: gliding or low in the ship with a marker or a guided deposit set,
the guidance line says the angle down to it, the angle being flown, whether
that lands short or past, and the time to it.

    python tests/test_1204_glide.py
"""
import math
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-glide-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import glide as GL        # noqa: E402
import guidance as GD     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


R = 1500000.0
DEG = math.radians(1.0) * R      # metres in a degree of this body's surface

print("\n-- the angle down --")
check("close in, it is the plain slope", abs(GL.need_deg(1000, 1000, R) - 45) < 0.05,
      GL.need_deg(1000, 1000, R))
check("overhead is straight down", GL.need_deg(0, 500, R) == 90.0)
# Flying a steady angle down over a curved body, step by step, arrives.
need = GL.need_deg(400000.0, 60000.0, R)
ground, height, step = 0.0, 60000.0, 50.0
while ground < 400000.0:
    height -= step * math.tan(math.radians(need)) * (R + height) / R
    ground += step
check("a steady angle that much lands on it, curve and all", abs(height) < 60, height)
for bad in ((1000, 1000, 0), (1000, 1000, None), (1000, None, R), (None, 10, R),
            (1000, 0, R), (1000, -5, R)):
    check("no angle from %r" % (bad,), GL.need_deg(*bad) is None)


def fly(track, frm, to, lat_t=0.0, lon_t=1.0, radius=R, secs=3.0):
    """Two readings `secs` apart, then what the track says."""
    track.feed("k", 100.0, frm[0], frm[1], frm[2], radius)
    track.feed("k", 100.0 + secs, to[0], to[1], to[2], radius)
    return GL.solve(track, 100.0 + secs, lat_t, lon_t, radius)


def angle_flight(angle, start_h=5000.0, moved=600.0):
    """A pair of readings flying east along the equator at `angle` down."""
    return ((0.0, 0.0, start_h),
            (0.0, moved / DEG, start_h - moved * math.tan(math.radians(angle))))


lon_t = 30000.0 / DEG
need = fly(GL.Track(), *angle_flight(0.0), lon_t=lon_t)["need_deg"]
for angle, verdict in ((need, "on"), (need + 8, "short"), (need - 5, "past")):
    got = fly(GL.Track(), *angle_flight(angle), lon_t=lon_t)
    check("flying %.1f is %s" % (angle, verdict), got["verdict"] == verdict
          and abs(got["flown_deg"] - angle) < 0.3, got)
got = fly(GL.Track(), *angle_flight(need), lon_t=lon_t)
check("time to it is what is left over the closing speed",
      abs(got["eta_s"] - got["range_m"] / 200.0) < 2, got)

got = fly(GL.Track(), *angle_flight(-10.0), lon_t=lon_t)
check("climbing is said, not short or past", got["verdict"] == "climbing", got)
got = fly(GL.Track(), *angle_flight(0.0), lon_t=lon_t)
check("level is said", got["verdict"] == "level", got)
got = fly(GL.Track(), *angle_flight(10.0), lat_t=0.0, lon_t=-lon_t)
check("flying away: no verdict and no time", got["verdict"] is None and got["eta_s"] is None
      and got["need_deg"] is not None, got)

track = GL.Track()
track.feed("k", 100.0, 0.0, 0.0, 3000.0, R)
for t in (101.0, 104.0, 110.0):
    track.feed("k", t, 0.0, 0.0, 3000.0, R)
got = GL.solve(track, 110.0, 0.0, lon_t, R)
check("standing still: the angle needed, nothing flown", got["need_deg"] is not None
      and got["flown_deg"] is None and got["verdict"] is None and got["eta_s"] is None, got)
track = GL.Track()
a, b = angle_flight(10.0)
track.feed("k", 100.0, a[0], a[1], a[2], R)
track.feed("k", 103.0, b[0], b[1], b[2], R)
got = GL.solve(track, 120.0, 0.0, lon_t, R)
check("old readings are not the way you are flying now", got["flown_deg"] is None, got)
track.feed("other", 121.0, 0.0, 0.0, 9000.0, R)
track.feed("other", 121.5, 0.0, 0.001, 9000.0, R)
check("too short a look says nothing yet",
      GL.solve(track, 121.5, 0.0, lon_t, R)["flown_deg"] is None)

got = fly(GL.Track(), (0.0, 179.99, 5000.0), (0.0, -179.99, 4900.0), lon_t=-179.8)
check("across the 180 meridian", abs(got["range_m"] - 0.19 * DEG) < 5
      and got["eta_s"] is not None and got["eta_s"] < 60, got)
check("no radius: nothing at all", fly(GL.Track(), *angle_flight(10), radius=0) is None
      and fly(GL.Track(), *angle_flight(10), radius=None) is None)
check("no height: nothing", GL.solve(GL.Track(), 1.0, 0.0, 1.0, R) is None)

print("\n-- the words --")
check("short", GL.words("M1", {"range_m": 42000.0, "need_deg": 12.2, "flown_deg": 21.4,
                               "verdict": "short", "eta_s": 65})
      == "M1 SHORT need 12\u00b0 now 21\u00b0 42 km 1:05")
check("nothing flown yet", GL.words("M1", {"range_m": 900.0, "need_deg": 12.2,
      "flown_deg": None, "verdict": None, "eta_s": None}) == "M1 need 12\u00b0 900 m")
check("climbing", GL.words("M1", {"range_m": 900.0, "need_deg": 12.0, "flown_deg": -4.0,
      "verdict": "climbing", "eta_s": None}) == "M1 CLIMBING need 12\u00b0 900 m")

print("\n-- in the guidance line --")


class Store:
    rows = []

    def at(self, system, body):
        return self.rows

    def location(self, *a):
        return None


class App(GD.GuidanceMixin):
    def __init__(self):
        self.settings, self.store, self._guide_to = {}, Store(), None

    def here(self):
        return "Sys", "Moon"

    def signal(self):
        return ""

    def _survey_map(self):
        return None


def state(**more):
    base = dict(has_position=True, in_srv=False, in_ship=True, on_foot=False, landed=False,
                gliding=True, altitude=4000.0, altitude_any=4000.0, lat=0.0, lon=0.0,
                radius_m=R, rhino_parked=None, ship_down=None)
    base.update(more)
    return types.SimpleNamespace(**base)


clock = [500.0]
GD.time.monotonic = lambda: clock[0]


def look(app, s):
    view = app.guidance_view(s, (s.lat, s.lon), R) or {}
    return view.get("orbit")


app = App()
app._game = None
check("no marker and nothing guided to: no line", look(app, state()) is None)
app.settings["free_marks"] = [{"system": "Sys", "body": "Moon", "n": 1, "lat": 0.0,
                               "lon": lon_t, "name": ""}]
app.game = state()
check("a marker keeps the boxes up", app.guidance_wanted())
got = look(app, state())
check("gliding with a marker: the angle needed", got and got["text"].startswith("M1 need ")
      and got["text"].endswith("30 km")
      and abs(got["bearing"] - 90) < 0.1, got)
clock[0] += 3
moved = state(lon=600.0 / DEG, altitude=3800.0, altitude_any=3800.0)
got = look(app, moved)
check("and then what is being flown", got and got["text"].startswith("M1 SHORT need ")
      and "now 18\u00b0" in got["text"]
      and got["text"].endswith("2:27"), got)
check("low and not gliding shows it too", "need" in look(app, state(gliding=False))["text"])
check("in the glide the height from the body's average is used",
      "need" in look(app, state(altitude=None))["text"])
for name, change in (("landed", dict(landed=True)), ("on foot", dict(on_foot=True)),
                     ("high up and not gliding", dict(gliding=False, altitude=None))):
    got = look(app, state(**change))
    check("hidden when " + name, not got or "need" not in got["text"], got)
app.store.rows = [{"id": "7", "commodity": "Platinum", "lat": 0.0, "lon": 2 * lon_t}]
app._guide_to = "7"
got = look(app, state())
check("a deposit guided to comes before a marker", got and got["text"].startswith("PLATINUM need ")
      and got["text"].endswith("60 km"), got)
clock[0] += 60
got = look(app, state(gliding=False))
check("hovering still with a deposit guided to, the distance line stands",
      got and got["text"].startswith("TO PLATINUM: 60") and "need" not in got["text"], got)
app.settings["orbit_guide"] = False
check("the in-the-ship guidance switch turns it off", look(app, state()) is None)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
