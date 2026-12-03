"""1.202: "One of ours nearby hasn't been looked at in a while. Shall we?" is not said while he works.

From play, 2 December: it was said the moment the app started (18:32:44), and
again at 18:37:50 after he had placed rigs 1, 2 and 3 on the body. Now it is
never said: in the first two minutes after the app starts; while any rig of his
is down on the body; while a Rhino session in which he has mined on the body is
running; about a deposit he is on, has a rig on or has mined from this visit; and
at most once in a visit to a body (recheck.Stay), which survives a new start of
the app and ends when the game says he left the body.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_duecheck.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-duecheck-")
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



def refine(app, metres, tonnes=1):
    for _ in range(tonnes):
        app.credit_refined({"in_srv": True, "lat": 10.0 + metres * M, "lon": 20.0, "radius_m": R,
                            "commodity": "Iridium", "system": "Ega", "body": "Ega 1",
                            "when": "2026-11-28T10:00:00Z"})


def new_one(booted_ago=1000.0):
    app = new_app()
    app.rigs_at = {"system": "Ega", "body": "Ega 1", "rigs": []}
    app._rigs_here = lambda: list(app.rigs_at["rigs"])
    app._boot_at = time.time() - booted_ago
    app.earnings = Thing(rhino=None)
    return app


def old(app, commodity, metres):
    return app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity=commodity,
                                 rigs="4", density="High", amount="High",
                                 lat="%.6f" % (10.0 + metres * M), lon="20.000000",
                                 recorded="2026-10-03T10:00:00Z", checked_at="2026-10-04T10:00:00Z")


def due(app, minutes=0):
    app._due_looked = -1e9              # a minute has gone by
    return app.due_cue(now=time.time() + minutes * 60.0)


print("== the words are as recorded ==")
check("the line is as it was",
      "One of ours nearby hasn't been looked at in a while. Shall we?" in open(os.path.join(REPO, "voice.py"), encoding="utf-8").read())

print("== his log: at the start, then with rigs down ==")
app = new_one(booted_ago=5.0)
near = old(app, "Iridium", 600.0)
at(app, 0.0)
check("18:32:44, the moment the app starts: not said", due(app) == "" and "due_check" not in app.heard, app.heard)
app._boot_at = time.time() - 125.0
check("two minutes on, with nothing on the ground: said", due(app) == "due_check", app.heard)
app.heard.clear()
rig_deposit = old(app, "Iridium", 900.0)
app.rigs_at["rigs"].append({"n": 1, "lat": 10.0 + 1.0 * M, "lon": 20.0, "at": 1.0, "commodity": "Iridium"})
check("18:37:50, with rigs down on the body: not said", due(app, 3) == "" and "due_check" not in app.heard, app.heard)

print("== a rig down, whatever else ==")
app = new_one()
old(app, "Iridium", 600.0)
at(app, 0.0)
app.rigs_at["rigs"].append({"n": 1, "lat": 10.0, "lon": 20.0, "at": 1.0, "commodity": "Gold"})
check("one rig of his on the body: not said", due(app) == "", app.heard)
app.rigs_at["rigs"].clear()
check("with none: said", due(app) == "due_check", app.heard)

print("== a session in which he has mined on the body ==")
app = new_one()
old(app, "Iridium", 600.0)
at(app, 0.0)
app.earnings = Thing(rhino={"system": "Ega", "body": "Ega 1", "closed": "", "mined": "Iridium:12"})
check("running, mined here: not said", due(app) == "", app.heard)
app.earnings = Thing(rhino={"system": "Ega", "body": "Ega 2", "closed": "", "mined": "Iridium:12"})
check("a session that mined on another body does not stop it", due(app) == "due_check", app.heard)
app = new_one()
old(app, "Iridium", 600.0)
at(app, 0.0)
app.earnings = Thing(rhino={"system": "Ega", "body": "Ega 1", "closed": "", "mined": ""})
check("a session with nothing mined yet does not stop it", due(app) == "due_check", app.heard)

print("== never about a deposit he is on, has a rig on, or mined from this visit ==")
app = new_one()
here_dep = old(app, "Iridium", 0.0)
at(app, 0.0)
check("standing on the only one due: not said", due(app) == "", app.heard)
app = new_one()
rigged = old(app, "Iridium", 300.0)
at(app, 3000.0, in_srv=False)
app.rigs_at["rigs"].append({"n": 1, "lat": 10.0 + 300.0 * M, "lon": 20.0, "at": 1.0, "commodity": "Iridium"})
check("(a rig is down, so not said at all)", due(app) == "", app.heard)
app = new_one()
worked = old(app, "Iridium", 300.0)
at(app, 0.0)
refine(app, 300.0)
check("mined from this visit: not said", due(app) == "", app.heard)
other = old(app, "Gold", 700.0)
check("another due deposit, not in use: it is the one said", due(app) == "due_check", app.heard)

print("== once in a visit to a body ==")
app = new_one()
first = old(app, "Iridium", 600.0)
second = old(app, "Gold", 800.0)
at(app, 0.0)
check("said", due(app) == "due_check")
check("not a minute later", due(app, 1) == "")
check("nor ten minutes later, about the other one", due(app, 10) == "" and app.heard.count("due_check") == 1, app.heard)
app._leaves = 1
app._left_at = time.time() + 5
at(app, 0.0)
first["checked_at"] = SV.utc_now()      # (a deposit is only ever told of once: this one is checked now)
check("the game says he left the body: a new visit, said again, about the other one", due(app, 20) == "due_check", app.heard)

print("== a new start of the app in the middle of a visit ==")
app = new_one()
old(app, "Iridium", 600.0)
old(app, "Gold", 800.0)
at(app, 0.0)
due(app)
restarted = new_one()
restarted.store = app.store
restarted.settings = app.settings
at(restarted, 0.0)
check("not said again after a new start", due(restarted, 5) == "", restarted.heard)

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
