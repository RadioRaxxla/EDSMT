"""1.204 (row 816): a saved map picture follows the map's own switches.

The rule: anything the map lets you switch off stays off in the picture
too. It applies to: the driven line ("Draw the line I have driven") and the
golden circles ("map_golden").
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-1204-")

import edsmt as A  # noqa: E402
import mapimage as MI  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


def fake(settings):
    plan = types.SimpleNamespace(rows=[{"lat": 1.0, "lon": 1.0}], rigs=None,
                                 survey=None, trail=[(1.0, 1.0), (1.001, 1.0)],
                                 signal="1", signal_at=(1.0, 1.0))
    me = types.SimpleNamespace(plan=plan, settings=settings)
    me.here = lambda: ("Ega", "Ega A 1")
    return me


inputs = A.EDSMT.plan_inputs(fake({"map_trail": False}))
check("switch off: no driven line handed to the picture", inputs["trail"] is None, inputs["trail"])
inputs = A.EDSMT.plan_inputs(fake({"map_trail": True}))
check("switch on: the driven line is drawn", bool(inputs["trail"]), inputs["trail"])
inputs = A.EDSMT.plan_inputs(fake({}))
check("new install default keeps the line", bool(inputs["trail"]))
check("golden switch off reaches the picture",
      A.EDSMT.plan_inputs(fake({"map_golden": False}))["golden"] is False)

rows = [{"x": 0.0, "y": 0.0, "lat": 0.0, "lon": 0.0, "commodity": "Gold", "deposit": {}},
        {"x": 10.0, "y": 0.0, "lat": 0.0, "lon": 0.0001, "commodity": "Gold", "deposit": {}}]
try:
    scene = MI.build_scene(rows, anchor=(0.0, 0.0), golden=False)
    check("build_scene draws no golden circles when off", scene["top_patches"] == [],
          scene["top_patches"])
except Exception as exc:  # the row shape is the module's own; report, do not hide
    check("build_scene accepts golden=False", False, exc)

print("FAILURES: %d" % len(FAILURES))
if FAILURES:
    sys.exit(1)
print("Everything passed.")
