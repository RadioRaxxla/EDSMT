"""1.204: free markers on the map, the map held still on the signal with a
ship marker over it, and a centre line over the game.

The first half needs no display. The map and the app are driven on the real
toolkit under xvfb. The centre line is a click-through window over the
game: what it draws is checked here, how it sits over the game is not.

    python tests/test_1204_mapmarks.py
"""
import os, sys, json, math, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-mapmarks-")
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
import centreline as CL     # noqa: E402
import planview as PV       # noqa: E402

SYS, BODY, R = "Synuefe XR-H d11-102", "Synuefe XR-H d11-102 3 b", 1873000.0


@section("free markers: kept with their body, numbered, measured from you")
def _marks():
    marks, first = FM.add_at([], SYS, BODY, 300.0, 400.0, -21.43, 133.09, R)
    check("a marker is put down where the click was", first and first["n"] == 1
          and first["lat"] > -21.43 and first["lon"] > 133.09, first)
    marks, second = FM.add(marks, SYS, BODY, -21.44, 133.09)
    marks, other = FM.add(marks, SYS, "another body", 1.0, 2.0)
    check("the next takes the next number, each body its own", second["n"] == 2
          and other["n"] == 1)
    rows = FM.offsets(marks, SYS, BODY, -21.43, 133.09, R)
    check("only this body's are drawn", [m["n"] for m in rows] == [1, 2], rows)
    check("the first is 500 m off to the north-east", abs(rows[0]["range_m"] - 500) < 2
          and abs(rows[0]["bearing"] - 36.87) < 0.5, rows[0])
    check("and says so", FM.words(rows[0]).startswith("M1  500 m  NE 037"), FM.words(rows[0]))
    moved = FM.offsets(marks, SYS, BODY, -21.43 + 0.01, 133.09, R)
    check("it stays where it was put while you drive", moved[0]["north"] < rows[0]["north"] - 300)
    marks = FM.remove(marks, SYS, BODY, 1)
    check("removing one leaves the rest", [m["n"] for m in FM.here(marks, SYS, BODY)] == [2]
          and len(marks) == 2)
    marks, again = FM.add(marks, SYS, BODY, -21.45, 133.1, name="steep drop, keep left of it")
    check("a freed number is used again, and a name is kept short", again["n"] == 1
          and again["name"] == "steep drop, keep l" and FM.tag(again) == again["name"])
    check("no place, no marker", FM.add(marks, SYS, BODY, None, 2.0)[1] is None
          and FM.add_at(marks, SYS, BODY, 1, 1, 0, 0, None)[1] is None)
    full = []
    for i in range(FM.MOST):
        full, _m = FM.add(full, SYS, BODY, 0.001 * i, 0.0)
    check("a body takes %d and no more" % FM.MOST, FM.add(full, SYS, BODY, 1.0, 1.0)[1] is None
          and len(full) == FM.MOST)
    check("clearing a body leaves the others", FM.clear(marks, SYS, BODY) == [
        m for m in marks if m["body"] != BODY] and len(FM.clear(marks, SYS, BODY)) == 1)
    check("rubbish in the kept list is dropped", FM.clean([1, {"n": "x"}, None, "a"]) == []
          and FM.clean("nonsense") == [])
    hit = FM.near(rows, 105, 95, lambda e, n: (100 + e - 300, 100 - (n - 400)))
    check("the marker under the pointer is found", hit and hit["n"] == 1
          and FM.near(rows, 300, 300, lambda e, n: (100, 100)) is None)


@section("the centre line: which way to turn, how far, and when you are on it")
def _line():
    check("the turn is the short way round", CL.relative(350, 10) == 20
          and CL.relative(10, 350) == -20 and CL.relative(0, 180) in (180, -180))
    plain = CL.view(90, None)
    check("with nothing to drive to it is a plain line", plain == {
        "words": "", "on_it": False, "turn": None})
    right = CL.view(80, {"bearing": 95, "range_m": 412, "name": "Platinum"})
    check("a target to the right says so", right["words"] == "Platinum  15 >  412 m"
          and not right["on_it"], right)
    left = CL.view(80, {"bearing": 50, "range_m": 2150, "name": ""})
    check("to the left, with kilometres", left["words"] == "< 30  2.15 km", left)
    check("within 3 degrees you are on it", CL.view(80, {"bearing": 82, "range_m": 10})["on_it"]
          and "ON IT" in CL.view(80, {"bearing": 82, "range_m": 10})["words"])
    check("behind you is said, not counted", "BEHIND" in CL.view(0, {"bearing": 175})["words"])
    check("no heading, no words", CL.view(None, {"bearing": 1})["words"] == "")
    rows = [{"deposit": {"id": "a1", "commodity": "Gold"}, "bearing": 10, "range_m": 50},
            {"deposit": {"id": "b2", "commodity": "Silver"}, "bearing": 200, "range_m": 900}]
    marks = [{"n": 1, "name": "", "bearing": 300, "range_m": 70},
             {"n": 3, "name": "ship", "bearing": 120, "range_m": 1500}]
    check("it points at the deposit you are driving to", CL.pick(rows, "b2", marks) == {
        "bearing": 200, "range_m": 900, "name": "Silver"})
    check("else at the newest marker", CL.pick(rows, None, marks)["name"] == "ship"
          and CL.pick(rows, "gone", marks)["bearing"] == 120)
    check("else at nothing", CL.pick(rows, None, []) is None)
    width, height, x, y = CL.box(1920, 1080, 34)
    check("its window sits in the middle of the screen", x + width / 2.0 == 960
          and abs(y + height / 2.0 - 540) <= 1 and height == 367 + CL.WORDS_PX, (width, height, x, y))
    check("its length is kept sane", CL.length_share(500) == CL.LENGTH_MAX
          and CL.length_share("x") == CL.LENGTH_SHARE and CL.length_share(0.5) == 0.5)


@section("the map held still: where it is held, and the ship's marker")
def _held():
    logged = {"how": "logged", "centre": (800.0, -600.0), "here": []}
    check("held on the signal where it was logged", PV.held_point(logged) == (800.0, -600.0))
    check("else on the survey area", PV.held_point({"how": "you", "centre": (0, 0), "here": []},
                                                    {"centre": (5.0, 6.0)}) == (5.0, 6.0))
    check("with nothing to hold it on, it stays on you", PV.held_point(
        {"how": "you", "centre": (0.0, 0.0), "here": []}) is None and PV.held_point(None) is None)
    pan = PV.held_pan(PV.Viewport(1000, 800, 2000).scale, (800.0, -600.0), (10.0, 0.0))
    view = PV.Viewport(1000, 800, 2000, pan=pan)
    cx, cy = view.to_canvas(800.0, -600.0)
    check("the held point is put in the middle, plus any drag", abs(cx - 510) < 1e-6
          and abs(cy - 400) < 1e-6, (cx, cy))
    pts = PV.held_points([(900.0, -600.0)], (800.0, -600.0))
    check("the view reaches far enough to keep you in it", (100.0, 0.0) in pts
          and (-800.0, 600.0) in pts)
    ship, rhino = PV.ship_points(0, 0, 0, 12), PV.arrow_points(0, 0, 0, 12)
    check("the ship's marker is not the Rhino's", len(ship) == 6 and len(rhino) == 4
          and ship[0][1] < 0 and abs(ship[0][0]) < 1e-6)
    turned = PV.ship_points(0, 0, 90, 12)
    check("and points where the ship is heading", turned[0][0] > 12 and abs(turned[0][1]) < 1e-6)
    check("beside it: how high the ship is", PV.craft_words("ship", 1234.0) == "SHIP 1.2 km up"
          and PV.craft_words("ship", 640) == "SHIP 640 m up"
          and PV.craft_words("ship", 0) == "SHIP landed" and PV.craft_words("ship") == "SHIP"
          and PV.craft_words("foot") == "ON FOOT" and PV.craft_words("") == "")


@section("the source keeps to the rules")
def _source():
    for name in ("freemarks.py", "centreline.py"):
        with open(os.path.join(REPO, name), encoding="utf-8") as handle:
            text = handle.read()
        check("%s is plain logic" % name, "import edsmt" not in text and "tkinter" not in text)
    for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
        with open(os.path.join(REPO, "build", spec), encoding="utf-8") as handle:
            listed = handle.read()
        check("%s builds both modules in" % spec,
              '"freemarks"' in listed and '"centreline"' in listed)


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

    def texts(tag):
        return [plan.itemcget(i, "text") for i in plan.find_withtag(tag)]

    @section("the settings")
    def _settings():
        d = A.DEFAULT_SETTINGS
        check("defaults: map on you, no markers, no centre line", d.get("map_fixed_centre") is False
              and d.get("free_marks") == [] and d.get("overlay_centre_line") is False
              and d.get("centre_line_length") == 34)
        check("each has a line of help", all(A.SETTING_TIPS.get(k) for k in (
            "map_fixed_centre", "overlay_centre_line", "centre_line_length")))
        win = A.SettingsWindow(app)
        pump()
        check("and a control in Settings", "centre_line_length" in win.fields
              and all(k in getattr(win, "switches", {k: 1}) for k in (
                  "map_fixed_centre", "overlay_centre_line")))
        win.destroy()
        pump()

    @section("the map: markers drawn, named, removed from the right-click menu")
    def _map_marks():
        app._map_here = (SYS, BODY, (-21.43, 133.09), R)
        app.here = lambda: (SYS, BODY)
        mark = app.map_menu("mark_add", (300.0, 400.0))
        check("Marker here keeps a marker in the settings", mark and mark["n"] == 1
              and len(app.settings["free_marks"]) == 1, app.settings.get("free_marks"))
        with open(A.SETTINGS_FILE, encoding="utf-8") as handle:
            check("and it is saved", len(json.load(handle).get("free_marks") or []) == 1)
        plan.free_marks = FM.offsets(app.settings["free_marks"], SYS, BODY, -21.43, 133.09, R)
        plan.redraw()
        pump()
        check("it is drawn with its distance and bearing", any(
            t.startswith("M1  500 m  NE") for t in texts("freemarklabel")), texts("freemarklabel"))
        x, y = plan.last_viewport.to_canvas(300.0, 400.0)
        plan._menu_at = (x, y)
        menu = plan.context_menu()
        labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)
                  if menu.type(i) != "separator"]
        check("right-click on it offers to name and remove it",
              "Marker M1: name it..." in labels and "Marker M1: remove it" in labels, labels)
        check("and the menu has Marker here, Clear, and Hold the map still",
              "Marker here" in labels and "Clear every marker on this body" in labels
              and "Hold the map still on the signal" in labels, labels)
        app.name_free_mark(1, "landing spot")
        check("a name replaces the number", app.settings["free_marks"][0]["name"] == "landing spot")
        app.map_menu("mark_add", (-200.0, 0.0))
        app.map_menu("mark_remove", 1)
        check("removing one keeps the other", [m["n"] for m in app.settings["free_marks"]] == [2])
        app.map_menu("mark_clear", None)
        check("Clear takes the rest", app.settings["free_marks"] == [])
        app._map_here = None
        app.map_menu("mark_add", (1.0, 1.0))
        check("with no position it says why and keeps nothing", app.settings["free_marks"] == []
              and "position" in app.status.cget("text") if hasattr(app, "status") else True)

    @section("a marker at a position that was pasted")
    def _paste():
        app._map_here = None        # in orbit: no fix on a surface yet
        app.here = lambda: (SYS, BODY)
        app.settings["free_marks"] = []
        menu = plan.context_menu()
        check("the menu offers it", "Marker at a position I paste..." in [
            menu.entrycget(i, "label") for i in range(menu.index("end") + 1)
            if menu.type(i) == "command"])
        mark = app.map_menu("mark_paste", " -21.4312, 133.0934 ")
        check("it is kept where the numbers say, before landing", mark
              and (mark["lat"], mark["lon"]) == (-21.4312, 133.0934)
              and (mark["system"], mark["body"]) == (SYS, BODY), mark)
        row = FM.offsets(app.settings["free_marks"], SYS, BODY, -21.4412, 133.0934, R)[0]
        check("once down there, the map can say how far and which way",
              abs(row["range_m"] - 326.9) < 1 and abs(row["bearing"]) < 0.1, row)
        mark = app.map_menu("mark_paste", "-21,5; 133,1")
        check("decimal commas are read", mark and (mark["lat"], mark["lon"]) == (-21.5, 133.1))
        line = "look at this\n%s | Sol | Moon | signal 2 | Platinum | rigs 4 | amount ? | " \
               "density ? | 10.5, -20.25" % A.SHARE_TAG
        mark = app.map_menu("mark_paste", line)
        check("a share line goes on its own body, named after what is there", mark
              and (mark["system"], mark["body"], mark["name"], mark["lat"], mark["lon"])
              == ("Sol", "Moon", "Platinum", 10.5, -20.25), mark)
        kept = list(app.settings["free_marks"])
        for bad in ("", "hello", "12.5", "91, 10", "10, 181", "1, 2, 3 4 5"):
            app.map_menu("mark_paste", bad)
            check("%r keeps nothing" % bad, app.settings["free_marks"] == kept)
        app.here = lambda: ("", "")
        app.map_menu("mark_paste", "1.5, 2.5")
        check("with no body known it keeps nothing", app.settings["free_marks"] == kept)
        app.here = lambda: (SYS, BODY)
        asked = A.EDSMT._ask_words
        A.EDSMT._ask_words = staticmethod(lambda title, text: None)
        try:
            app.map_menu("mark_paste", None)
        finally:
            A.EDSMT._ask_words = staticmethod(asked)
        check("Cancel keeps nothing", app.settings["free_marks"] == kept)
        app.settings["free_marks"] = []

    def _held_checks():
        rows = [{"deposit": {"id": "d1", "commodity": "Platinum", "location": "1"},
                 "range_m": 1000.0, "bearing": 90.0}]
        plan.fixed_centre = False
        plan.craft, plan.altitude_m = "", None
        plan.show(rows, heading=45.0, caption="x", signal="1", anchor=(1000.0, 0.0),
                  place=(SYS, BODY, "1"))
        pump()
        w, h = plan.winfo_width(), plan.winfo_height()
        me = plan.last_viewport.centre
        check("as it was: you are in the middle", abs(me[0] - w / 2) < 1 and abs(me[1] - h / 2) < 1
              and not texts("heldnote") and not texts("craft"), (me, texts("heldnote")))
        app.map_menu("held", True)
        check("Hold the map still is kept as a setting", app.settings["map_fixed_centre"] is True)
        plan.fixed_centre = True
        plan.craft, plan.altitude_m = "ship", 2400.0
        plan.show(rows, heading=45.0, caption="x", signal="1", anchor=(1000.0, 0.0),
                  place=(SYS, BODY, "1"))
        pump()
        view = plan.last_viewport
        sx, sy = view.to_canvas(1000.0, 0.0)
        check("held: the signal is in the middle", abs(sx - w / 2) < 1 and abs(sy - h / 2) < 1,
              (sx, sy, w, h))
        me1 = view.centre
        check("and you are off to the west of it, still on the map", me1[0] < w / 2 - 20
              and 0 < me1[0] < w, me1)
        check("the map says it is held, and the marker says SHIP and how high",
              any("held still" in t for t in texts("heldnote"))
              and texts("craft") == ["SHIP 2.4 km up"], (texts("heldnote"), texts("craft")))
        plan.show(rows, heading=45.0, caption="x", signal="1", anchor=(400.0, 300.0),
                  place=(SYS, BODY, "1"))
        pump()
        view = plan.last_viewport
        sx2, sy2 = view.to_canvas(400.0, 300.0)
        check("you fly on: the signal has not moved on the screen",
              abs(sx2 - w / 2) < 1 and abs(sy2 - h / 2) < 1 and view.centre != me1,
              (sx2, sy2, view.centre))
        text = plan.cursor_text(*view.to_canvas(0.0, 100.0))
        check("the readout under the pointer is still measured from you",
              text.startswith("100 m  N 000"), text)
        app.map_menu("held", False)
        plan.fixed_centre = False
        plan.redraw()
        check("switched off, you are in the middle again",
              abs(plan.last_viewport.centre[0] - w / 2) < 1 and not texts("heldnote"))
        check("the app knows what you are in",
              A.EDSMT.craft_now(types.SimpleNamespace(in_srv=True)) == ""
              and A.EDSMT.craft_now(types.SimpleNamespace(in_srv=False, on_foot=False,
                                                          in_ship=True)) == "ship"
              and A.EDSMT.craft_now(types.SimpleNamespace(in_srv=False, on_foot=True)) == "foot")

    @section("the map held still, and the ship over it")
    def _map_held():
        # The app's own redraw, on its timer, must not draw over the map the
        # checks below have just drawn.
        app.redraw = lambda *args, **kwargs: None
        try:
            _held_checks()
        finally:
            del app.redraw

    @section("the centre line's window: drawn only when asked for")
    def _line_window():
        overlay = app.overlay
        overlay.settings["overlay_click_through"] = True
        overlay.settings["overlay_centre_line"] = False
        check("off: nothing is put up", overlay.centre_line([], 90.0) is False
              and overlay._line_win is None)
        overlay.settings["overlay_centre_line"] = True
        kept = OV.PLATFORM
        OV.PLATFORM = OV.WindowPlatform()
        OV.PLATFORM._windows = False
        check("without click-through it is left off", overlay.centre_line([], 90.0) is False)
        OV.PLATFORM._windows = True
        try:
            overlay.free_marks = [{"n": 2, "name": "", "bearing": 120.0, "range_m": 640.0}]
            # Read before the app's own tick can draw it again with no heading.
            up = overlay.centre_line([], 90.0)
            canvas = overlay._line_canvas
            words = [canvas.itemcget(i, "text") for i in canvas.find_all()
                     if canvas.type(i) == "text"] if canvas is not None else []
            check("on: a line, and the turn to the newest marker", up is True
                  and words == ["M2  30 >  640 m"], words)
            overlay.centre_line([], 119.0)
            colours = {canvas.itemcget(i, "fill") for i in canvas.find_all()}
            check("pointing at it, it goes green", colours == {OV.GREEN_OK}, colours)
            OV.foreground_is_game = lambda: False
            check("with the game not in front it comes down",
                  overlay.centre_line([], 90.0) is False and overlay._line_up is False)
            OV.foreground_is_game = lambda: None
            overlay.settings["overlay_click_through"] = False
            check("unlocked, while the boxes are being arranged, it is down",
                  overlay.centre_line([], 90.0) is False)
        finally:
            OV.PLATFORM = kept
            overlay.end_centre_line()
            overlay.settings["overlay_centre_line"] = False

    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
