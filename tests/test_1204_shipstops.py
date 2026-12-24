"""Where to set the ship down to scan a whole mining location: the stops, how
much of it they cover, the window, and the stops on the map.

    xvfb-run -a python tests/test_1204_shipstops.py
"""
import json
import math
import os
import sys
import tempfile
import time

TMP = tempfile.mkdtemp(prefix="edsmt-shipstops-")
os.environ["LOCALAPPDATA"] = TMP
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "b")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "d")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import dropspots as DS
import shipstops as SS

fails = []


def clipboard(app, wait=3.0):
    """What is on the clipboard. Windows hands it from Tk to the Win32 copy
    between two events, and for a moment nobody can open it."""
    end = time.time() + wait
    while True:
        app.update()
        try:
            return app.clipboard_get()
        except Exception:
            if time.time() >= end:
                return ""
            time.sleep(0.05)


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", name,
                          "" if ok else "   <-- %r" % (detail,)))
    if not ok:
        fails.append(name)


def covered(plan):
    """Counted again on a plain square grid, not the module's own way."""
    edge, inside, hit = plan["radius_m"], 0, 0
    for i in range(-60, 61):
        for j in range(-60, 61):
            x, y = i * edge / 60.0, j * edge / 60.0
            if math.hypot(x, y) > edge:
                continue
            inside += 1
            hit += any(math.hypot(x - s["east"], y - s["north"]) <= SS.REACH_M
                       for s in plan["stops"])
    return 100.0 * hit / inside


print("\n-- the stops")
check("the reach is the scanner's own", SS.REACH_M == DS.REACH_M)
started = time.time()
for radius in (5000, 7000):
    plans = [SS.plan(radius, count) for count in SS.COUNTS]
    check("%d m: as many stops as asked for" % radius,
          [len(p["stops"]) for p in plans] == list(SS.COUNTS))
    check("%d m: more stops never cover less" % radius,
          [p["percent"] for p in plans] == sorted(p["percent"] for p in plans),
          [p["percent"] for p in plans])
    off = [(p["percent"], round(covered(p), 1)) for p in plans
           if abs(p["percent"] - covered(p)) > 2.0]
    check("%d m: the percentage is what a count on a grid gives" % radius, not off, off)
    check("%d m: no stop is outside the location" % radius,
          all(s["distance_m"] <= radius for p in plans for s in p["stops"]))
check("and it is quick", time.time() - started < 8.0, time.time() - started)
one = SS.plan(5000, 1)
check("one stop is the centre: 16% of a 5 km location",
      one["stops"][0]["distance_m"] == 0 and one["percent"] == 16, one)
check("a location inside the reach is all of it", SS.plan(1500, 1)["percent"] == 100)
check("nearly all is never called all", SS.percent(0.9996) == 99 and SS.percent(1.0) == 100)
check("the first count that covers nearly all is the one offered",
      SS.suggested(1500) == 1 and SS.suggested(5000) in (7, 13)
      and SS.plan(5000, SS.suggested(5000))["percent"] >= SS.ENOUGH, SS.suggested(5000))
check("a size that is no size is no plan",
      SS.plan(None, 7) is None and SS.plan("x", 7) is None and SS.plan(0, 7) is None
      and SS.plan(5000, 5) is None)
seven = SS.plan(5000, 7)
words = SS.lines(seven)
check("the list says the centre, then a distance and a bearing each",
      len(words) == 7 and words[0] == "1  the centre" and " km at 0" in words[1], words)
check("bearings run 000 to 359", all(0 <= s["bearing"] < 360 for s in seven["stops"]))
check("the copied text says what the figure is",
      "ground within reach" in SS.text(seven) and all(w in SS.text(seven) for w in words),
      SS.text(seven))

if os.environ.get("DISPLAY") or os.name == "nt":
    print("\n-- the window")
    import coverage as CV
    import edsmt as A
    import survey as SV
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
                   "tour_done": True, "journal_dir": TMP, "overlay_enabled": False}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None
    app.speak = lambda *a, **k: None
    app.update()
    try:
        labels = [app.help_menu.entrycget(i, "label")
                  for i in range(app.help_menu.index("end") + 1)]
        check("Help opens it", A.SS.TITLE + " · Beta" in labels, labels)
        app.cmap = None
        win = app.open_ship_stops()
        app.update()
        check("asking again gives the same window", app.open_ship_stops() is win)
        check("with no border set, only the two sizes",
              win.how_big.cget("values") == ["5 km", "7 km"], win.how_big.cget("values"))
        check("it opens on the count that covers nearly all",
              win.plan["count"] == SS.suggested(5000))
        win.count.set("7")
        win.show_plan()
        app.update()
        check("seven stops: seven scanner circles drawn",
              len(win.canvas.find_withtag("reach")) == 7)
        check("and the figure is on the window",
              "%d%%" % SS.plan(5000, 7)["percent"] in win.note.cget("text"), win.note.cget("text"))
        check("and the list", "1  the centre" in win.listing.get("1.0", "end"))
        win.copy()
        check("Copy the list copies it", "1  the centre" in clipboard(app))
        check("on the map with no surface under you: refused, and said why",
              win.on_map() == [] and "surface" in win.said.cget("text"), win.said.cget("text"))
        app._map_here = ("Ega", "Ega 1", (10.0, 20.0), 1500000.0)
        check("on the map with no survey centre: refused, and said why",
              win.on_map() == [] and "centre" in win.said.cget("text"), win.said.cget("text"))

        R = 1500000.0
        cmap = CV.CoverageMap("Ega", "Ega 1", R)
        cmap.set_centre(10.0, 20.0)
        cmap.border_m = 6000.0
        app.cmap = cmap
        win.fill_sizes()
        check("a border set: its size is offered too",
              win.how_big.cget("values") == ["5 km", "7 km", "My border"], win.how_big.cget("values"))
        win.how_big.set("My border")
        win.show_plan()
        check("and it is the border's size", win.plan["radius_m"] == 6000, win.plan["radius_m"])
        cmap.border_m = 12000.0
        check("opening it again takes the border as it is now",
              app.open_ship_stops() is win and win.fill_sizes() is None)
        win.how_big.set("My border")
        win.count.set("4")
        win.show_plan()
        x0, y0, x1, y1 = win.canvas.bbox("edge")
        check("a wide border: the edge of the location stays on the drawing",
              x0 >= -1 and y0 >= -1 and x1 <= 331 and y1 <= 331, (x0, y0, x1, y1))
        cmap.border_m = None
        app.open_ship_stops()
        check("the border gone: its choice goes, and a plan is still shown",
              win.how_big.cget("values") == ["5 km", "7 km"] and win.how_big.get() == "5 km"
              and win.plan["radius_m"] == 5000, (win.how_big.cget("values"), win.how_big.get()))
        cmap.border_m = 6000.0
        win.how_big.set("5 km")
        win.show_plan()
        shown = win.on_map()
        want = win.plan["stops"][1]
        first = SV.surface_range_m(10.0, 20.0, shown[1]["lat"], shown[1]["lon"], R)
        check("on the map: every stop, round the survey centre",
              len(shown) == 7 and abs(first - want["distance_m"]) < 2, (len(shown), first))
        check("the map draws them", len(app.plan.drop_marks) == 7, app.plan.drop_marks)
        win.off_map()
        check("and takes them off again", app.plan.drop_marks == [])
        app._map_here = ("Ega", "Ega 2", (10.0, 20.0), R)
        check("on another body they are not put on", win.on_map() == [])
        win.destroy()
    finally:
        app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
