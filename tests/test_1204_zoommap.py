"""1.204 (row 746): Save map and Copy map draw the map as it is zoomed, with the
distance between deposits written on it.

    python tests/test_1204_zoommap.py
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-zoommap-")

import edsmt as A  # noqa: E402
import mapimage as MI  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


def row(i, east, north):
    return {"id": i, "east_m": east, "north_m": north, "range_m": (east ** 2 + north ** 2) ** 0.5,
            "bearing": 0, "commodity": "Gold", "deposit": {"id": i, "rigs": "2"}}


rows = [{"id": i, "commodity": "Gold", "range_m": r, "bearing": b,
         "deposit": {"id": i, "rigs": "2", "amount": "Rich"}}
        for i, (r, b) in enumerate([(100, 0), (300, 90), (320, 90), (900, 180)])]
plain = MI.build_scene(rows, anchor=(0.0, 0.0))
check("no distances unless asked", plain["gaps"] == [])
zoomed = MI.build_scene(rows, anchor=(0.0, 0.0), extent_m=500.0, distances=True)
check("the picture takes the map's zoom", zoomed["extent_m"] == 500.0, zoomed["extent_m"])
check("the gap between near deposits is written", any(abs(g[4] - 20.0) < 1.0 for g in zoomed["gaps"]),
      zoomed["gaps"])
check("each pair once", len({tuple(sorted(((round(g[0]), round(g[1])), (round(g[2]), round(g[3]))))) for g in zoomed["gaps"]})
      == len(zoomed["gaps"]))
ok, _why = MI.pillow_status()
if ok:
    check("it paints", MI.draw_scene(zoomed).size == MI.SIZE)

seen = {}
real = A.MI.render_map
A.MI.render_map = lambda r, **kw: (seen.update(kw), (_ for _ in ()).throw(RuntimeError("stop")))[1]
me = types.SimpleNamespace(
    plan=types.SimpleNamespace(rows=[1], rigs=None, survey=None, trail=None, signal="1", signal_at=(0, 0), _extent=640.0),
    settings={}, watcher=types.SimpleNamespace(cmdr=""), here=lambda: ("S", "B"),
    golden_radius=lambda: 1250, trouble=lambda *a, **k: None)
me.plan_inputs = lambda: A.EDSMT.plan_inputs(me)
MI.pillow_status = lambda: (True, "")
A.EDSMT.picture_now(me, save=False, zoomed=True)
check("Save map hands the zoom over", seen.get("extent_m") == 640.0 and seen.get("distances") is True, seen)
seen.clear()
A.EDSMT.picture_now(me, save=False)
check("other pictures are unchanged", not seen.get("extent_m") and not seen.get("distances"), seen)
A.MI.render_map = real

print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
