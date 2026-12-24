"""1.204: the rig planner from a picture.

Open an overhead picture of a deposit, click the purple, click the Rhino's
two ends for the scale, mark ground to keep off, and every rig that fits is
laid out and numbered in driving order. A rig can be dragged and stays where
it is put; the plan goes out as a picture, a table, a page and a plan file,
and, with the Rhino's place known, as pins on the scope.

The first half needs no display. The window is driven on the real toolkit
under xvfb.

    python tests/test_1204_rigshot.py
"""
import os, sys, json, math, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rigshot-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")
os.makedirs(os.environ["EDSMT_DOCUMENTS_DIR"], exist_ok=True)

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


import riglayout as RL      # noqa: E402
import rigplan as RP        # noqa: E402
import rigshot as RS        # noqa: E402
import rigshotimage as RI   # noqa: E402
from PIL import Image, ImageDraw   # noqa: E402

GROUND, PURPLE, ROCK, RHINO = (112, 96, 80), (170, 60, 220), (40, 36, 34), (230, 230, 235)
BLOB = [(520, 260), (900, 200), (1330, 300), (1420, 560), (1250, 830), (820, 880),
        (500, 700), (430, 450)]
NOSE, TAIL = (700, 500), (700, 524)      # 24 dots of picture for the Rhino's length


def picture(rim_only=False, name="Screenshot_0042.png"):
    image = Image.new("RGB", (1920, 1080), GROUND)
    draw = ImageDraw.Draw(image)
    if rim_only:
        draw.line(BLOB + [BLOB[0]], fill=PURPLE, width=14)
    else:
        draw.polygon(BLOB, fill=PURPLE)
    for x, y, r in ((1000, 480, 60), (760, 700, 45)):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=ROCK)
    draw.line((NOSE, TAIL), fill=RHINO, width=8)
    path = os.path.join(TMP, name)
    image.save(path)
    return path, image


def squares(point, factor):
    return point[0] / factor - 0.5, point[1] / factor - 0.5


def apart(points):
    return min(math.hypot(a[0] - b[0], a[1] - b[1])
               for i, a in enumerate(points) for b in points[i + 1:])


@section("the layout: counts, keep-out areas, rigs held in place")
def _layout():
    box = [(0, 0), (300, 0), (300, 220), (0, 220)]
    plain = RL.counts(box, 78, 5, [])
    check("a 300 x 220 m box takes rigs up to its edge", plain["edge"]["count"] >= 12,
          plain["edge"]["count"])
    check("kept in from the edge is never more", 0 < plain["cautious"]["count"]
          <= plain["edge"]["count"], plain["cautious"]["count"])
    check("no two rigs are closer than the spacing", apart(plain["edge"]["points"]) >= 78 - 1e-6,
          apart(plain["edge"]["points"]))
    zone = RL.keep_circle(150, 110, 60)
    less = RL.counts(box, 78, 5, [zone])
    check("a keep-out area costs rigs", less["edge"]["count"] < plain["edge"]["count"],
          (less["edge"]["count"], plain["edge"]["count"]))
    check("and none is put in it", all(math.hypot(x - 150, y - 110) >= 60 - 1e-6
                                       for x, y in less["edge"]["points"]))
    wide = RL.counts(box, 150, 5, [])
    check("a wider spacing fits fewer", wide["edge"]["count"] < plain["edge"]["count"])
    ground = RL.Ground(box, [], 0.0)
    fixed = [(150.0, 110.0)]
    filled = RL.fill_around(ground, 78, fixed)
    check("a rig held in place is kept, and comes first", filled[0] == fixed[0], filled[:1])
    check("the rest are laid out round it", len(filled) >= 8 and apart(filled) >= 78 - 1e-6,
          (len(filled), apart(filled) if len(filled) > 1 else 0))
    check("clear_of says when a spot is too close",
          not RL.clear_of((150, 150), fixed, 78) and RL.clear_of((150, 190), fixed, 78))


state = {}


@section("the picture: the deposit is found from one click")
def _find():
    path, image = picture()
    session, small, factor = RI.session_for(image)
    state.update(path=path, image=image, session=session, factor=factor)
    check("the picture is read on a smaller grid", max(small.size) == RI.WORK_MOST
          and abs(factor - 1920 / 420.0) < 1e-6, (small.size, factor))
    check("a click on bare ground finds nothing", not session.find(*squares((60, 60), factor)))
    check("a click on the purple finds the deposit", session.find(*squares((1150, 600), factor)))
    truth = RP.area(BLOB) / factor ** 2
    got = RP.area(session.outline)
    check("its edge is the deposit's, rocks and all", abs(got - truth) / truth < 0.04,
          (got, truth))
    check("nothing can be planned before the scale is set", "nose" in session.missing(),
          session.missing())
    path2, rim = picture(rim_only=True, name="rim.png")
    other, _small, _f = RI.session_for(rim)
    check("a deposit that is only a rim is found from the ground inside it",
          other.find(*squares((1150, 600), factor))
          and abs(RP.area(other.outline) - truth) / truth < 0.06, RP.area(other.outline))
    check("and from a click on the rim itself", other.find(*squares(BLOB[0], factor))
          and abs(RP.area(other.outline) - truth) / truth < 0.06)
    shrunk = RP.area(session.outline)
    session.mask.paint(*squares((1150, 600), factor), 20, False)
    session.refresh()
    session.mask.paint(*squares((1150, 600), factor), 22, True)
    session.refresh()
    check("painting out and back in changes the deposit and puts it right",
          abs(RP.area(session.outline) - shrunk) / shrunk < 0.03)
    drawn = RS.Session(session.width, session.height)
    check("an edge drawn by hand is taken too",
          drawn.draw([squares(p, factor) for p in BLOB])
          and abs(RP.area(drawn.outline) - truth) / truth < 0.04)


@section("the scale comes from the Rhino's two ends")
def _scale():
    session, factor = state["session"], state["factor"]
    check("the same spot twice is refused", not session.rhino((5, 5), (5, 5)))
    check("nose and tail are taken", session.rhino(squares(NOSE, factor),
                                                   squares(TAIL, factor), 12.0))
    check("12 m over 24 dots is half a metre a dot",
          abs(session.scale * 1.0 / factor - 0.5) < 1e-6, session.scale)
    check("a length out of range is kept in range",
          RS.rhino_length(900) == RS.RHINO_LENGTH_MAX_M and RS.rhino_length("x") == RS.RHINO_LENGTH_M)
    fix = RS.Fix(session.nose, session.tail, session.scale, 10.0, 20.0, 90.0, 1000000.0)
    ahead = (session.nose[0], session.nose[1] - 100.0 / session.scale)
    east, north = fix.offset(*ahead)
    check("with the Rhino facing east, ahead of its nose is east", east > 99 and abs(north) < 8,
          (east, north))
    lat, lon = fix.position(*ahead)
    check("and that is a longitude further on, the latitude the same",
          lon > 20.0 and abs(lat - 10.0) < 0.001, (lat, lon))


@section("the plan: counted both ways, numbered in driving order")
def _plan():
    session, factor = state["session"], state["factor"]
    session.keep_out(*squares((1000, 480), factor), 70 / factor)
    session.keep_out(*squares((760, 700), factor), 55 / factor)
    counts = session.plan()
    state["counts"] = counts
    check("both counts are given", counts and counts["edge"] >= counts["cautious"] > 0, counts)
    metres = [(x * session.scale, y * session.scale) for x, y in session.points]
    check("every rig is the spacing from the next", apart(metres) >= 78 - 1e-6, apart(metres))
    check("none is in a keep-out area", all(
        math.hypot(x - zx, y - zy) >= r - 1e-6
        for x, y in session.points for zx, zy, r in session.zones))
    start = squares(((NOSE[0] + TAIL[0]) / 2, (NOSE[1] + TAIL[1]) / 2), factor)
    first = math.hypot(session.points[0][0] - start[0], session.points[0][1] - start[1])
    check("rig 1 is the one nearest the Rhino", all(
        first <= math.hypot(x - start[0], y - start[1]) + 1e-6 for x, y in session.points))
    session.cautious = True
    careful = session.plan()
    check("the careful plan lays out the careful count",
          careful["placed"] == careful["cautious"], careful)
    session.cautious = False
    session.plan()
    session.spacing = 150
    check("a wider spacing lays out fewer", session.plan()["placed"] < counts["placed"])
    session.spacing = 78
    session.plan()
    check("the plan in words gives both counts", any(
        "%d on the edge" % counts["edge"] in line for line in RS.summary(session)),
        RS.summary(session))


@section("a rig dragged somewhere stays there and the rest move round it")
def _move():
    session = state["session"]
    last = len(session.points) - 1
    why, went = session.move(last, 2, 2)
    check("it cannot be put off the deposit", not went and "off the deposit" in why, why)
    x, y = session.points[last]
    target = (x + 6.0 / session.scale, y)
    why, went = session.move(last, *target)
    check("it can be nudged along the deposit", went, why)
    held = [i for i in session.locked]
    check("it is held, and shown as placed by hand", len(held) == 1
          and session.rows()[held[0]][-1] == "yes", (held, session.rows()))
    spot = session.points[held[0]]
    check("it is where it was put", math.hypot(spot[0] - target[0], spot[1] - target[1]) < 1e-6)
    metres = [(a * session.scale, b * session.scale) for a, b in session.points]
    check("and the others keep their spacing from it", apart(metres) >= 78 - 1e-6, apart(metres))
    session.lock(held[0], False)
    session.plan()
    check("let go, nothing is held", not session.locked)


@section("where the picture was taken: the journal's line for it")
def _capture():
    line = json.dumps({"timestamp": "3312-12-21T20:15:02Z", "event": "Screenshot",
                       "Filename": "\\ED_Pictures\\Screenshot_0042.png", "Width": 1920,
                       "Height": 1080, "System": "Col 285 Sector AB-C d1-23",
                       "Body": "Col 285 Sector AB-C d1-23 4 a", "Latitude": -12.5,
                       "Longitude": 48.25, "Heading": 270, "Altitude": 0})
    other = json.dumps({"event": "Screenshot", "Filename": "\\ED_Pictures\\Other.bmp"})
    found = RS.capture_of([other, line, line[:40]], state["path"])
    check("the picture's own line is read", found and found["lat"] == -12.5
          and found["lon"] == 48.25 and found["heading"] == 270.0
          and found["body"].endswith("4 a"), found)
    check("a picture the journal does not name gives nothing",
          RS.capture_of([other], state["path"]) is None)
    folder = os.path.join(TMP, "journals")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "Journal.2026-12-21T200000.01.log"), "w",
              encoding="utf-8") as handle:
        handle.write(other + "\n" + line + "\n")
    state["journals"] = folder
    check("and it is found in the journal folder", RS.capture_in_folder(
        folder, state["path"]) == found)
    check("a folder that is not there gives nothing",
          RS.capture_in_folder(os.path.join(TMP, "nowhere"), "x.png") is None)


@section("the plan as pins, a table, a picture, a page and a plan file")
def _out():
    session, factor, image = state["session"], state["factor"], state["image"]
    check("without the Rhino's place there are no pins to give", session.record() is None)
    check("the table still gives metres from the Rhino", session.rows()[0][4] == ""
          and float(session.rows()[0][2]) != 0.0, session.rows()[0])
    session.where = {"system": "Col 285 Sector AB-C d1-23", "body": "Col 285 Sector AB-C d1-23 4 a",
                     "lat": -12.5, "lon": 48.25, "heading": 270.0, "radius_m": 1200000.0}
    record = session.record(now=1.0)
    check("with it, the first load of six becomes pins", record
          and [p["n"] for p in record["pins"]] == [1, 2, 3, 4, 5, 6]
          and record["fit"] == len(session.points) and record["spacing"] == 78, record)
    pins = [RP.to_local((-12.5, 48.25), (p["lat"], p["lon"]), 1200000.0)
            for p in record["pins"]]
    gaps = apart(pins)
    check("the pins are the spacing apart on the ground", 77.5 <= gaps, gaps)
    check("and all within a few hundred metres of the Rhino", all(
        abs(p["lat"] + 12.5) < 0.05 and abs(p["lon"] - 48.25) < 0.05 for p in record["pins"]))
    check("the table has a line a rig, with its place", len(session.rows()) == len(session.points)
          and session.rows()[0][4].startswith("-12.") and len(RS.CSV_HEADERS) == len(session.rows()[0]))
    check("rig 7 is in the second load", len(session.points) < 7 or session.rows()[6][1] == "2")
    drawn = RI.draw_plan(image, session, factor)
    check("the picture keeps its size and gains the plan in words underneath",
          drawn.size[0] == 1920 and drawn.size[1] > 1080, drawn.size)
    out = os.path.join(TMP, "plan.png")
    RI.save_png(drawn, out)
    with Image.open(out) as again:
        check("the saved picture carries nothing but the picture", not again.info, again.info)
    page = RI.page(session, out)
    check("the page shows the picture and the table", 'src="plan.png"' in page
          and page.count("<tr>") == len(session.points) + 1 and "charset=\"utf-8\"" in page)
    kept = os.path.join(TMP, "kept" + RS.PLAN_SUFFIX)
    RS.save_plan(session, kept)
    again, _small, _f = RI.session_for(image)
    check("a kept plan opens again on its picture", RS.load_plan(again, kept)
          and again.points == session.points and again.zones == session.zones
          and again.where["lat"] == -12.5 and abs(again.scale - session.scale) < 1e-9)
    wrong = RS.Session(100, 100)
    check("and is refused on another picture", not RS.load_plan(wrong, kept))
    check("a file that is not a plan is refused", not RS.load_plan(again, out))
    check("a file is named for the place and the count",
          RS.file_stem(session, 0).startswith("rig-plan-Col-285-Sector-AB-C-d1-23-")
          and "%d-rigs" % len(session.points) in RS.file_stem(session, 0))


@section("the source keeps to the rules")
def _source():
    for name in ("rigshot.py", "rigshotimage.py", "riglayout.py"):
        with open(os.path.join(REPO, name), encoding="utf-8") as handle:
            text = handle.read()
        check("%s never looks at the screen or imports the app" % name,
              "ImageGrab" not in text and "import edsmt" not in text
              and "pyautogui" not in text)
    for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
        with open(os.path.join(REPO, "build", spec), encoding="utf-8") as handle:
            listed = handle.read()
        check("%s builds the three modules in" % spec, all(
            '"%s"' % m in listed for m in ("riglayout", "rigshot", "rigshotimage")))
    with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
        text = handle.read()
    body = text[text.index("class RigShotWindow"):text.index("class MapKeyWindow")]
    check("the window binds its own canvas only", "bind_all" not in body
          and "ImageGrab" not in body)


try:
    import tkinter
    tkinter.Tk().destroy()
    DISPLAY = True
except Exception as _exc:
    print("  SKIP  the window needs a display (%s). Run it under xvfb-run." % _exc)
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
                   "tour_done": True, "journal_dir": state.get("journals", TMP),
                   "pictures_dir": TMP}, _f)
    app = A.EDSMT()
    app.geometry("1600x1000+0+0")
    app.updates.check = lambda *args, **kwargs: None
    app.speak = lambda *args, **kwargs: None

    def pump(times=4):
        settled(app, times)

    class Click:
        def __init__(self, x, y):
            self.x, self.y = int(round(x)), int(round(y))

    @section("the settings and the menus")
    def _wired():
        check("the three settings have defaults", A.DEFAULT_SETTINGS.get("rig_inset_m") == 5
              and A.DEFAULT_SETTINGS.get("rhino_length_m") == 12.2
              and A.DEFAULT_SETTINGS.get("pictures_dir") == "")
        check("and a line each of help", all(A.SETTING_TIPS.get(k) for k in
                                             ("rig_inset_m", "rhino_length_m", "pictures_dir")))
        labels = [app.help_menu.entrycget(i, "label")
                  for i in range(app.help_menu.index("end") + 1)]
        check("Help has the planner", "Rig planner from a picture · Beta" in labels, labels)
        check("and the tester bundle is still last", labels[-1] == A.TB.HELP_LABEL)
        win = A.SettingsWindow(app)
        pump()
        check("Settings has a box for each", all(k in win.fields for k in
                                                 ("rig_inset_m", "rhino_length_m", "pictures_dir")))
        win.destroy()
        pump()

    @section("the window: open a picture, click, plan, send to the scope")
    def _window():
        win = app.map_menu("rig_shot")
        pump(6)
        check("the map's right-click entry opens it", app.open_rig_shot() is win)
        check("it opens", isinstance(win, A.RigShotWindow) and win.winfo_exists())
        check("asking again gives the same window", app.open_rig_shot() is win)
        win.open_newest()
        pump(6)
        check("the newest picture in the folder is opened", win.session is not None
              and win.path and os.path.dirname(win.path) == TMP, win.path)
        win.load(state["path"])
        pump(6)
        check("the journal's place for the picture is taken",
              win.session.where.get("lat") == -12.5 and "270" in win.place_label.cget("text"),
              win.place_label.cget("text"))

        def at(dot):
            return Click(*win.to_canvas(squares(dot, win.factor)))

        win.press(at((1150, 600)))
        pump()
        check("a click finds the deposit and moves on to the Rhino", len(win.session.outline) >= 3
              and win.tool == "rhino", (len(win.session.outline), win.tool))
        win.press(at(NOSE))
        win.press(at(TAIL))
        pump()
        check("two clicks set the scale and the rigs are laid out",
              win.session.scale > 0 and len(win.session.points) > 6
              and "Up to the edge: %d" % win.session.edge_count in win.counts.cget("text"),
              win.counts.cget("text"))
        before = len(win.session.points)
        win.pick_tool("keep")
        win.press(at((1000, 480)))
        win.drag(at((1070, 480)))
        win.release(at((1070, 480)))
        pump()
        # planned round: no rig inside it (the count may go up by one where
        # the rows shift round the area, as it does on a small screen)
        inside = [p for p in win.session.points for z in win.session.zones
                  if math.hypot(p[0] - z[0], p[1] - z[1]) < z[2]]
        check("a dragged keep-out area is taken and planned round", len(win.session.zones) == 1
              and not inside and len(win.session.points) <= before + 1,
              (win.session.zones, len(win.session.points), inside))
        win.right(at((1000, 480)))
        pump()
        check("a right-click takes it away again", not win.session.zones
              and len(win.session.points) == before)
        win.fields["spacing"].delete(0, "end")
        win.fields["spacing"].insert(0, "150")
        win.plan()
        pump()
        check("a new spacing lays out fewer", 0 < len(win.session.points) < before)
        win.fields["spacing"].delete(0, "end")
        win.fields["spacing"].insert(0, "78")
        win.mode.set("Careful")
        win.plan()
        check("Careful lays out the careful count",
              len(win.session.points) == win.session.cautious_count)
        win.mode.set("Up to the edge")
        win.plan()
        pump()
        win.pick_tool("move")
        index = len(win.session.points) - 1
        px, py = win.session.points[index]
        target = (px + 5.0 / win.session.scale, py)
        win.press(Click(*win.to_canvas((px, py))))
        win.drag(Click(*win.to_canvas(target)))
        win.release(Click(*win.to_canvas(target)))
        pump()
        check("a rig dragged in the window is held there", len(win.session.locked) == 1,
              (win.session.locked, win.status.cget("text")))
        held = next(iter(win.session.locked))
        win.right(Click(*win.to_canvas(win.session.points[held])))
        check("and a right-click lets it go", not win.session.locked)
        out = win.save_picture(os.path.join(TMP, "from-window.png"))
        check("the picture is saved from the window", out and os.path.getsize(out) > 10000)
        A.open_link = lambda url: state.setdefault("opened", url)
        page = win.save_page(os.path.join(TMP, "from-window.html"))
        check("the page is saved, with its picture, and opened", page and os.path.isfile(page)
              and os.path.isfile(os.path.join(TMP, "from-window.png"))
              and str(state.get("opened", "")).endswith("from-window.html"))
        win.save_plan()
        kept = os.path.join(os.environ["EDSMT_DOCUMENTS_DIR"],
                            "Screenshot_0042" + RS.PLAN_SUFFIX)
        check("the plan is kept in Documents", os.path.isfile(kept), win.status.cget("text"))
        win.session.where = {}
        win.guide()
        check("with no place known, guiding says what is missing",
              "step 3" in win.status.cget("text") and not getattr(app, "rig_plan", None),
              win.status.cget("text"))
        win.load(state["path"])
        win.open_plan()
        pump()
        check("the kept plan opens again", len(win.session.points) > 6
              and win.session.where.get("lat") == -12.5)
        win.session.where["radius_m"] = 1200000.0
        win.guide()
        pump()
        plan = app.rig_plan or {}
        check("Guide me puts the first six on the scope as the rig plan",
              len(plan.get("pins") or []) == A.MAX_RIGS and plan.get("fit") == len(win.session.points)
              and plan.get("body", "").endswith("4 a"), plan)
        win.destroy()
        pump()
        check("the plan stays after the window is closed", app.rig_plan is plan)

    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
