"""1.204: the ship lifting off by itself while you are in the Rhino is said
once, on screen, with how far away it was.

    python tests/test_1204_shipleft.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-shipleft-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import journal as JN      # noqa: E402
import voicecues as VC    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


R = 1500000.0
now = time.time()
stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))


def ev(**more):
    return dict({"timestamp": stamp, "event": "Liftoff", "PlayerControlled": False}, **more)


class Watcher:
    in_srv = in_rhino = True
    lat, lon, radius_m, body = 10.0, 20.0, R, "Moon"
    ship_was = None
    flags = 0

    def __init__(self, events):
        self.events = events

    def take_voice_events(self):
        out, self.events = self.events, []
        return out


class App:
    follow_cues = APP.EDSMT.follow_cues
    tell_ship_left = getattr(APP.EDSMT, "tell_ship_left", lambda *a: False)

    def __init__(self, *events):
        self.watcher, self.cues, self.settings = Watcher(list(events)), VC.Cues(), {}
        self.said, self.flashed = [], []

    def say(self, text, colour=None):
        self.said.append(text)

    def flash(self, title, detail="", colour=None):
        self.flashed.append((title, detail))


# 0.05 degrees of latitude on this body is 1,309 m.
app = App(ev(Latitude=10.05, Longitude=20.0))
app.follow_cues(now)
app.follow_cues(now + 1)
check("said once, in the status line and over the game", len(app.said) == 1
      and len(app.flashed) == 1, (app.said, app.flashed))
check("it says how far away the ship was", "1.31 km" in " ".join(app.said)
      and "1.31 km" in app.flashed[0][1] if app.flashed else False, (app.said, app.flashed))

app = App(ev())
app.watcher.ship_was = {"lat": 10.0, "lon": 20.01, "body": "Moon"}
app.follow_cues(now)
check("with no position on the line, where it was last parked is used",
      "258 m" in " ".join(app.said),
      app.said)

app = App(ev())
app.watcher.ship_was = {"lat": 10.0, "lon": 20.01, "body": "Elsewhere"}
app.follow_cues(now)
check("never a distance to another body", len(app.said) == 1 and " m" not in app.said[0]
      and "km" not in app.said[0], app.said)

for name, change in (("you flew it", dict(PlayerControlled=True)),
                     ("an old line read again", dict(timestamp="2020-01-01T00:00:00Z")),
                     ("a touchdown", dict(event="Touchdown"))):
    app = App(dict(ev(), **change))
    app.follow_cues(now)
    check("silent when " + name, app.said == [] and app.flashed == [], app.said)
app = App(ev())
app.watcher.in_srv = app.watcher.in_rhino = False
app.follow_cues(now)
check("silent outside the Rhino", app.said == [], app.said)

print("\n-- the reader keeps where it was parked --")
w = JN.JournalWatcher(TMP)
w.ship_down = {"lat": 1.0, "lon": 2.0, "body": "Moon"}
w._note_parked("Liftoff", ev())
check("ship_down is cleared and remembered", w.ship_down is None
      and getattr(w, "ship_was", None) == {"lat": 1.0, "lon": 2.0, "body": "Moon"})

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
