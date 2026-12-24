"""1.204: a stop in the refining beside a rig with room left does not read as
a rate of nought.

The rate shown is held at what it was at the last tonne, and says paused,
only when the Rhino is at a rig (30 m or less), there is room in the rig and
the Rhino, and no tonne has come for three minutes. Driving between deposits
is still the session and still counts.

    python tests/test_1204_ratehold.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-ratehold-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import filltimer as FT    # noqa: E402
import statuslines as STL  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


T0 = 1_800_000_000.0
print("\n-- the hold --")
hold = getattr(FT, "RateHold", None)
check("the hold is there", hold is not None)
if hold is not None:
    h = hold()
    check("no rate yet, nothing to say", h.step(T0, 0, None, 10.0, True) == (None, False))
    check("tonnes arriving: the rate as it is", h.step(T0 + 60, 5, 20.0, 10.0, True) == (20.0, False))
    check("a short quiet is not a stop", h.step(T0 + 150, 5, 15.0, 10.0, True) == (15.0, False))
    shown, paused = h.step(T0 + 60 + 181, 5, 5.0, 10.0, True)
    check("three quiet minutes at a rig with room: held and paused", paused and shown == 20.0, (shown, paused))
    shown, paused = h.step(T0 + 900, 5, 1.0, 10.0, True)
    check("held however long it stops", paused and shown == 20.0, (shown, paused))
    shown, paused = h.step(T0 + 960, 6, 3.0, 10.0, True)
    check("the next tonne ends it, the live rate again", (shown, paused) == (3.0, False), (shown, paused))

    h = hold()
    h.step(T0, 5, 20.0, 500.0, True)
    check("driving between deposits is still the session (no rig near)",
          h.step(T0 + 400, 5, 8.0, 500.0, True) == (8.0, False))
    check("no rig known at all: the same", h.step(T0 + 500, 5, 7.0, None, True) == (7.0, False))
    h = hold()
    h.step(T0, 5, 20.0, 10.0, False)
    check("the rig is full: it is not a stall", h.step(T0 + 400, 5, 8.0, 10.0, False) == (8.0, False))
    h = hold()
    h.step(T0, 5, 20.0, 31.0, True)
    check("past 30 m is not at the rig", h.step(T0 + 400, 5, 8.0, 31.0, True) == (8.0, False))
    h = hold()
    h.step(T0, 5, 20.0, 30.0, True)
    check("30 m is at the rig", h.step(T0 + 400, 5, 8.0, 30.0, True)[1] is True)
    h = hold()
    h.step(T0, 5, 20.0, 10.0, True)
    h.reset()
    check("a new session forgets it", h.step(T0 + 400, 5, 8.0, 10.0, True) == (8.0, False))

print("\n-- the words --")
check("the tonnes an hour line says paused",
      STL.tph_line(20.0, paused=True) == "20.0  paused", STL.tph_line(20.0, paused=True))
check("and is as it was when not paused", STL.tph_line(20.0) == "20.0" and STL.tph_line(20.0, paused=False) == "20.0")
check("never a nought", STL.tph_line(0.0, paused=True) is None)
lines = STL.build({}, True, 0.3, False, 20.0, "", 0, t_hr_paused=True)
check("build passes it on", lines.get("tph") == "20.0  paused", lines.get("tph"))
check("build is unchanged without it", STL.build({}, True, 0.3, False, 20.0, "", 0).get("tph") == "20.0")
check("the paused word is plain", FT.PAUSED.strip() == "(paused)", FT.PAUSED)

print("\n-- in the app --")
import edsmt as APP       # noqa: E402
check("the window works the hold out", hasattr(APP.EDSMT, "held_rate"))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the status lines use it", "t_hr_paused=" in source)
check("the fill lines use it", "self.held_rate(" in source)

if hasattr(APP.EDSMT, "held_rate"):
    class Win:
        def __init__(self, near, count=3, rhino_t=10):
            self.near, self.count, self.rhino_t = near, count, rhino_t

        def rig_distance_m(self):
            return None if self.near is None else (self.near, self.count)

        class watcher:
            srv_total = 10

    win = Win(10.0)
    win.watcher = Win.watcher
    run = {"started": "2026-12-21T10:00:00Z", "mined": "Platinum:5"}
    first = APP.EDSMT.held_rate(win, "fill", run, 20.0, T0)
    again = APP.EDSMT.held_rate(win, "fill", run, 4.0, T0 + 400)
    check("a stop beside a rig holds the rate in the window", first == (20.0, False) and again == (20.0, True),
          (first, again))
    win2 = Win(None)
    win2.watcher = Win.watcher
    APP.EDSMT.held_rate(win2, "fill", run, 20.0, T0)
    check("with no rig near it is the live rate", APP.EDSMT.held_rate(win2, "fill", run, 4.0, T0 + 400) == (4.0, False))
    win3 = Win(10.0, count=12)
    win3.watcher = Win.watcher
    APP.EDSMT.held_rate(win3, "fill", run, 20.0, T0)
    check("a full rig is not a stall", APP.EDSMT.held_rate(win3, "fill", run, 4.0, T0 + 400) == (4.0, False))
    win4 = Win(10.0)
    win4.watcher = type("W", (), {"srv_total": 72})
    APP.EDSMT.held_rate(win4, "fill", run, 20.0, T0)
    check("a full Rhino is not a stall", APP.EDSMT.held_rate(win4, "fill", run, 4.0, T0 + 400) == (4.0, False))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
