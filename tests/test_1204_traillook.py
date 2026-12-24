"""The driven line on the map: the part since the last marked deposit stands
out, and what is well behind you is dimmer.

    xvfb-run -a python tests/test_1204_traillook.py
"""
import json
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="edsmt-traillook-")
os.environ["LOCALAPPDATA"] = TMP
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "b")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "d")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import traillook as TL

fails = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", name,
                          "" if ok else "   <-- %r" % (detail,)))
    if not ok:
        fails.append(name)


def looks(found):
    return [(p["since"], p["old"]) for p in found]


print("\n-- the pieces")
LINE = [(-3000.0, 0.0), (-1000.0, 0.0), (0.0, 0.0)]
plain = TL.pieces(LINE)
check("nothing marked: one plain piece, the whole line",
      looks(plain) == [(False, False)] and plain[0]["points"] == LINE, plain)
marked = TL.pieces(LINE, mark=(-1500.0, 20.0))
check("a mark by the line: before it plain, after it since",
      looks(marked) == [(False, False), (True, False)], marked)
check("cut beside the mark, and the two halves meet",
      marked[0]["points"][-1] == marked[1]["points"][0] == (-1500.0, 0.0), marked)
check("every point of the line is still there",
      [p for p in LINE if not any(p in q["points"] for q in marked)] == [])
check("a mark nowhere near the line colours nothing",
      looks(TL.pieces(LINE, mark=(-1500.0, 400.0))) == [(False, False)])
LOOP = [(0.0, 0.0), (0.0, 1000.0), (1000.0, 1000.0), (1000.0, 0.0), (10.0, 0.0), (10.0, -500.0)]
loop = TL.pieces(LOOP, mark=(0.0, 0.0))
check("passed twice: it is the last time that counts",
      loop[-1]["since"] and loop[-1]["points"][-1] == (10.0, -500.0)
      and TL.length(loop[-1]["points"]) < 600, loop)
LONG = [(-9000.0, 0.0), (0.0, 0.0)]
old = TL.pieces(LONG)
check("more than %d m behind you is old" % TL.FADE_M,
      looks(old) == [(False, True), (False, False)]
      and old[1]["points"][0] == (-float(TL.FADE_M), 0.0), old)
both = TL.pieces(LONG, mark=(-7000.0, 0.0))
check("since the mark and a long way back is both",
      looks(both) == [(False, True), (True, True), (True, False)], both)
at_mark = TL.pieces(LINE, mark=(0.0, 0.0))
check("standing on the mark, nothing is since it", looks(at_mark) == [(False, False)], at_mark)
check("too short a line, or rubbish, is no pieces",
      TL.pieces([]) == [] and TL.pieces([(0, 0)]) == [] and TL.pieces(None) == []
      and TL.pieces([("x", None), (0, 0)]) == [])
check("a mark that is not a place is no mark",
      looks(TL.pieces(LINE, mark=("a", None))) == [(False, False)])

if os.environ.get("DISPLAY") or os.name == "nt":
    print("\n-- on the map")
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
                   "tour_done": True, "journal_dir": TMP, "map_trail": True,
                   "overlay_enabled": False}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None
    app.speak = lambda *a, **k: None
    app.update()
    try:
        plan = A.PlanView(app)
        plan.place(x=0, y=0, width=900, height=700)
        app.update()
        survey = {"scan_m": 2000.0, "points": LONG, "centre": None, "border_m": None,
                  "rings": [], "gaps": [], "percent": None, "painted_km2": 1.0,
                  "trail": LONG}
        row = {"deposit": {"id": "m1", "commodity": "Platinum", "rigs": "3",
                           "amount": "High", "location": "1", "lat": "0", "lon": "0"},
               "range_m": 2000.0, "bearing": 270.0, "commodity": "Platinum"}

        def colours(**prefs):
            plan.map_prefs = dict({"trail": True, "lines": False, "golden": False,
                                   "radar": False}, **prefs)
            plan.show([row], heading=0.0, caption="Test body", signal="1",
                      survey=survey, rigs=None)
            app.update()
            return [plan.itemcget(i, "fill") for i in plan.find_withtag("trail")]

        check("nothing marked: the usual colour, dimmer far behind",
              colours() == [A.TRAIL_OLD, A.TRAIL_LINE], colours())
        check("marked: the part since is in its own colour",
              colours(last_id="m1") == [A.TRAIL_OLD, A.TRAIL_LINE, A.TRAIL_SINCE],
              colours(last_id="m1"))
        check("switched off, no line", colours(trail=False) == [])
        app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity="Platinum",
                              rigs="3", amount="High", lat=1.0, lon=1.0)
        app.here = lambda: ("Ega", "Ega 1")
        made = app.store.at("Ega", "Ega 1")[0]
        check("the map is told which deposit was marked last",
              app.map_prefs().get("last_id") == made["id"]
              and app.map_prefs().get("last") == "Platinum", app.map_prefs())
        check("the map's key says what the colours are",
              any("dimmer" in words for _n, words, _s in A.MK.key_lines()))
    finally:
        app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
