"""1.202: "Still there?" is not asked again and again inside one mining session.

From play, 28 November: four Iridium deposits 10 to 90 m apart, rigs on them,
the ship parked 2.96 km away. "Still there? UPDATE or DEPOSIT DEPLETED" was
asked 40 times and "Left the Iridium deposit without UPDATE or DEPOSIT
DEPLETED" said 37 times in one session: a trip to the ship to unload counted
as leaving, so everything was asked again on the way back.

Now a visit ends only when you leave the body (another body, another system,
or the game says you left the planet), never by distance. A deposit with a rig
on it, or mined from on this visit, is not asked about; the "Left ..." line is
once a deposit a visit and never for one in use; tonnes refined from a deposit
count as seeing it (the same close of the question UPDATE makes, with nothing
written to the deposit and nothing uploaded).

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_visit.py
"""
import faulthandler
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-visit1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import recheck as RC      # noqa: E402
import survey as SV       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


R = 1200000.0
M = 180.0 / (3.141592653589793 * R)       # one metre of latitude, in degrees

try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Box:
    def __init__(self, text=""):
        self.text = text

    def get(self):
        return self.text

    def set(self, text):
        self.text = text


class Community:
    ready = can_read = True
    can_verify = False

    def __init__(self):
        self.calls = []

    def report_seen(self, *a):
        self.calls.append(("seen",) + a)
        return True

    def report_depletion(self, *a, **kw):
        self.calls.append(("out",) + a)
        return True


def new_app():
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.settings["ask_still_there"] = True     # 1.204: the question is asked only when switched on
    app.heard, app.flashes, app.lines = [], [], []
    app.speak = lambda line_id, **kw: app.heard.append(line_id) or True
    app.say = lambda text, *a, **kw: app.lines.append(text)
    app.flash = lambda *a, **kw: app.flashes.append(a)
    app.trouble = lambda *a, **kw: app.lines.append("TROUBLE %s %s" % a[:2])
    app.here = lambda: ("Ega", "Ega 1")
    app.watcher = Thing(cmdr="Tester")
    app.community = Community()
    app.store = SV.Survey(tempfile.mkdtemp(prefix="store-", dir=TMP))
    app.shared = {}
    app.selected = None
    app.fields = {"commodity": Box("Platinum"), "amount": Box(""), "density": Box(""), "rigs": Box("")}
    for name in ("refresh_locations", "refresh_deposits", "refresh_commodities", "redraw",
                 "refresh_location_note", "refresh_signal_box", "save_visits", "far_arrived"):
        setattr(app, name, lambda *a, **kw: None)
    app.on_pick = lambda row: None
    app.pick_deposit = lambda row, guide=True: setattr(app, "selected", row)
    app.refine_ranged = lambda commodity="", spec=None: None
    app.share = lambda record, tonnes=None: None
    app.post_discord_find = lambda record: None
    app.signal = lambda: "1"
    app.key = lambda name, fallback="": fallback
    app.crowd_figures = lambda: Thing(regrow_days=None, tonnes=None)
    app.deposit_cues = lambda *a, **kw: app.heard.append("cues")
    app.remember_body = lambda *a: None
    app.rigs_fit_here = lambda state, rigs: ""
    app.clear_deposit_boxes = lambda: None
    return app


def at(app, metres, in_srv=True):
    app.game = Thing(has_position=True, in_srv=in_srv, lat=10.0 + metres * M, lon=20.0, radius_m=R,
                     detected_type="", detected_density="", cmdr="Raxxla One", system="Ega", body="Ega 1",
                     body_leaves=app.__dict__.get("_leaves", 0),
                     left_body_at=app.__dict__.get("_left_at"), body_temperature=lambda: None,
                     body_profile=lambda: {"planet_class": "", "gravity": "", "atmosphere": "", "volcanism": ""})
    app.follow_deposit(app.game)


def refine(app, metres, tonnes=1):
    for _ in range(tonnes):
        app.credit_refined({"in_srv": True, "lat": 10.0 + metres * M, "lon": 20.0, "radius_m": R,
                            "commodity": "Iridium", "system": "Ega", "body": "Ega 1",
                            "when": "2026-11-28T10:00:00Z"})


def left_lines(app):
    return sum(1 for line in app.lines if "without UPDATE" in line)


print("== four deposits, two rigs, the ship 3 km away ==")
app = new_app()
asks, answers = [], []
real_ask, real_answered = app.ask_still_there, app.answered
app.ask_still_there = lambda d: (real_ask(d) and asks.append(str(d["id"]))) or False
app.answered = lambda i: (answers.append(str(i)), real_answered(i))[1]
rows = []
for name, metres in (("A", 0.0), ("B", 10.0), ("C", 100.0), ("D", 190.0)):
    rows.append(app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity="Iridium",
                                      rigs="4", density="High", amount="High",
                                      lat="%.6f" % (10.0 + metres * M), lon="20.000000",
                                      recorded="2026-10-03T10:00:00Z"))
a, b, c, d = rows
app.rigs_at = {"system": "Ega", "body": "Ega 1", "rigs": [
    {"n": 1, "lat": 10.0 - 2 * M, "lon": 20.0, "at": 1.0, "commodity": "Iridium"},
    {"n": 2, "lat": 10.0 + 12 * M, "lon": 20.0, "at": 2.0, "commodity": "Iridium"}]}
app._rigs_here = lambda: list(app.rigs_at["rigs"])
check("a rig is on the deposit nearest it, of four a few metres apart",
      RC.rigged_ids(app.rigs_at["rigs"], rows, R, 100.0) == {str(a["id"]), str(b["id"])},
      RC.rigged_ids(app.rigs_at["rigs"], rows, R, 100.0))
before_c = {k: c.get(k) for k in ("amount", "density", "rigs")}
refine(app, 100.0)
check("tonnes refined at C went to C", "Iridium:1" in str(c.get("mined")), c.get("mined"))
for _loop in range(3):
    for metres in (0.0, 10.0, 100.0, 190.0):
        at(app, metres)
    at(app, 3000.0, in_srv=False)
    at(app, 3000.0, in_srv=False)
check("three loops to a ship 3 km away: the only question was for the deposit with nothing on it",
      asks == [str(d["id"])], asks)
check("one 'Left' line at most, and it is that deposit's", left_lines(app) <= 1, app.lines)
check("only the deposit not in use is on the list for the next start",
      set(app.visits.ids()) <= {str(d["id"])}, app.visits.ids())
# C was mined from before it was driven onto, so it was dealt with already.
# 1.202: no arrival line for a deposit with a rig on it or mined from this
# visit (A and B have rigs, C was mined): only D, which has none, is announced.
check("the arrival is said once, for the one deposit not in use, never again on the loops",
      app.heard.count("arrived") == 1, app.heard.count("arrived"))
check("a deposit mined from keeps its amount, density and rigs",
      {k: c.get(k) for k in before_c} == before_c, {k: c.get(k) for k in before_c})

print("== mining a deposit that was asked about ==")
app.visits.add(str(d["id"]), 1.0)
answers.clear()
at(app, 190.0)
refine(app, 190.0, 3)
check("its tonnes close the question and take it off the list, once",
      answers == [str(d["id"])] and str(d["id"]) not in app.visits.ids(), (answers, app.visits.ids()))
check("and nothing was written to it", d.get("amount") == "High" and d.get("density") == "High" and d.get("rigs") == "4"
      and not d.get("checked_at"), d)
lines = left_lines(app)
at(app, 3000.0, in_srv=False)
at(app, 190.0)
at(app, 3000.0, in_srv=False)
check("leaving it after that is not 'left without an answer'", left_lines(app) == lines, app.lines)
check("no more questions this visit", asks == [str(d["id"])], asks)

print("== leaving the body, and coming back ==")
asks.clear()
app._leaves = 1
app._left_at = time.time() + 5      # the game said so after the last tonne
at(app, 3000.0, in_srv=False)
for metres in (0.0, 10.0, 100.0, 190.0):
    at(app, metres)
check("back from another body: asked once more at most for each, never for a rig",
      len(asks) == len(set(asks)) and not ({str(a["id"]), str(b["id"])} & set(asks)), asks)
check("a deposit not worked since is asked again", str(d["id"]) in asks or str(c["id"]) in asks, asks)
for _loop in range(2):
    at(app, 3000.0, in_srv=False)
    for metres in (0.0, 10.0, 100.0, 190.0):
        at(app, metres)
check("and then not again", len(asks) == len(set(asks)), asks)

print("== a new start of the app in the middle of a session ==")
# The visit is kept in memory, so a new start forgets it. A deposit mined
# from since the game last said you left a body is still being worked: the
# time of its last tonne says so, with nothing kept anywhere new.
NOW = time.time()
check("mined a minute ago, never left: this visit",
      RC.mined_this_visit({"mined_at": SV.utc_now()}, None, NOW))
check("mined, then left the body: not this visit",
      not RC.mined_this_visit({"mined_at": SV.utc_now()}, NOW + 5, NOW + 10))
check("left the body, came back and mined: this visit",
      RC.mined_this_visit({"mined_at": SV.utc_now()}, NOW - 600, NOW))
check("mined yesterday, nothing to say you left: not this visit",
      not RC.mined_this_visit({"mined_at": "2026-11-27T10:00:00Z"}, None, NOW))
check("never mined: not this visit", not RC.mined_this_visit({"mined_at": ""}, None, NOW)
      and not RC.mined_this_visit({}, None, NOW) and not RC.mined_this_visit(None, None, NOW))
check("a time that is not one says nothing", not RC.mined_this_visit({"mined_at": "soon"}, None, NOW))

before = new_app()                        # the app as it was: a tonne off C
before.store = app.store
before._rigs_here = lambda: []
refine(before, 100.0)
restarted = new_app()
restarted.store = app.store
restarted._rigs_here = lambda: []
restart_asks = []
real_restart = restarted.ask_still_there
restarted.ask_still_there = lambda row: (real_restart(row) and restart_asks.append(str(row["id"]))) or False
for _loop in range(2):
    at(restarted, 100.0)
    at(restarted, 3000.0, in_srv=False)
check("after a new start, a deposit mined from on this visit is not asked about",
      str(c["id"]) not in restart_asks, restart_asks)
check("nor said to be left without an answer", left_lines(restarted) == 0, restarted.lines)
check("nor put on the list for the next start", str(c["id"]) not in restarted.visits.ids(), restarted.visits.ids())
restarted._leaves, restarted._left_at = 1, time.time() + 5
at(restarted, 3000.0, in_srv=False)
at(restarted, 100.0)
check("once the game says you left the body, it is asked about again",
      restart_asks == [str(c["id"])], restart_asks)

print("== the journal says when you left ==")
import journal as J      # noqa: E402
src = open(os.path.join(REPO, "journal.py"), encoding="utf-8").read()
check("the reader keeps the time of the last leaving", "self.left_body_at = None" in src)
for name in ("LeaveBody", "SupercruiseEntry", "FSDJump", "CarrierJump"):
    check("%s is a leaving" % name, name in J.LEAVES_BODY, J.LEAVES_BODY)
for name in ("Liftoff", "Touchdown", "DockSRV", "LaunchSRV", "Embark", "Disembark", "Shutdown", "LoadGame"):
    check("%s is not" % name, name not in J.LEAVES_BODY)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
