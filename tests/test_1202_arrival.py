"""1.202: driving back onto a deposit does not say the arrival and the value line again.

From play, 2 December:

    18:35:18   Still there? Update, or deposit depleted.
    18:35:18   You're on it.
    18:35:18   Oh, get this one, Commander. It's worth a lot. Top five on the map...
    18:35:42   Two's down.
    18:36:18   Three's down.
    18:38:46   That's the spot.
    18:38:46   Oh, get this one, Commander. It's worth a lot. Top five on the map...

Three lines in one second on arriving, and two of them again on the same deposit
with his rigs on it. Now arriving says one line at most (the question if it is
due, else the value line, else how much is left, else the arrival line); each is
said once for a deposit in a visit to the body, never for a deposit with a rig on
it or mined from this visit, and a new start of the app in the middle of the
visit does not say them again.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_arrival.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-arrival-")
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
    # 1.204: the question is asked only when switched on; these check it asked.
    app.settings["ask_still_there"] = True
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


PRICES = {"Platinum": 250000, "Osmium": 200000, "Rhodplumsite": 180000, "Iridium": 150000,
          "Samarium": 120000, "Water": 100}
ARRIVAL = {"arrived", "value_best", "value_top", "still_there", "nearly_out", "plenty_left"}


def said(app):
    return [line for line in app.heard if line in ARRIVAL]


def new_one():
    app = new_app()
    app.mine_price = lambda name: (PRICES.get(name, 0), "at Hub")
    app.rigs_at = {"system": "Ega", "body": "Ega 1", "rigs": []}
    app._rigs_here = lambda: list(app.rigs_at["rigs"])
    return app


def deposit(app, commodity, metres, **kw):
    return app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity=commodity,
                                 rigs="4", density="High", amount="High",
                                 lat="%.6f" % (10.0 + metres * M), lon="20.000000",
                                 recorded=kw.pop("recorded", "2026-10-03T10:00:00Z"), **kw)


def rig_down(app, metres, commodity):
    app.rigs_at["rigs"].append({"n": len(app.rigs_at["rigs"]) + 1, "lat": 10.0 + metres * M, "lon": 20.0,
                                "at": 1.0, "commodity": commodity})


print("== his log: the question alone, then nothing with his rigs on it ==")
app = new_one()
a = deposit(app, "Iridium", 0.0)
at(app, 3000.0, in_srv=False)
at(app, 0.0)                                   # 18:35:18
check("18:35:18 arriving: the question alone", said(app) == ["still_there"], app.heard)
rig_down(app, 1.0, "Iridium")                  # 18:35:42, 18:36:18: two and three down
rig_down(app, 3.0, "Iridium")
app.heard.clear()
at(app, 3000.0, in_srv=False)
at(app, 0.0)                                   # 18:38:46
check("18:38:46 back on it with his rigs on it: nothing", said(app) == [], app.heard)
at(app, 200.0)
at(app, 0.0)
check("round again: still nothing", said(app) == [], app.heard)

print("== a deposit that earns a value line, no question due ==")
app = new_one()
b = deposit(app, "Iridium", 0.0, checked_at=SV.utc_now())     # answered a minute ago: no question
at(app, 3000.0, in_srv=False)
at(app, 0.0)
check("one line: the value line, not the arrival as well", said(app) in (["value_top"], ["value_best"]), app.heard)

print("== a deposit that earns nothing: the arrival line ==")
app = new_one()
w = deposit(app, "Water", 0.0, checked_at=SV.utc_now())
at(app, 0.0)
check("the arrival line alone", said(app) == ["arrived"], app.heard)

print("== not again for the same deposit in the same visit ==")
app = new_one()
b = deposit(app, "Iridium", 0.0, checked_at=SV.utc_now())
w = deposit(app, "Water", 500.0, checked_at=SV.utc_now())
at(app, 0.0)
first = said(app)
for _loop in range(3):
    at(app, 3000.0, in_srv=False)
    at(app, 0.0)
    at(app, 500.0)
    at(app, 0.0)
check("driving off and back says nothing more of the first", said(app).count(first[0]) == 1, app.heard)
check("the other one said its own line once", said(app).count("arrived") == 1, app.heard)

print("== once the game says he left the body, it is a new visit ==")
app._leaves = 1
app._left_at = time.time() + 5
at(app, 3000.0, in_srv=False)
at(app, 0.0)
check("back from another body: said again", said(app).count(first[0]) == 2, app.heard)

print("== mined from this visit: none of the lines ==")
app = new_one()
m = deposit(app, "Iridium", 0.0, checked_at=SV.utc_now())
refine(app, 0.0)
app.heard.clear()
at(app, 0.0)
check("nothing for a deposit mined from", said(app) == [], app.heard)

print("== a second record of the same spot has the rig on it ==")
app = new_one()
x = deposit(app, "Iridium", 0.0)
y = deposit(app, "Iridium", 8.0, checked_at=SV.utc_now())    # one spot: 8 m
rig_down(app, 0.0, "Iridium")
at(app, 8.0)
check("arriving on the twin of a deposit with a rig on it: nothing", said(app) == [], app.heard)

print("== a new start of the app in the middle of the visit ==")
app = new_one()
b = deposit(app, "Iridium", 0.0, checked_at=SV.utc_now())
at(app, 0.0)
before = said(app)
check("said once", len(before) == 1, app.heard)
restarted = new_one()
restarted.store = app.store
restarted.settings = app.settings                # kept between starts
restarted.heard.clear()
for _loop in range(2):
    at(restarted, 3000.0, in_srv=False)
    at(restarted, 0.0)
check("after the new start, not said again", said(restarted) == [], restarted.heard)
restarted._leaves, restarted._left_at = 1, time.time() + 5
at(restarted, 3000.0, in_srv=False)
at(restarted, 0.0)
check("after leaving the body, it is said", len(said(restarted)) == 1, restarted.heard)

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
