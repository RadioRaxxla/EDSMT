"""1.202: the high-gravity warning is for a landing, never for flying past.

From a tester, 2 December: "I'll be near, not even landing on, a planet with
high gravity and the big red warning triangle will appear in the middle of my
screen. Just now it happened as I approached an orbital construction site to
make a delivery ... the nearby planet with the high gravity being reported is
a Class I gas giant. This should probably be fixed so that the warning only
comes up as your ship enters the Orbital Cruise phase of a landing."

The warning was put up for any body the game named with a position beside
it, and for dropping out of supercruise anywhere near a planet. Now it is
shown only for a body that can be landed on, and only when the commander is
on the way down to it or on it: orbital cruise (the game's ApproachBody), the
glide, low over the ground, or landed, in the SRV or on foot there. The red
bar on the boxes follows the same rule.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_gravity.py
"""
import faulthandler
import json
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-gravity1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import highgravity as HG
except Exception as exc:   # noqa: BLE001
    print("  FAIL  highgravity.py did not load: %s" % exc)
    sys.exit(1)
import journal as JN      # noqa: E402

GIANT = "Hedir 5"
HEAVY = "Hedir 3"


class State:
    """What the journal reader knows, as the app reads it."""
    def __init__(self, **kw):
        self.system, self.body = "Hedir", HEAVY
        self.has_position = False
        self.gliding = self.landed = self.in_srv = self.on_foot = False
        self.altitude = None
        self.orbital_body = ("", "")
        self.approached = ("", "")
        self.g, self.kind, self.can = 2.41, "High metal content body", True
        self.__dict__.update(kw)

    def body_profile(self, body=None):
        return {"gravity": self.g, "planet_class": self.kind, "atmosphere": "",
                "volcanism": "", "temperature_k": ""}

    def body_landable(self, body=None):
        return self.can


print("== a body nobody lands on ==")
check("the scan said it cannot be landed on", HG.can_land(False) is False)
check("a gas giant by its class, when no scan said", not HG.can_land(None, "Sudarsky class I gas giant")
      and not HG.can_land(None, "Gas giant with water based life")
      and not HG.can_land(None, "Helium rich gas giant") and not HG.can_land(None, "Water giant"))
check("the scan's word beats the class", HG.can_land(True, "Sudarsky class I gas giant") is True)
check("a rocky world, or one nothing is known of, can be", HG.can_land(None, "High metal content body")
      and HG.can_land(None, "") and HG.can_land(True))

print("== on the way down, or on it ==")
giant = State(body=GIANT, g=1.79, kind="Sudarsky class I gas giant", can=False, has_position=True,
              approached=("Hedir", GIANT), orbital_body=("Hedir", GIANT), altitude=900.0)
check("beside a gas giant: never, whatever else is so", not HG.landing(giant, False, giant.kind))
beside = State(has_position=True, approached=("Hedir", HEAVY))
check("in the ship beside a heavy world that can be landed on, at a site in orbit: no",
      not HG.landing(beside, True, beside.kind))
check("nor from a height the game measures from the planet's centre line (no height given)",
      not HG.landing(State(has_position=True, altitude=None), True, ""))
check("orbital cruise for this body: yes", HG.landing(State(orbital_body=("Hedir", HEAVY)), True, ""))
check("orbital cruise for another body: no", not HG.landing(State(orbital_body=("Hedir", "Hedir 4")), True, ""))
check("the glide: yes", HG.landing(State(gliding=True), True, ""))
check("low over the ground: yes at 2 km and at the line itself",
      HG.landing(State(has_position=True, altitude=2000.0), True, "")
      and HG.landing(State(has_position=True, altitude=HG.LOW_M), True, ""))
check("31 km up: no", not HG.landing(State(has_position=True, altitude=31000.0), True, ""))
check("landed, in the SRV, on foot there: yes",
      all(HG.landing(State(has_position=True, **{how: True}), True, "")
          for how in ("landed", "in_srv", "on_foot")))
check("on foot with no surface position (a station): no", not HG.landing(State(on_foot=True), True, ""))
check("no body named: no", not HG.landing(State(body="", gliding=True), True, ""))
check("a body with nothing known of it is treated as one that can be landed on",
      HG.landing(State(gliding=True, can=None, kind=""), None, ""))

print("== the reader: orbital cruise is the game's ApproachBody, and nothing else ==")


def at(minute, second=0):
    return "2026-12-02T21:%02d:%02dZ" % (minute, second)


def world(name, events):
    folder = os.path.join(TMP, name)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "Journal.2026-12-02T210000.01.log"), "w", encoding="utf-8") as f:
        for event in events:
            f.write(json.dumps(event) + "\n")
    return folder


HEAD = [
    {"timestamp": at(0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
    {"timestamp": at(0, 1), "event": "Commander", "Name": "Raxxla One", "FID": "F1"},
    {"timestamp": at(0, 2), "event": "LoadGame", "Commander": "Raxxla One", "Ship": "panthermkii", "ShipID": 5},
    {"timestamp": at(0, 3), "event": "Location", "StarSystem": "Hedir", "Body": "Hedir A", "BodyType": "Star",
     "Docked": False},
    {"timestamp": at(1), "event": "Scan", "BodyName": GIANT, "StarSystem": "Hedir",
     "PlanetClass": "Sudarsky class I gas giant", "SurfaceGravity": 17.553, "Radius": 21814000.0,
     "Landable": False},
    {"timestamp": at(1, 5), "event": "Scan", "BodyName": HEAVY, "StarSystem": "Hedir",
     "PlanetClass": "High metal content body", "SurfaceGravity": 23.6, "Radius": 5000000.0,
     "Landable": True},
]
DROP = {"timestamp": at(5), "event": "SupercruiseExit", "StarSystem": "Hedir", "Body": GIANT,
        "BodyType": "Planet", "Taxi": False}


def read(name, extra):
    reader = JN.JournalWatcher(world(name, HEAD + list(extra)))
    for _ in range(3):
        reader.poll()
    return reader


dropped = read("dropped", [DROP])
check("the reader knows a scan's word on landing: the gas giant no, the heavy world yes",
      dropped.body_landable(GIANT) is False and dropped.body_landable(HEAVY) is True
      and dropped.body_landable("Hedir 9") is None,
      (dropped.body_landable(GIANT), dropped.body_landable(HEAVY)))
check("dropping out of supercruise beside a planet is not orbital cruise",
      tuple(dropped.orbital_body) == ("", ""), dropped.orbital_body)
down = read("down", [{"timestamp": at(6), "event": "ApproachBody", "StarSystem": "Hedir", "Body": HEAVY}])
check("ApproachBody is: the system and the body", tuple(down.orbital_body) == ("Hedir", HEAVY), down.orbital_body)
for leaving in ("LeaveBody", "SupercruiseEntry", "FSDJump"):
    gone = read("gone-" + leaving, [
        {"timestamp": at(6), "event": "ApproachBody", "StarSystem": "Hedir", "Body": HEAVY},
        {"timestamp": at(9), "event": leaving, "StarSystem": "Hedir", "Body": HEAVY}])
    check("and %s ends it" % leaving, tuple(gone.orbital_body) == ("", ""), gone.orbital_body)

print("== the app: the triangle, the spoken line and the red bar ==")
try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)


class Alarm:
    def __init__(self):
        self.up = []

    def alarm(self, title, detail=""):
        self.up.append(title)
        return True

    def end_alarm(self):
        pass


def app_at(limit=1.5):
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS, high_g_warn=limit)
    A.HIGH_G["limit"] = limit
    app.lines, app.heard = [], []
    app.say = lambda text, colour=None: app.lines.append(text)
    app.speak = lambda line, *a, **k: app.heard.append(line) or True
    app.after = lambda ms, fn: None
    app.overlay = Alarm()
    return app


app = app_at()
app.game = giant
check("his report: beside the gas giant, 1.79 g over the commander's own line of 1.5 g - no triangle, nothing said",
      app.follow_gravity(giant) is False and app.overlay.up == [] and app.heard == [] and app.lines == [],
      (app.overlay.up, app.heard, app.lines))
check("and no red bar on the boxes", app.overlay_hazard() is None, app.overlay_hazard())
app.game = beside
check("beside a site in orbit of a heavy world that can be landed on: nothing either",
      app.follow_gravity(beside) is False and app.overlay.up == [] and app.overlay_hazard() is None,
      (app.overlay.up, app.overlay_hazard()))
cruise = State(has_position=True, orbital_body=("Hedir", HEAVY))
app.game = cruise
check("entering orbital cruise there: the triangle, the line and what is said, once",
      app.follow_gravity(cruise) is True and app.overlay.up == ["HIGH GRAVITY 2.41 g"]
      and app.heard == ["high_gravity"] and len(app.lines) == 1 and "HIGH GRAVITY" in app.lines[0]
      and app.follow_gravity(cruise) is False and len(app.overlay.up) == 1,
      (app.overlay.up, app.heard, app.lines))
check("with the red bar for as long as he is on the way down or on it",
      app.overlay_hazard() == {"text": "HIGH GRAVITY 2.41 g", "gravity": 2.41}, app.overlay_hazard())
app.game = State(has_position=True, in_srv=True)
check("in the SRV on it: the bar stays", (app.overlay_hazard() or {}).get("gravity") == 2.41, app.overlay_hazard())
app.game = State(has_position=True, altitude=None)
check("back up beside the station: the bar is gone", app.overlay_hazard() is None, app.overlay_hazard())
A.HIGH_G["limit"] = 2.0

print("\n%d failure(s)" % len(fails) if fails else "\nFAILURES: 0")
sys.exit(1 if fails else 0)
