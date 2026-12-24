"""1.202: "Still there?" is for coming back to a site, not for working it.

From play, 25 November: "the still there should only happen if the person
leaves the site and comes back". It was asked every time the Rhino drove
within 100 m of a deposit - and a site is worked by driving round its
deposits, out to the rigs and back to the ship, for hours. Each time away was
also a line saying the deposit had been left without an answer.

Now a deposit asked about, marked, updated or answered on this visit is not
asked about again until you have left the site: on another body, in another
system, or the game says you have left the planet. Never by distance -
the ship may be parked 3 km from the rigs. Docking the Rhino is not leaving,
nor is logging out and back in where you stand.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_stay.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-stay1202-")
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
A_ROW = {"id": "a", "system": "Ega", "body": "Ega 1", "lat": "10.000000", "lon": "20.000000"}

print("== a visit to a site ==")
stay = RC.Stay()
check("nothing dealt with at first", not stay.has("a"))
stay.note(A_ROW)
check("a deposit dealt with is remembered", stay.has("a"))
check("standing on it: still this visit", stay.moved("Ega", "Ega 1") == 0 and stay.has("a"))
check("150 m off, at the next deposit: still this visit",
      stay.moved("Ega", "Ega 1") == 0 and stay.has("a"))
check("1.5 km off, at the ship: still this visit",
      stay.moved("Ega", "Ega 1") == 0 and stay.has("a"))
check("no position (logged out, or the game has not said): still this visit",
      stay.moved("Ega", "Ega 1") == 0 and stay.moved("", "") == 0 and stay.has("a"))
check("3 km off, at a ship parked there: still this visit (not by distance)",
      stay.moved("Ega", "Ega 1") == 0 and stay.has("a"))
check("the game says you left a body (the count goes up): left",
      stay.moved("Ega", "Ega 1", exits=4) == 0 and stay.moved("Ega", "Ega 1", exits=5) == 1 and not stay.has("a"))
stay.note(A_ROW)
check("another body in the system: left", stay.moved("Ega", "Ega 2") == 1 and not stay.has("a"))
stay.note(A_ROW)
check("another system, with or without a position: left", stay.moved("Sol", "") == 1 and not stay.has("a"))
stay.note(A_ROW)
check("the same names in another case are the same place", stay.moved("EGA", "ega 1") == 0)
stay.note({"id": "", "system": "Ega", "body": "Ega 1"})
stay.note(None)
check("a row with no id is not kept", sorted(stay.ids()) == ["a"], stay.ids())
check("a row with no position leaves only by body or system",
      (stay.note({"id": "b", "system": "Ega", "body": "Ega 1"}) or True)
      and stay.moved("Ega", "Ega 1") == 0 and stay.has("b") and stay.has("a")
      and stay.moved("Ega", "Ega 2") == 2 and not stay.has("b") and not stay.has("a"))

print("== in the app ==")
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


def at(app, lat, lon=20.0, in_srv=True, has_position=True):
    app.game = Thing(has_position=has_position, in_srv=in_srv, lat=lat, lon=lon, radius_m=R,
                     detected_type="", detected_density="", cmdr="Tester", system="Ega", body="Ega 1",
                     body_leaves=app.__dict__.get("_leaves", 0),
                     body_temperature=lambda: None,
                     body_profile=lambda: {"planet_class": "", "gravity": "", "atmosphere": "", "volcanism": ""})
    app.follow_deposit(app.game)


def asked(app):
    return app.heard.count("still_there")


app = new_app()
old = app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity="Platinum", rigs="4",
                            density="High", amount="High", lat="10.000000", lon="20.000000",
                            recorded="2026-10-03T10:00:00Z")
at(app, 10.0)
check("coming to a deposit you marked weeks ago: asked", asked(app) == 1, app.heard)
# 1.202: arriving says one line at most; the question is the only one.
check("and the arrival is not said beside the question", app.heard.count("arrived") == 0, app.heard)
at(app, 10.0 + 150 * M)
left = sum(1 for line in app.lines if "without UPDATE" in line)
check("driving 150 m off without answering is one line", left == 1, app.lines)
at(app, 10.0)
check("back on it, the same visit: not asked again", asked(app) == 1, app.heard)
check("nor is the arrival said later", app.heard.count("arrived") == 0, app.heard)
check("it is still picked, so UPDATE and DEPOSIT DEPLETED act on it", app.selected and app.selected["id"] == old["id"])
at(app, 10.0 + 150 * M)
at(app, 10.0)
at(app, 10.0 + 150 * M)
check("round and round the site: asked once, and one line about leaving, all visit",
      asked(app) == 1 and sum(1 for line in app.lines if "without UPDATE" in line) == 1,
      (app.heard, [line for line in app.lines if "without UPDATE" in line]))
at(app, 10.0, in_srv=False)
at(app, 10.0)
check("the Rhino docked and out again on the same spot: not asked", asked(app) == 1, app.heard)
at(app, 10.0, has_position=False)
at(app, 10.0)
check("logged out and back in where you stand: not asked", asked(app) == 1, app.heard)
at(app, 10.0 + 3000 * M)
at(app, 10.0)
check("3 km away and back (the ship is parked there): the same visit, not asked", asked(app) == 1, app.heard)
app._leaves = 1
at(app, 10.0 + 3000 * M)
at(app, 10.0)
check("the game says you left the planet, and you come back: asked again", asked(app) == 2, app.heard)

print("-- a deposit marked on this visit --")
app = new_app()
at(app, 10.0)
for name, value in (("rigs", "4"), ("amount", "High"), ("density", "Medium")):
    app.fields[name].set(value)
app.mark_deposit()
check("marked", len(app.store.at("Ega", "Ega 1")) == 1, app.lines)
app.heard[:] = []
at(app, 10.0)
check("the next look at where you stand does not ask whether it is still there", asked(app) == 0, app.heard)
at(app, 10.0 + 150 * M)
at(app, 10.0)
check("nor does driving off and back", asked(app) == 0, app.heard)
check("and nothing says it was left without an answer",
      not any("without UPDATE" in line for line in app.lines), app.lines)

print("-- another commander's --")
app = new_app()
app.shared = {("ega", "ega 1"): {"at": time.time(), "rows": [
    {"id": "shared-9", "system": "Ega", "body": "Ega 1", "location": "1", "commodity": "Gold",
     "rigs": "2", "amount": "High", "density": "Low", "lat": "10.000000", "lon": "20.000000",
     "cmdr": "CMDR Ace", "shared": True, "when": "2026-10-01T00:00:00+00:00"}]}}
at(app, 10.0)
check("driving onto it asks once", asked(app) == 1, app.heard)
at(app, 10.0 + 150 * M)
at(app, 10.0)
check("and not again on this visit", asked(app) == 1, app.heard)
at(app, 10.0 + 3000 * M)
at(app, 10.0)
check("3 km away and back is not leaving", asked(app) == 1, app.heard)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
