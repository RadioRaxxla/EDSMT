"""1.204: a warning before boarding the ship with rigs still down."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-board-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import rigplan as RP  # noqa: E402
import edsmt as A  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  " + repr(extra)) if (extra and not ok) else ""))
    if not ok:
        fails += 1


print("== the rule ==")
check("far from the ship: nothing", RP.board_warning(False, 2000, 3) == (False, False))
check("coming up to the ship with rigs down: said", RP.board_warning(False, 120, 3) == (True, True))
check("still beside it: not said again", RP.board_warning(True, 40, 3) == (True, False))
check("a little way off: still the same approach", RP.board_warning(True, 250, 3) == (True, False))
check("well away: the next approach is fresh", RP.board_warning(True, 500, 3) == (False, False))
check("no rigs down: nothing", RP.board_warning(False, 50, 0) == (False, False))
check("no distance known: nothing", RP.board_warning(False, None, 3) == (False, False))
check("nonsense in: nothing, no error", RP.board_warning(False, "x", "y") == (False, False))

print("== in the app ==")


class State:
    in_rhino = True
    in_srv = True
    lat, lon, radius_m = 10.0, 20.0, 1000000.0
    ship_down = {"lat": 10.0, "lon": 20.0005, "body": "Ega 1"}


class Fake:
    def __init__(self):
        self.flashes, self.lines, self.troubles = [], [], []

    def flash(self, title, detail="", colour=None):
        self.flashes.append((title, detail))

    def say(self, text, colour=None):
        self.lines.append(text)

    def trouble(self, what, exc):
        self.troubles.append((what, repr(exc)))


marks = [{"watched": True, "label": "1"}, {"watched": True, "label": "2"}, {"watched": False, "label": "9"}]
app = Fake()
spoke = A.EDSMT.warn_before_boarding(app, State(), marks)
check("beside the ship with two rigs down: warned", spoke is True and app.flashes
      and app.flashes[0][0] == "RIGS STILL DOWN", (app.flashes, app.troubles))
check("it counts only the rigs of the Rhino being driven", "2 rigs" in app.flashes[0][1], app.flashes)
check("the line names them and says what boarding does", "1, 2" in app.lines[0] and "removes every rig" in app.lines[0], app.lines)
check("once", A.EDSMT.warn_before_boarding(app, State(), marks) is False and len(app.flashes) == 1)
away = State()
away.ship_down = {"lat": 10.5, "lon": 20.0, "body": "Ega 1"}
A.EDSMT.warn_before_boarding(app, away, marks)
check("after driving away and coming back: warned again",
      A.EDSMT.warn_before_boarding(app, State(), marks) is True and len(app.flashes) == 2)
ship = State()
ship.in_rhino = ship.in_srv = False
app2 = Fake()
check("not from the ship or on foot", A.EDSMT.warn_before_boarding(app2, ship, marks) is False and not app2.flashes)
gone = State()
gone.ship_down = None
check("no ship on the ground (dismissed): nothing", A.EDSMT.warn_before_boarding(Fake(), gone, marks) is False)
check("no rigs down: nothing", A.EDSMT.warn_before_boarding(Fake(), State(), []) is False)
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as fh:
    src = fh.read()
check("the rig watch calls it", "self.warn_before_boarding(state, marks)" in src.split("def watch_rigs(self", 1)[1].split("\n    def ", 1)[0])
print("\nFAILURES: %d" % fails)
sys.exit(1 if fails else 0)
