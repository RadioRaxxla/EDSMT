"""1.204: rows of filters and buttons wrap, so a narrow tab cuts none off.

For every tool tab, at full size, at the app's smallest, at 150% and in the
Double text size: a row is on one line exactly when the widths its controls
ask for fit in it, every control is whole and inside its row, nothing more
happens once it has, and back at full size each row is in the order it was.
Widths are read from the widgets, so no font is assumed. EDSMT_TEST_FONT
names another family to try it in.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_wraprows.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-wraprows-")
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

CONTROLS = ("CTkButton", "CTkCheckBox", "CTkEntry", "CTkComboBox", "CTkSwitch")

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
        app.apply_text_size(text)
        ctk.set_widget_scaling(scale * A.TX.factor(text))
        until = time.time() + 5
        while True:                 # the window is there before anything is read
            app.geometry("%dx%d+0+0" % (int(width / app._get_window_scaling()),
                                        int(height / app._get_window_scaling())))
            pump(5)
            time.sleep(0.02)
            if app.winfo_width() == width or time.time() > until:
                break
        rest()

    def across(widget):
        """The width a control asks for on its line, padding and all."""
        pad = tkinter.Pack.pack_info(widget).get("padx", 0)
        pad = pad if isinstance(pad, (tuple, list)) else str(pad).split()
        pad = [float(str(p)) for p in pad] or [0]
        return widget.winfo_reqwidth() + int(sum(pad) if len(pad) > 1 else 2 * pad[0])

    def held(row):
        """The controls of a row, in order, on however many lines."""
        return [w for part in (row.lines or [row.row]) for w in part.pack_slaves()]

    def shown(tool):
        return [r for r in tool._wrapping if r.row.winfo_ismapped() and held(r)]

    def wrong_lines(tool):
        """Rows that wrap though they fit, or do not though they cannot."""
        found = []
        for r in shown(tool):
            need, room = sum(across(w) for w in held(r)), r.row.winfo_width()
            if bool(r.lines) != (need > room and len(held(r)) > 1):
                # A label and the control it names are never parted.
                if not (need > room and not r.lines
                        and isinstance(held(r)[0], ctk.CTkLabel) and len(held(r)) == 2):
                    found.append((str(r.row)[-30:], "needs", need, "has", room, "lines", len(r.lines)))
        return found

    def outside(tool):
        """Controls of a wrapping row that are not whole inside it."""
        found = []
        for r in shown(tool):
            left, room = r.row.winfo_rootx(), r.row.winfo_width()
            for w in held(r):
                if w.winfo_reqwidth() > room:
                    continue        # wider than the whole row by itself
                x = w.winfo_rootx() - left
                if not w.winfo_ismapped() or w.winfo_width() < w.winfo_reqwidth() - 1 \
                        or x < -1 or x + w.winfo_width() > room + 1:
                    found.append((str(getattr(w, "_text", type(w).__name__))[:30],
                                  "at", x, "wide", w.winfo_width(), "asks", w.winfo_reqwidth(),
                                  "room", room))
        return found

    def cut(tool):
        """Any control of the tool, in a wrapping row or not, that is
        squeezed or past the tool's edge."""
        right = tool.winfo_rootx() + tool.winfo_width()
        found = []

        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, (A.NativeTable, A.ScrollTable)) or child is tool.dock_button:
                    continue
                if type(child).__name__ in CONTROLS:
                    if child.winfo_manager() == "pack" and child.master.winfo_ismapped() \
                            and child.winfo_reqwidth() <= child.master.winfo_width() and (
                            not child.winfo_ismapped()
                            or child.winfo_width() < child.winfo_reqwidth() - 1
                            or child.winfo_rootx() + child.winfo_width() > right + 1):
                        found.append((str(getattr(child, "_text", type(child).__name__))[:30],
                                      child.winfo_width(), child.winfo_reqwidth()))
                    continue
                walk(child)

        walk(tool)
        return found

    def state(tool):
        return [(len(r.lines), [str(w) for w in held(r)], [str(x) for x in r.lines])
                for r in tool._wrapping]

    def order(tool):
        return [[str(w) for w in held(r)] for r in shown(tool)]

    def find_views(win):
        for mode in A.FD.MODES:
            yield mode[0], lambda k=mode[0]: win.set_mode(k, remember=False)

    def sites_views(win):
        yield "sites", lambda: None
        yield "bin", win.toggle_bin
        yield "body filters", lambda: (win.toggle_bin(), win.toggle_body_filters())

    def land_views(win):
        yield "shut", lambda: None
        yield "body filters", win._bodies.toggle

    def earn_views(win):
        for page in A.EARNINGS_PAGES:
            yield page, lambda p=page: win.show_page(p, keep=False)

    def power_views(win):
        yield "counts", lambda: win.show_page(0)
        yield "sell", lambda: win.show_page(1)

    WIDE = (1920, 1040, 1.0, "small")
    SIZES = (("1600x1000", (1600, 1000, 1.0, "small")),
             ("smallest window", (822, 560, 1.0, "small")),
             ("150%", (1920, 1040, 1.5, "small")),
             ("Double text", (1920, 1040, 1.0, "double")),
             ("Double text, small window", (1100, 700, 1.0, "double")))
    rest(3)                         # the app's own start-up sizing is done

    for name, make, views in (
            ("Find", A.FindWindow, find_views), ("My sites", A.SitesWindow, sites_views),
            ("Where to land", A.LandWindow, land_views), ("Earnings", A.EarningsWindow, earn_views),
            ("Powerplay", A.PowerplayWindow, power_views),
            ("Leaderboard", A.LeaderboardWindow, lambda w: iter((("board", lambda: None),)))):
        print("== %s ==" % name)
        size(*WIDE)
        win = make(app)
        rest()
        seen = 0
        for view, go in views(win):
            seen += 1
            size(*WIDE)
            go()
            rest()
            first = order(win)
            for words, how in SIZES + (("full width again", WIDE),):
                size(*how)
                label = "%s, %s, %s" % (name, view, words)
                wrong = wrong_lines(win)
                check(label + ": one line exactly when it fits", not wrong, wrong)
                lost = outside(win) + cut(win)
                check(label + ": every control whole and inside", not lost, lost)
                settled = state(win)
                rest(0.15)
                check(label + ": it stays put", settled == state(win))
            check("%s, %s: back in the order it was" % (name, view), order(win) == first,
                  (first, order(win)))
        check("%s: every view was looked at" % name, seen > 0, seen)
    try:
        app.destroy()
    except Exception:
        pass

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
