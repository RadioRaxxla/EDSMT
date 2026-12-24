"""1.204: a small window or large text pushes nothing off the edge.

At the app's smallest size, at 150%, in the Double text size and in both
together: the buttons in the top bar, Help last, are inside the window, the
readouts are not cut, and every long line in a tool wraps to the tool's own
width. The import window's lines wrap to it too.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_longlines.py
"""
import json
import os
import sys
import tempfile
import time

import waitlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-smallwin-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as _exc:
    HAVE_DISPLAY = False
    print("  SKIP  the windows need a display (%s)" % _exc)

import planview as PV   # noqa: E402

off, moved = PV.clear_words([("radar", (0, 0, 100, 20), True), ("ship", (0, 22, 100, 42), False),
                             ("chosen", (50, 10, 150, 30), True), ("ring", (90, 5, 130, 25), False),
                             ("far", (200, 0, 240, 20), False)], 300, 200)
check("the map: words over a more important line are left off", off == ["ring"], off)
check("  ... but the selected find moves to a clear line", list(moved) == ["chosen"]
      and 10 + moved["chosen"] >= 41, moved)
check("  ... and with no room at all it still has its name", PV.clear_words(
    [("a", (0, 0, 100, 20), True), ("b", (0, 0, 100, 20), True)], 100, 20) == ([], {}))
check("a line too long loses its far end", PV.words_that_fit("abcd", lambda p: len(p) < 3)
      == ["a", "b"])
check("  ... or its near end, and never everything", PV.words_that_fit(
    "abcd", lambda p: False, keep="last") == ["d"])

if HAVE_DISPLAY:
    import customtkinter as ctk
    import overlay as OV
    OV.foreground_is_game = lambda: None
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    JOURNALS = os.path.join(TMP, "journals")
    os.makedirs(JOURNALS, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
                   "welcome_seen_version": A.APP_VERSION}, handle)
    if os.environ.get("EDSMT_TEST_FONT"):
        for name in [n for n in dir(A) if n.startswith("F_") and n != "F_MENU"]:
            spec = getattr(A, name)
            if isinstance(spec, tuple) and spec and spec[0] == A.FONT:
                setattr(A, name, (os.environ["EDSMT_TEST_FONT"],) + spec[1:])
    SCREEN = {"scale": 1.0}
    ctk.ScalingTracker.get_window_dpi_scaling = classmethod(lambda cls, window: SCREEN["scale"])
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None
    app.worker.submit = lambda tag, fn: None
    app.community.leaderboard = lambda **kw: True
    app.maxsize(4000, 4000)

    def pump(times=10):
        waitlib.turns(app, times)

    def rest(seconds=0.35):
        until = time.time() + seconds
        while time.time() < until:
            pump(1)
            time.sleep(0.02)

    def size(width, height, scale=1.0, text="small"):
        if scale != SCREEN["scale"]:        # as Windows reports the screen
            SCREEN["scale"] = scale
            ctk.ScalingTracker.window_dpi_scaling_dict[app] = scale
            ctk.ScalingTracker.update_scaling_callbacks_for_window(app)
        app.apply_text_size(text)
        until = time.time() + 5
        while True:                 # the window is there before anything is read
            app.geometry("%dx%d+0+0" % (int(width / app._get_window_scaling()),
                                        int(height / app._get_window_scaling())))
            pump(5)
            time.sleep(0.02)
            if app.winfo_width() == width or time.time() > until:
                break
        rest()

    LONG = ("Nothing aboard yet. Mined in one system and sold in another: not known. "
            "It is not in your record, because you have not been there since it began. ") * 2

    def past_edge(widget, right):
        """Labels in view that ask for more than they have, or pass `right`."""
        found = []
        for child in widget.winfo_children():
            if isinstance(child, (A.NativeTable, A.ScrollTable)):
                continue
            if isinstance(child, ctk.CTkLabel):
                if child.winfo_ismapped() and child.cget("text") and (
                        child._label.winfo_reqwidth() > child._label.winfo_width() + 1
                        or child.winfo_rootx() + child.winfo_width() > right + 1):
                    found.append((child.cget("text")[:40], child._label.winfo_reqwidth(),
                                  child._label.winfo_width()))
                continue
            found += past_edge(child, right)
        return found

    def top_bar(words):
        right = app.winfo_rootx() + app.winfo_width()
        for name in ("btn_help", "_top_nav", "_top_buttons"):
            part = getattr(app, name, None)
            if part is None or not part.winfo_ismapped():
                continue
            end = part.winfo_rootx() + part.winfo_width()
            check("%s: %s is inside the window" % (words, name.strip("_")),
                  end <= right and part.winfo_width() >= part.winfo_reqwidth() - 1,
                  (end, right, part.winfo_width(), part.winfo_reqwidth()))
        for label in (app.t_where, app.t_detail, app.t_earnings):
            if label.winfo_ismapped():
                check("%s: a readout is not cut" % words,
                      label._label.winfo_reqwidth() <= label.winfo_width() + 1,
                      (label._label.winfo_reqwidth(), label.winfo_width()))

    FINDS = [{"range_m": far, "bearing": way,
              "deposit": {"id": str(n), "commodity": name, "rigs": 3}}
             for n, (name, far, way) in enumerate((
                 ("Iridium", 66, 10), ("Iridium", 113, 300), ("Sapphire", 969, 160),
                 ("Diamond", 1860, 250), ("Ruby", 1520, 175), ("Rhodplumsite", 119, 200)))]

    def over_each_other(words):
        """The map with finds, a ship line, a verdict and a long caption."""
        plan = app.plan
        plan.guidance = {"ship": {"text": "SHIP: 640 m, bearing 222", "bearing": 222}}
        plan.select("0")
        plan.show(FINDS, heading=300.0, caption="A long system name AB-C d1-234 A 3   signal 3   "
                                                "High metal content body  0.19g  214K")
        texts = [(plan.itemcget(i, "text"), plan.bbox(i)) for i in plan.find_all()
                 if plan.type(i) == "text" and plan.itemcget(i, "text") != "?"]
        hit = [(a[0], b[0]) for n, a in enumerate(texts) for b in texts[n + 1:]
               if A.PV.boxes_touch(a[1], b[1], -2)]
        check("%s, map: the finds are on it" % words, len(plan.find_withtag("deposit")) >= 6
              or len(plan._plan["items"]) == 6, len(plan._plan["items"]))
        check("%s, map: no words over other words" % words, not hit, hit[:4])
        named = [box for text, box in texts if text.startswith("Iridium  66 m")]
        check("%s, map: the selected find is named, whole" % words, len(named) == 1
              and named[0][0] >= -1 and named[0][2] <= plan.winfo_width() + 1,
              (named, plan.winfo_width()))
        lines = [box for text, box in texts if text.startswith(("rings", "High", "signal", "A long"))]
        check("%s, map: the lines at its foot are whole" % words,
              all(box[0] >= 0 and box[2] <= plan.winfo_width() for box in lines), lines)

    rest(3)
    app.t_where.configure(text="A system with rather a long name indeed AB-C d1-234")
    app.t_earnings.configure(text=LONG[:130])
    # Double is reached from a wide window at Small, as a person reaches it:
    # that is where the buttons went back to the far right, past the edge.
    for words, how in (("smallest window", (822, 560, 1.0, "small")),
                       ("full size", (1920, 1040, 1.0, "small")),
                       ("Double text", (1920, 1040, 1.0, "double")),
                       ("Double text, small window", (1100, 700, 1.0, "double")),
                       ("150%", (1920, 1040, 1.5, "small")),
                       ("150% and Double", (1920, 1040, 1.5, "double")),
                       ("full size again", (1920, 1040, 1.0, "small"))):
        print("== %s ==" % words)
        size(*how)
        top_bar(words)
        for key in ("earnings", "powerplay", "leaderboard", "land", "sites"):
            app.pick_tab(key)
            tool = app.docked_tools[key]
            for name in ("headline", "session_note", "current", "holding", "summary", "footnote"):
                label = getattr(tool, name, None)
                if isinstance(label, ctk.CTkLabel):
                    label.configure(text=LONG)
            rest()
            lost = past_edge(tool, tool.winfo_rootx() + tool.winfo_width())
            check("%s, %s: no line is cut" % (words, key), not lost, lost[:4])
        app.show_map()
        rest(0.1)
        over_each_other(words)

    for words, how in (("Double text", (1920, 1040, 1.0, "double")),
                       ("full size", (1920, 1040, 1.0, "small"))):
        size(*how)
        add = A.AddSiteWindow(app)
        waitlib.wait_until(lambda: add.winfo_width() > 1, app.update)
        add.status.configure(text=LONG)
        rest()
        if os.environ.get("EDSMT_TEST_SHOTS"):
            from PIL import ImageGrab
            add.lift()
            rest()
            x, y = add.winfo_rootx(), add.winfo_rooty()
            ImageGrab.grab(bbox=(x, y, x + add.winfo_width(), y + add.winfo_height()),
                           xdisplay=os.environ["DISPLAY"]).save(
                os.path.join(os.environ["EDSMT_TEST_SHOTS"], "add-%s.png" % how[3]))
        lost = past_edge(add, add.winfo_rootx() + add.winfo_width())
        check("%s: no line of the add a location window is cut" % words, not lost, lost[:4])
        foot = [b for b in (add.status, add.boxes["position"])
                if b.winfo_rooty() + b.winfo_height() > add.winfo_rooty() + add.winfo_height()]
        check("%s: its last box and its answer are inside it" % words, not foot, foot)
        add.destroy()

    box = A.ImportWindow(app)
    box.result.configure(text=LONG)
    waitlib.wait_until(lambda: box.winfo_width() > 1, app.update)
    for width in (900, 620):
        box.geometry("%dx560" % width)
        rest()
        lost = past_edge(box, box.winfo_rootx() + box.winfo_width())
        check("the import window at %d: no line is cut" % width, not lost, lost[:4])
    try:
        app.destroy()
    except Exception:
        pass

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
