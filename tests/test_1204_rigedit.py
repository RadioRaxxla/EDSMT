"""1.204: the rig planner from a picture - keep-out shapes, corners, notes.

A keep-out area can be a shape with corners or a line drawn round by hand,
as well as a circle; a corner of the deposit's edge can be dragged, added
and taken away; and the commodity, the amount and the density are kept with
the plan. A plan file kept before any of this still opens.

The first half needs no display. The window is driven on the real toolkit
under xvfb, by the mouse's own events.

    python tests/test_1204_rigedit.py
"""
import os, sys, json, math, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rigedit-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")
os.makedirs(os.environ["EDSMT_DOCUMENTS_DIR"], exist_ok=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled, wait_until   # noqa: E402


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


import rigplan as RP        # noqa: E402
import rigshot as RS        # noqa: E402
import rigshotimage as RI   # noqa: E402
from PIL import Image, ImageDraw   # noqa: E402

GROUND, PURPLE, RHINO = (112, 96, 80), (170, 60, 220), (230, 230, 235)
BLOB = [(520, 260), (900, 200), (1330, 300), (1420, 560), (1250, 830), (820, 880),
        (500, 700), (430, 450)]
NOSE, TAIL = (700, 500), (700, 524)      # 24 dots of picture for the Rhino's length
BOX = [(900, 380), (1100, 380), (1100, 580), (900, 580)]     # ground to keep off
ROUND = [(760 + 90 * math.cos(math.radians(a)), 700 + 90 * math.sin(math.radians(a)))
         for a in range(0, 360, 6)]                           # a line drawn by hand


def picture(name="Screenshot_0077.png"):
    image = Image.new("RGB", (1920, 1080), GROUND)
    draw = ImageDraw.Draw(image)
    draw.polygon(BLOB, fill=PURPLE)
    draw.line((NOSE, TAIL), fill=RHINO, width=8)
    path = os.path.join(TMP, name)
    image.save(path)
    return path, image


def squares(point, factor):
    return point[0] / factor - 0.5, point[1] / factor - 0.5


def deep_in(session, shape):
    """The rigs more than the layout's metre of give inside a keep-out shape."""
    return [(x, y) for x, y in session.points if RP.inside(shape, x, y)
            and RP.edge_distance(shape, x, y) * session.scale > 1.0 + 1e-6]


def ready():
    """A picture with its deposit found and its scale set."""
    path, image = picture()
    session, _small, factor = RI.session_for(image)
    session.find(*squares((1150, 600), factor))
    session.rhino(squares(NOSE, factor), squares(TAIL, factor), 12.0)
    return path, image, session, factor


state = {}


@section("a keep-out area with corners keeps rigs off, as a circle does")
def _shape():
    path, image, session, factor = ready()
    state.update(path=path, image=image, factor=factor)
    free = session.plan()["placed"]
    box = [squares(p, factor) for p in BOX]
    check("three corners or more are needed", not session.keep_out_shape(box[:2])
          and not session.shapes)
    check("and some ground inside them", not session.keep_out_shape(
        [(10, 10), (10.5, 10), (10.5, 10.5)]) and not session.shapes)
    check("a shape with four corners is taken", session.keep_out_shape(box)
          and session.shapes == [box], session.shapes)
    check("and the old plan is dropped, to be laid out again", not session.points)
    boxed = session.plan()["placed"]
    check("it costs rigs", 0 < boxed < free, (boxed, free))
    check("and no rig is put in it", not deep_in(session, box), deep_in(session, box))
    middle = squares((1000, 480), factor)
    why, went = session.move(0, *middle)
    check("a rig cannot be dragged into it", not went and "keep-out" in why, why)
    other = ready()[2]
    other.keep_out(middle[0], middle[1], 100 / factor)
    round_one = other.plan()["placed"]
    check("a circle over the same ground costs about as many", abs(round_one - boxed) <= 2,
          (round_one, boxed))
    drawn = RI.draw_plan(image, session, factor)
    edge = drawn.getpixel((1000, 380))
    check("the saved picture has the shape drawn on", edge == RI.KEEP_OUT, edge)
    check("a click outside it takes nothing away", not session.drop_keep_out(2, 2)
          and len(session.shapes) == 1)
    check("a click inside it takes it away", session.drop_keep_out(*middle)
          and not session.shapes)
    check("and the rigs come back", session.plan()["placed"] == free)


@section("a keep-out area drawn round by hand")
def _by_hand():
    session, factor = ready()[2], state["factor"]
    free = session.plan()["placed"]
    line = [squares(p, factor) for p in ROUND]
    check("a line of two points is not an area", not session.keep_out_shape(line[:2], True))
    check("a line drawn round is taken", session.keep_out_shape(line, by_hand=True)
          and len(session.shapes) == 1)
    shape = session.shapes[0]
    check("with fewer corners than the hand drew", 3 <= len(shape) < len(line), len(shape))
    truth = RP.area(line)
    check("and all but the same ground", abs(RP.area(shape) - truth) / truth < 0.08,
          (RP.area(shape), truth))
    planned = session.plan()["placed"]
    check("it costs rigs", 0 < planned < free, (planned, free))
    centre, reach = squares((760, 700), factor), 85 / factor
    check("and none is inside the line", all(
        math.hypot(x - centre[0], y - centre[1]) >= reach for x, y in session.points))
    check("a circle and a shape are kept side by side", session.keep_out(5, 5, 2)
          and len(session.zones) == 1 and len(session.shapes) == 1)


@section("the corners of the deposit's edge")
def _corners():
    session, factor = ready()[2], state["factor"]
    session.plan()
    count, before = len(session.outline), RP.area(session.outline)
    index = max(range(count), key=lambda i: session.outline[i][0])     # the east-most
    x, y = session.outline[index]
    check("a press on a corner finds it", session.corner_at(x + 0.5, y) == index)
    check("a press away from every corner finds none", session.corner_at(2, 2) is None)
    check("a corner is moved", session.move_corner(index, x + 20, y)
          and session.outline[index] == (x + 20, y) and len(session.outline) == count)
    check("the deposit is the larger for it", RP.area(session.outline) > before + 20)
    check("the ground under the new corner is deposit now", session.mask.get(int(x + 12), int(y))
          and session.mask.count() > 0)
    check("and the old plan is dropped, to be laid out again", not session.points)
    check("the rigs are laid out on the new edge", session.plan()["placed"] > 0 and all(
        RP.usable(session.outline, px, py) for px, py in session.points))
    check("a corner dragged off the picture stops at its side",
          session.move_corner(index, 5000, -5000)
          and session.outline[index] == (session.width - 1.0, 0.0), session.outline[index])
    session.move_corner(index, x, y)
    check("there is no corner 99 to move", not session.move_corner(99, 1, 1))
    a, b = session.outline[0], session.outline[1]
    half = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    same = RP.area(session.outline)
    check("a press on the edge makes a corner there", session.add_corner(*half) == 1
          and len(session.outline) == count + 1 and session.outline[1] == half)
    check("which changes nothing until it is moved", abs(RP.area(session.outline) - same) < 1e-6)
    check("a press off the edge makes none", session.add_corner(2, 2) is None
          and len(session.outline) == count + 1)
    check("a corner is taken away", session.drop_corner(1) and len(session.outline) == count)
    three = RS.Session(100, 100)
    three._edge([(10, 10), (60, 10), (10, 60)])
    check("three corners are the fewest", not three.drop_corner(0) and len(three.outline) == 3)
    check("a corner cannot be pulled onto the line of the other two",
          not three.move_corner(2, 35, 10) and three.outline[2] == (10.0, 60.0))
    empty = RS.Session(100, 100)
    check("with no edge there is nothing to move or add", not empty.move_corner(0, 1, 1)
          and empty.add_corner(1, 1) is None and empty.corner_at(1, 1) is None)


@section("the commodity, the amount and the density")
def _notes():
    session = ready()[2]
    check("they start empty", session.notes == {"commodity": "", "amount": "", "density": ""})
    check("and say nothing in the plan's words", RS.notes_line(session.notes) == "")
    session.note("commodity", "  Platinum ")
    session.note("amount", "2,400 t")
    session.note("density", "High")
    session.note("price", "a lot")
    check("each is kept as typed, tidied", session.notes == {
        "commodity": "Platinum", "amount": "2,400 t", "density": "High"}, session.notes)
    session.plan()
    check("the plan in words has them on one line",
          "Platinum, amount 2,400 t, density High" in RS.summary(session), RS.summary(session))
    check("with no commodity the line still reads",
          RS.notes_line({"amount": "900", "density": ""}) == "Amount 900")
    session.note("commodity", "x" * 200 + "\nsecond line")
    check("a long one is cut short and kept to a line",
          len(session.notes["commodity"]) == RS.NOTE_MOST and "\n" not in session.notes["commodity"])
    session.note("commodity", None)
    check("nothing is nothing", session.notes["commodity"] == "")
    check("what is not text is not kept", RS.note_text(["a"]) == "" and RS.note_text(True) == ""
          and RS.note_text(12) == "12")


@section("the plan file: all of it kept, and an older file still opens")
def _file():
    path, image, session, factor = ready()
    session.keep_out_shape([squares(p, factor) for p in BOX])
    session.keep_out_shape([squares(p, factor) for p in ROUND], by_hand=True)
    session.keep_out(*squares((1200, 700), factor), 40 / factor)
    index = max(range(len(session.outline)), key=lambda i: session.outline[i][0])
    x, y = session.outline[index]
    session.move_corner(index, x + 15, y)
    session.note("commodity", "Platinum")
    session.note("amount", "2,400 t")
    session.note("density", "High")
    session.plan()
    kept = os.path.join(TMP, "kept" + RS.PLAN_SUFFIX)
    RS.save_plan(session, kept)
    again = RI.session_for(image)[0]
    check("a kept plan opens again", RS.load_plan(again, kept))
    check("with its keep-out shapes", again.shapes == session.shapes and len(again.shapes) == 2,
          again.shapes)
    check("its circle", again.zones == session.zones and len(again.zones) == 1)
    check("the edge with its corner where it was put", again.outline == session.outline
          and again.outline[index] == (x + 15, y))
    check("its three notes", again.notes == {"commodity": "Platinum", "amount": "2,400 t",
                                             "density": "High"}, again.notes)
    check("and its rigs", again.points == session.points and len(again.points) > 0)
    check("laid out again, it is the same plan", again.plan()["placed"] == len(session.points))
    # A plan as it was written before shapes and notes were kept.
    data = session.to_data()
    old = {key: data[key] for key in (
        "version", "width", "height", "outline", "nose", "tail", "length_m", "zones",
        "spacing", "inset", "cautious", "points", "locked", "edge_count", "cautious_count",
        "where")}
    older = os.path.join(TMP, "older" + RS.PLAN_SUFFIX)
    with open(older, "w", encoding="utf-8") as handle:
        json.dump(old, handle)
    before = RI.session_for(image)[0]
    before.keep_out_shape([(5, 5), (30, 5), (30, 30)])
    before.note("commodity", "left over")
    check("an older plan file still opens", RS.load_plan(before, older))
    check("with its circle, its edge and its rigs", before.zones == session.zones
          and before.outline == session.outline and before.points == session.points)
    check("no shapes, since it had none", before.shapes == [])
    check("and the notes empty", before.notes == {"commodity": "", "amount": "", "density": ""},
          before.notes)
    check("it can be planned on", before.plan()["placed"] > 0)
    odd = dict(data, notes="not notes", shapes=None)
    loose = RI.session_for(image)[0]
    check("notes that are not notes are left out, the plan still opens",
          loose.from_data(odd) and loose.notes["commodity"] == "" and loose.shapes == [])
    check("a shape that is not one is refused, and nothing is changed",
          not loose.from_data(dict(data, shapes=[[1, 2, 3]])) and loose.shapes == [])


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
                   "tour_done": True, "journal_dir": TMP, "pictures_dir": TMP}, _f)
    app = A.EDSMT()
    app.geometry("1600x1000+0+0")
    app.updates.check = lambda *args, **kwargs: None
    app.speak = lambda *args, **kwargs: None
    SHOTS = os.environ.get("EDSMT_TEST_SHOTS")

    def pump(times=4):
        settled(app, times)

    def shot(win, name):
        """A picture of the window as it stands, when pictures are asked for."""
        if not SHOTS:
            return
        from PIL import ImageGrab
        win.lift()
        pump(6)
        x, y = win.winfo_rootx(), win.winfo_rooty()
        ImageGrab.grab(bbox=(x, y, x + win.winfo_width(), y + win.winfo_height()),
                       xdisplay=os.environ["DISPLAY"]).save(os.path.join(SHOTS, name))

    @section("the window: the mouse makes a shape, a line by hand and moves a corner")
    def _window():
        win = app.open_rig_shot()
        wait_until(lambda: win.canvas.winfo_width() > 200, app.update, what="the planner")
        win.load(state["path"])
        pump(6)
        canvas = win.canvas

        def at(dot):
            x, y = win.to_canvas(squares(dot, win.factor))
            return int(round(x)), int(round(y))

        def spot(point):
            x, y = win.to_canvas(point)
            return int(round(x)), int(round(y))

        def click(place, button=1):
            canvas.event_generate("<ButtonPress-%d>" % button, x=place[0], y=place[1])
            canvas.event_generate("<ButtonRelease-%d>" % button, x=place[0], y=place[1])
            pump(2)

        def pull(places):
            """Press on the first place, drag through the rest, let go."""
            canvas.event_generate("<ButtonPress-1>", x=places[0][0], y=places[0][1])
            for x, y in places[1:]:
                canvas.event_generate("<B1-Motion>", x=x, y=y)
            canvas.event_generate("<ButtonRelease-1>", x=places[-1][0], y=places[-1][1])
            pump(3)

        check("every tool has its button and its line of help",
              set(win.tool_buttons) == {k for k, _l in A.RIGSHOT_TOOLS}
              and all(k in win.tool_buttons for k in ("corner", "keeppoly", "keepfree"))
              and all(A.RIGSHOT_HINTS.get(k) for k, _l in A.RIGSHOT_TOOLS))
        click(at((1150, 600)))
        click(at(NOSE))
        click(at(TAIL))
        session = win.session
        check("the deposit and the scale are set by the mouse", len(session.outline) >= 3
              and session.scale > 0 and len(session.points) > 6, win.status.cget("text"))
        free = len(session.points)

        win.tool_buttons["keeppoly"].invoke()
        pump()
        check("the shape tool is picked and says how", win.tool == "keeppoly"
              and "Double-click" in win.hint.cget("text"))
        for corner in BOX[:3]:
            click(at(corner))
        check("three clicks are three corners waiting", len(win._line) == 3 and not session.shapes)
        click(at(BOX[3]))
        click(at(BOX[3]))                # the second of the pair: a double-click
        check("a double-click on the fourth closes the shape, all four corners in it",
              len(session.shapes) == 1 and len(session.shapes[0]) == 4 and not win._line,
              (session.shapes, win._line))
        box = session.shapes[0] if session.shapes else [(0, 0)] * 3
        want = [squares(p, win.factor) for p in BOX]
        check("its corners are where the mouse clicked", all(
            math.hypot(a[0] - b[0], a[1] - b[1]) < 1.5 for a, b in zip(box, want)), box)
        check("the rigs are laid out again, round it", 0 < len(session.points) < free
              and not deep_in(session, box), (len(session.points), free, deep_in(session, box)))
        check("and the window says so", "Keep-out area added" in win.status.cget("text"),
              win.status.cget("text"))
        shot(win, "PLAN-after-1-keep-out-shape.png")
        click(at((1000, 480)), button=3)
        check("a right-click inside takes it away", not session.shapes
              and len(session.points) == free, (session.shapes, len(session.points)))

        win.tool_buttons["keepfree"].invoke()
        pump()
        pull([at(p) for p in ROUND])
        check("a line drawn round with the button held is a keep-out area",
              len(session.shapes) == 1 and len(session.shapes[0]) >= 3 and win._drag is None,
              session.shapes)
        centre, reach = squares((760, 700), win.factor), 80 / win.factor
        check("and no rig is left inside it", 0 < len(session.points) < free and all(
            math.hypot(x - centre[0], y - centre[1]) >= reach for x, y in session.points),
            len(session.points))
        pull([at((300, 300)), at((302, 300))])
        check("a slip of the hand makes none, and says what to do",
              len(session.shapes) == 1 and "right round" in win.status.cget("text"),
              win.status.cget("text"))
        shot(win, "PLAN-after-2-keep-out-by-hand.png")
        win.clear_keep_outs()
        pump()
        check("Clear keep-outs takes the drawn ones too", not session.shapes
              and len(session.points) == free)

        win.tool_buttons["corner"].invoke()
        pump()
        handles = [i for i in canvas.find_all() if canvas.type(i) == "rectangle"]
        check("with the corner tool every corner has a handle",
              len(handles) == len(session.outline), (len(handles), len(session.outline)))
        count, area = len(session.outline), RP.area(session.outline)
        index = max(range(count), key=lambda i: session.outline[i][0])
        start = session.outline[index]
        target = (start[0] + 14.0, start[1] + 3.0)
        way = (start[0] + 7.0, start[1] + 1.0)
        canvas.event_generate("<ButtonPress-1>", x=spot(start)[0], y=spot(start)[1])
        canvas.event_generate("<B1-Motion>", x=spot(way)[0], y=spot(way)[1])
        pump(2)
        check("the corner follows the mouse while it is held", win._drag is not None
              and win._drag[0] == "corner" and session.outline[index][0] > start[0] + 4,
              (win._drag, session.outline[index]))
        canvas.event_generate("<B1-Motion>", x=spot(target)[0], y=spot(target)[1])
        canvas.event_generate("<ButtonRelease-1>", x=spot(target)[0], y=spot(target)[1])
        pump(3)
        moved = session.outline[index]
        check("let go, the corner is where it was dragged to",
              math.hypot(moved[0] - target[0], moved[1] - target[1]) < 1.5
              and len(session.outline) == count and win._drag is None, (moved, target))
        check("the deposit is the larger, and planned again", RP.area(session.outline) > area
              and len(session.points) > 0 and "Corner moved" in win.status.cget("text"),
              win.status.cget("text"))
        # the longest edge: on a small screen the middle of a short one is
        # within reach of its corners, and the press would take a corner
        edge = max(range(count), key=lambda i: math.hypot(
            session.outline[i][0] - session.outline[(i + 1) % count][0],
            session.outline[i][1] - session.outline[(i + 1) % count][1]))
        a, b = session.outline[edge], session.outline[(edge + 1) % count]
        half = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        click(spot(half))
        check("a press on the edge between two corners makes a new one",
              len(session.outline) == count + 1, len(session.outline))
        made = min(range(len(session.outline)), key=lambda i: math.hypot(
            session.outline[i][0] - half[0], session.outline[i][1] - half[1]))
        click(spot(session.outline[made]), button=3)
        check("a right-click on a corner takes it away", len(session.outline) == count
              and "Corner taken away" in win.status.cget("text"), win.status.cget("text"))
        click(at((60, 60)))
        check("a press on nothing moves nothing, and says where to press",
              len(session.outline) == count and "Press on a corner" in win.status.cget("text"),
              win.status.cget("text"))
        shot(win, "PLAN-after-3-corners.png")

        win.tool_buttons["draw"].invoke()
        pump()
        for corner in BLOB[:-1]:
            click(at(corner))
        click(at(BLOB[-1]))
        click(at(BLOB[-1]))
        truth = RP.area([squares(p, win.factor) for p in BLOB])
        check("an edge drawn by clicks keeps the corner it was closed on",
              abs(RP.area(session.outline) - truth) / truth < 0.04,
              (RP.area(session.outline), truth))

    @section("the window: the three notes are kept with the plan and shown again")
    def _kept():
        win = app.open_rig_shot()
        session = win.session
        check("there is a box for each note", set(win.notes) == set(RS.NOTE_KEYS)
              and all(win.notes[k].winfo_exists() for k in RS.NOTE_KEYS))
        win.pick_tool("keeppoly")
        for corner in BOX:
            win._line.append(squares(corner, win.factor))
        win.double(None)
        pump()
        for key, words in (("commodity", "Platinum"), ("amount", "2,400 t"), ("density", "High")):
            win.notes[key].delete(0, "end")
            win.notes[key].insert(0, words)
        out = win.save_picture(os.path.join(TMP, "noted.png"))
        check("saving the picture takes the notes with it", out
              and session.notes["commodity"] == "Platinum", session.notes)
        win.notes["amount"].delete(0, "end")
        win.notes["amount"].insert(0, "2,600 t")
        win.save_plan()
        kept = os.path.join(os.environ["EDSMT_DOCUMENTS_DIR"],
                            "Screenshot_0077" + RS.PLAN_SUFFIX)
        check("the plan is kept", os.path.isfile(kept), win.status.cget("text"))
        with open(kept, encoding="utf-8") as handle:
            data = json.load(handle)
        check("with the three notes and the shape in the file",
              data.get("notes") == {"commodity": "Platinum", "amount": "2,600 t",
                                    "density": "High"} and len(data.get("shapes") or []) == 1,
              (data.get("notes"), data.get("shapes")))
        if SHOTS:                       # the three boxes are down the side panel
            win.notes["commodity"].master.master._parent_canvas.yview_moveto(1.0)
        shot(win, "PLAN-after-4-notes.png")
        win.load(state["path"])
        pump()
        check("a picture opened afresh has no notes and no shapes",
              all(win.notes[k].get() == "" for k in RS.NOTE_KEYS) and not win.session.shapes,
              [win.notes[k].get() for k in RS.NOTE_KEYS])
        win.open_plan()
        pump()
        check("the kept plan opens with the three notes in their boxes",
              [win.notes[k].get() for k in RS.NOTE_KEYS] == ["Platinum", "2,600 t", "High"],
              [win.notes[k].get() for k in RS.NOTE_KEYS])
        check("and its keep-out shape, drawn", len(win.session.shapes) == 1 and any(
            win.canvas.type(i) == "polygon" and win.canvas.itemcget(i, "outline") == A.RED
            for i in win.canvas.find_all()))
        # A plan kept before any of this.
        old = {key: value for key, value in data.items() if key not in ("notes", "shapes")}
        with open(kept, "w", encoding="utf-8") as handle:
            json.dump(old, handle)
        win.open_plan()
        pump()
        check("an older plan file opens in the window", "Plan opened" in win.status.cget("text")
              and len(win.session.points) > 0, win.status.cget("text"))
        check("with the boxes empty and no shape", not win.session.shapes
              and all(win.notes[k].get() == "" for k in RS.NOTE_KEYS))

    @section("the window: everything new is inside it, small and at Double text")
    def _fits():
        win = app.open_rig_shot()

        def cut():
            """The new controls that pass the window's right side, or want
            more width than they have."""
            right = win.winfo_rootx() + win.winfo_width()
            found = []
            for name, part in list(win.tool_buttons.items()) + list(win.notes.items()):
                if part.winfo_rootx() + part.winfo_width() > right + 1 \
                        or part.winfo_width() < 20:
                    found.append((name, part.winfo_rootx(), part.winfo_width(), right))
            for name, button in win.tool_buttons.items():
                label = button._text_label
                if label is not None and label.winfo_reqwidth() > button.winfo_width():
                    found.append((name, "words", label.winfo_reqwidth(), button.winfo_width()))
            return found

        # A window's least size grows with the text, so the smallest is asked
        # of the window itself each time.
        for words, text, least in (("smallest window", "small", True),
                                   ("Double text", "double", False),
                                   ("Double text, smallest window", "double", True)):
            app.apply_text_size(text)
            pump(6)
            if least:
                size = tkinter.Wm.wm_minsize(win)
                tkinter.Wm.wm_geometry(win, "%dx%d" % size)
                wait_until(lambda: abs(win.winfo_width() - size[0]) <= 2, app.update,
                           what="the planner at %d wide" % size[0])
            pump(6)
            print("        %s: the window is %d x %d" % (words, win.winfo_width(),
                                                         win.winfo_height()))
            lost = cut()
            check("%s: no new button or box is cut or pushed out" % words, not lost, lost[:4])
            if text == "small":
                check("%s: the picture still has room" % words,
                      win.canvas.winfo_width() >= 200, win.canvas.winfo_width())
            shot(win, "PLAN-after-5-%s.png" % words.replace(",", "").replace(" ", "-").lower())
        app.apply_text_size("small")
        win.destroy()
        pump()

    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
