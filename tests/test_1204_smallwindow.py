"""1.204: the smallest window, and large text, keep what is needed on screen.

The empty webhook block, the key rows, the map and the pad beside it, and two
marks on the map that sat on other words.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_smallwindow.py
"""
import faulthandler
import json
import os
import socket
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-smallwindow-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP


def _offline(*_a, **_k):
    raise OSError("the tests run offline")


socket.create_connection = _offline

import overlay as OV      # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


APP.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(APP.DATA_DIR)
APP.SETTINGS_FILE = os.path.join(APP.DATA_DIR, "settings.json")
os.makedirs(os.path.join(TMP, "journals"))
with open(APP.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "tour_done": True, "guide_done": True,
               "journal_dir": os.path.join(TMP, "journals"), "overlay_enabled": False,
               "overlay_hint_shown": 9, "welcome_seen_version": APP.APP_VERSION}, handle)
app = APP.EDSMT()
app.updates.check = lambda *a, **k: None


def pump(seconds=0.6):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def size(width, height):
    app.geometry("%dx%d+0+0" % (width, height))
    pump(1.0)


def inside(widget):
    """Wholly on screen, inside the app window."""
    top = widget.winfo_rooty() - app.winfo_rooty()
    left = widget.winfo_rootx() - app.winfo_rootx()
    return (widget.winfo_viewable() and top >= 0 and left >= 0
            and top + widget.winfo_height() <= app.winfo_height()
            and widget.winfo_height() >= min(widget.winfo_reqheight(), 20))


def buttons(holder, found=None):
    found = {} if found is None else found
    for child in holder.winfo_children():
        if isinstance(child, APP.ctk.CTkButton):
            found[child.cget("text")] = child
        buttons(child, found)
    return found


win = app.open_settings("Sharing")
pump(1.2)

print("\n-- the webhook block with no webhook in it --")
size(1600, 1000)
win.load_hooks([])
pump()
check("takes no gap", win.hooks_box.winfo_height() <= 4, win.hooks_box.winfo_height())
win.add_hook_row()
pump()
filled = win.hooks_box.winfo_height()
check("a row is shown whole", filled >= win.hook_rows[0]["frame"].winfo_reqheight() > 20, filled)
win.remove_hook_row(win.hook_rows[0])
pump()
check("and taking the last one away leaves no gap", win.hooks_box.winfo_height() <= 4,
      win.hooks_box.winfo_height())

print("\n-- the key rows --")
size(1600, 1000)
app.open_settings("Keys")
pump(1.2)
starts = sorted({button.winfo_rootx() for button in win.binders.values() if button.winfo_viewable()})
check("every key's button starts in one column", len(starts) == 1, starts)

print("\n-- the map and the rail --")
# Heights depend on the machine's fonts, so each check is of what gives way
# to what, not of a figure in pixels.
app.show_map()
pinned = app.btn_mark.master.master
# The rail's own scrolled page.
page = app._rail_scroll._parent_canvas


def scale():
    return APP.ctk.ScalingTracker.get_widget_scaling(app.rail_frame)


def rows_shown():
    return len({box.winfo_y() for box, _value in app.map_cards.values() if box.winfo_manager()})


def state():
    return (app.plan.winfo_height(), app.plan.master.winfo_height(), rows_shown(), len(app.map_band.rows),
            app.rail_frame.winfo_height(), pinned.winfo_reqheight())


def in_page():
    return str(pinned.pack_info().get("in")) != str(app.rail_frame)


def map_kept():
    return app.plan.winfo_height() >= APP.MAP_LEAST_H * scale() - 4 or rows_shown() == 1


size(822, 560)
app.status.configure(text="Ready.")
pump(1.0)
check("822x560: the map keeps its least height, or the cards are down to one row", map_kept(), state())
check("822x560: rows of cards are given up to the map", 1 <= rows_shown() < len(app.map_band.rows), state())
check("822x560: the pad is in the scrolled page", in_page(), state())
check("822x560: so the page has the rail's whole height",
      page.winfo_height() >= app.rail_frame.winfo_height() - 4, (page.winfo_height(), state()))
mark = app.btn_mark
check("822x560: MARK DEPOSIT is in view before anything is scrolled",
      mark.winfo_rooty() >= page.winfo_rooty()
      and mark.winfo_rooty() + mark.winfo_height() <= page.winfo_rooty() + page.winfo_height(),
      (mark.winfo_rooty(), mark.winfo_height(), page.winfo_rooty(), page.winfo_height()))
for button, name in ((app.btn_range, "FROM RANGE"), (app.btn_update_deposit, "UPDATE")):
    check("822x560: %s is its whole height" % name, button.winfo_height() >= button.winfo_reqheight(),
          (button.winfo_height(), button.winfo_reqheight()))

size(1600, 1000)
pump(1.0)
check("at full size every card is shown", all(b.winfo_manager() for b, _v in app.map_cards.values()), state())
check("and the pad is at the foot of the rail",
      not in_page() and pinned.winfo_rooty() + pinned.winfo_height()
      >= app.rail_frame.winfo_rooty() + app.rail_frame.winfo_height() - 2, str(pinned.pack_info()))

app.apply_text_size("double")
pump(2.0)
wants = app.rail_frame.winfo_height() - pinned.winfo_reqheight() < APP.RAIL_LEAST_H * scale()
check("Double text: the pad is where the room says", wants == in_page(), state())
check("Double text: the map keeps its least height, or the cards are down to one row", map_kept(), state())
app.apply_text_size("small")
size(1600, 1000)
pump(1.5)
check("Small again: the pad is back at the foot of the rail", not in_page(), str(pinned.pack_info()))

print("\n-- marks on the map --")
plan = app.plan
plan.delete("all")
foot = plan.create_text(10, 190, anchor="sw", text="High metal content body   0.19g", tags=("footer",))
box = plan.bbox(foot)
arrow = plan.create_polygon(60, 176, 78, 184, 60, 192, tags=("edge",))
clear = box[2] + 100
away = plan.create_polygon(clear, 176, clear + 18, 184, clear, 192, tags=("edge",))
plan._clear_footer(box[1])
check("an arrow for something off the map is not drawn over the footer's words",
      plan.bbox(arrow)[3] <= box[1], (plan.bbox(arrow), box))
check("one with nothing under it stays at the rim", plan.coords(away)[1] == 176.0, (plan.coords(away), box))

plan.delete("all")
one = plan.create_text(300, 196, anchor="sw", text="1.52 km", tags=("edge",))
two = plan.create_text(304, 198, anchor="sw", text="1.60 km", tags=("edge",))
plan._clear_footer(180)
a, b = plan.bbox(one), plan.bbox(two)
check("two distances lifted off the foot do not print over each other", a[3] <= b[1] or b[3] <= a[1], (a, b))

found = {"item": {"id": 7, "offscreen": True, "edge": (300.0, 40.0)}, "range_m": 1860.0,
         "commodity": "Iridium"}
plan._map_prefs = lambda: {"lines": True}
plan._plan = {"commander": {"x": 100.0, "y": 100.0}}
plan._map_golden, plan._map_lines = None, {"same": found}


def said(edge_text):
    plan.delete("all")
    plan._taken = []
    if edge_text:
        plan.create_text(300, 60, text=edge_text, tags=("edge",))
    plan._map_over(plan.last_viewport, None)
    return [plan.itemcget(i, "text") for i in plan.find_all() if plan.type(i) == "text"]


far = APP._metres(1860.0)
check("the distance to a find off the map is said once", said(far) == [far], said(far))
check("and once when its arrow counts more that way", said(far + "  x2") == [far + "  x2"], said(far + "  x2"))
check("the line says it where no arrow does", said(None) == [far], said(None))

print("\nFAILURES: %d" % len(fails))
for line in fails:
    print("  - " + line)
sys.exit(1 if fails else 0)
