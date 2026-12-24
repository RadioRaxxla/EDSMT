"""1.204: the map that turns with you, ON SITE at your own markers, and ringed
bodies in Where to land.

The first half needs no display. The map is driven on the real toolkit.

    python tests/test_1204_headingup.py
"""
import os, sys, json, math, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-headingup-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def section(title):
    def wrap(fn):
        print("== " + title + " ==")
        try:
            fn()
        except Exception as exc:
            import traceback
            check(title + " (ran to the end)", False, "%s: %s" % (type(exc).__name__, exc))
            traceback.print_exc(limit=6)
        return fn
    return wrap


import freemarks as FM      # noqa: E402
import journal as J         # noqa: E402
import planview as PV       # noqa: E402
import survey as SV         # noqa: E402

SYS, BODY, R = "Synuefe XR-H d11-102", "Synuefe XR-H d11-102 3 b", 1873000.0


def close(a, b, slack=0.01):
    return all(abs(p - q) <= slack for p, q in zip(a, b))


@section("the transform turns, and turns back")
def _turn():
    flat = PV.Viewport(800, 600, 1000.0, pan=(12, -7))
    zero = PV.Viewport(800, 600, 1000.0, pan=(12, -7), turn=0.0)
    check("north up is as it always was", zero.to_canvas(300, 400) == flat.to_canvas(300, 400)
          and zero.edge_toward(300, 400) == flat.edge_toward(300, 400))
    for turn in (0, 37, 90, 180, 271.5, 359.9, -45, 720):
        view = PV.Viewport(800, 600, 1000.0, pan=(12, -7), turn=turn)
        cx, cy = view.centre
        angle = math.radians(turn)
        ahead = view.to_canvas(500 * math.sin(angle), 500 * math.cos(angle))
        check("facing %s, what is ahead is straight up" % turn,
              close(ahead, (cx, cy - 500 * view.scale)), ahead)
        right = view.to_canvas(500 * math.cos(angle), -500 * math.sin(angle))
        check("   what is to the right is right", close(right, (cx + 500 * view.scale, cy)), right)
        back = view.to_metres(*view.to_canvas(312.0, -845.0))
        check("   a click lands where the mark was drawn", close(back, (312.0, -845.0)), back)
        ex, ey = view.edge_toward(3000 * math.sin(angle), 3000 * math.cos(angle))
        check("   an arrow for something ahead is at the top", abs(ex - cx) < 0.01 and ey < cy)
    east = PV.Viewport(800, 600, 1000.0, turn=90)
    check("facing east, a bearing of 90 is drawn pointing up", east.on_view(90) == 0
          and east.on_view(0) == 270)


@section("where the N goes")
def _north():
    for turn in range(0, 360, 15):
        view = PV.Viewport(800, 600, 1000.0, turn=turn)
        x, y = PV.north_mark(view, 13)
        cx, cy = view.centre
        to = view.to_canvas(0, 100)
        cross = (x - cx) * (to[1] - cy) - (y - cy) * (to[0] - cx)
        same = (x - cx) * (to[0] - cx) + (y - cy) * (to[1] - cy)
        if not (12.9 <= x <= 787.1 and 12.9 <= y <= 587.1 and abs(cross) < 0.5 and same > 0):
            check("the N is on the north line and inside the map at %d" % turn, False, (x, y))
            break
    else:
        check("the N is on the north line and inside the map, whichever way you face", True)
    far = PV.Viewport(800, 600, 1000.0, pan=(5000, 0), turn=30)
    x, y = PV.north_mark(far, 13)
    check("dragged far off, it still stays on the map", 0 < x < 800 and 0 < y < 600, (x, y))


@section("ON SITE at a marker")
def _site():
    check("within 30 m it says so", FM.words({"n": 3, "range_m": 29.0, "bearing": 5}) == "M3  ON SITE")
    check("by its own name when it has one",
          FM.words({"n": 3, "name": "ship", "range_m": 0.0, "bearing": 5}) == "ship  ON SITE")
    check("past that, how far and which way",
          FM.words({"n": 3, "range_m": 31.0, "bearing": 47}) == "M3  31 m  NE 047 deg")
    check("a distance not known is not there", not FM.on_site({"n": 3}))


@section("ringed bodies in Where to land")
def _rings():
    scan = {"event": "Scan", "BodyName": BODY, "StarSystem": SYS, "Landable": True,
            "PlanetClass": "Rocky body", "SurfaceGravity": 1.5}
    ring = [{"Name": BODY + " A Ring", "RingClass": "eRingClass_Rocky"}]
    check("a planet with rings", J.scan_facts(dict(scan, Rings=ring))[1].get("ringed") is True)
    check("one without says nothing", not J.scan_facts(scan)[1].get("ringed"))
    star = {"event": "Scan", "BodyName": SYS, "StarType": "K", "Rings": ring}
    check("a star's belts are not rings", not (J.scan_facts(star)[1] or {}).get("ringed"))
    rows = SV.rank_bodies(SYS, [{"body": BODY, "landable": True, "planet_class": "Rocky body",
                               "ringed": True}])
    check("it reaches the row", rows and rows[0]["ringed"] is True, rows)
    check("and the kind of ground is still looked up by its own name",
          rows and rows[0]["ground"] == "Rocky body")


try:
    import tkinter
    tkinter.Tk().destroy()
    DISPLAY = True
except Exception as _exc:
    print("  SKIP  the map needs a display (%s). Run it under xvfb-run." % _exc)
    DISPLAY = False

if DISPLAY:
    import overlay as OV    # noqa: E402
    OV.foreground_is_game = lambda: None
    import edsmt as A       # noqa: E402
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
        json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
                   "tour_done": True, "journal_dir": TMP}, _f)
    app = A.EDSMT()
    app.geometry("1600x1000+0+0")
    app.updates.check = lambda *args, **kwargs: None
    app.speak = lambda *args, **kwargs: None

    def pump(times=4):
        settled(app, times)

    pump()
    plan = app.plan
    ROWS = [{"deposit": {"id": "d1", "commodity": "Platinum", "location": "1"},
             "range_m": 800.0, "bearing": 90.0},
            {"deposit": {"id": "d2", "commodity": "Gold", "location": "1"},
             "range_m": 300.0, "bearing": 0.0}]

    def show(heading, up, held=False):
        plan.heading_up, plan.fixed_centre = up, held
        plan.show(ROWS, heading=heading, caption="x", signal="1", anchor=(400.0, 0.0),
                  place=(SYS, BODY, "1"))
        pump()

    def spot(which):
        item = next(i for i in plan._plan["items"] if i["id"] == which)
        cx, cy = plan.last_viewport.centre
        return item["x"] - cx, item["y"] - cy

    def nose():
        pts = plan.coords(plan.find_withtag("me")[0])
        cx, cy = plan.last_viewport.centre
        return pts[0] - cx, pts[1] - cy

    @section("the switch")
    def _switch():
        check("it starts off", A.DEFAULT_SETTINGS.get("map_heading_up") is False)
        check("it has a line of help", bool(A.SETTING_TIPS.get("map_heading_up")))
        menu = plan.context_menu()
        check("the map's menu has it", "Turn the map with me" in [
            menu.entrycget(i, "label") for i in range(menu.index("end") + 1)
            if menu.type(i) == "checkbutton"])
        app.map_menu("held", True)
        app.map_menu("turned", True)
        check("picking it lets go of a map held still", app.settings["map_heading_up"] is True
              and app.settings["map_fixed_centre"] is False)
        app.map_menu("held", True)
        check("and the other way round", app.settings["map_heading_up"] is False
              and app.settings["map_fixed_centre"] is True)
        app.map_menu("held", False)

    @section("the map drawn")
    def _drawn():
        # The app draws its own state on a timer; here only the test draws.
        app.redraw = lambda *args, **kwargs: None
        show(90.0, False)
        x, y = spot("d1")
        check("off: east is to the right and you point at it", x > 50 and abs(y) < 1
              and nose()[0] > 5 and abs(nose()[1]) < 1, (x, y, nose()))
        check("off: the N is at the top", abs(plan.coords("north")[0]
                                              - plan.last_viewport.centre[0]) < 1)
        show(90.0, True)
        x, y = spot("d1")
        check("on, facing east: what is ahead is at the top", y < -50 and abs(x) < 1, (x, y))
        check("your marker points up", nose()[1] < -5 and abs(nose()[0]) < 1, nose())
        x, y = spot("d2")
        check("north is to the left, and so is the N", x < -20 and abs(y) < 1
              and plan.coords("north")[0] < 40, (x, y, plan.coords("north")))
        before = plan.picture_signature()
        plan.heading_up = False
        check("turning it off is seen as a change", plan.picture_signature() != before)
        show(90.0, True, held=True)
        x, y = nose()
        check("held still it does not turn", plan.last_viewport.turn == 0 and x > 5, (x, y))
        plan.fixed_centre = False

    @section("the Ground cell")
    def _cell():
        row = SV.rank_bodies(SYS, [{"body": BODY, "landable": True, "planet_class": "Rocky body",
                                  "gravity_g": 0.15, "ringed": True}])[0]
        cell = A.LandWindow._land_row(row)[A.LAND_HEADERS.index("Ground")][0]
        check("says ringed under the gravity", cell == "Rocky body\n0.15 g\nringed", repr(cell))
        row["ringed"] = False
        check("and nothing for one without", "ring" not in
              A.LandWindow._land_row(row)[A.LAND_HEADERS.index("Ground")][0])

    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
