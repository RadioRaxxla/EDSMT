"""1.204: the signal export gives each deposit's distance and bearing from
the survey centre, both.

    python tests/test_1204_bearingexport.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.environ.setdefault("LOCALAPPDATA", tempfile.gettempdir())

import signalcsv as SC  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Map:
    system, body, signal = "Sol", "Earth 1", "3"
    centre = (10.0, 20.0)
    border_m = 4000
    points = []


loc = {"system": "Sol", "body": "Earth 1", "location": "3", "lat": 10.0, "lon": 20.0, "radius_m": 1_000_000.0}
east = {"id": "a", "commodity": "Painite", "lat": 10.0, "lon": 20.0 + 0.0573, "recorded": "2026-12-01"}
north = {"id": "b", "commodity": "Osmium", "lat": 10.0573, "lon": 20.0, "recorded": "2026-12-02"}
table = SC.rows(loc, [east, north], maps=[Map()])
deps = [r for r in table if r["kind"] == "deposit"]
check("a bearing column exists after metres", SC.COLUMNS.index("bearing") == SC.COLUMNS.index("metres") + 1)
check("east of the centre is bearing 90", deps[0]["bearing"] == "90", deps[0]["bearing"])
check("north of the centre is bearing 0", deps[1]["bearing"] == "0", deps[1]["bearing"])
check("both have a distance of about a kilometre",
      all(900 < float(d["metres"]) < 1100 for d in deps), [d["metres"] for d in deps])
check("no survey centre leaves both empty",
      all(r["metres"] == "" and r["bearing"] == "" for r in SC.rows(loc, [east]) if r["kind"] == "deposit"))
check("the border row still has its radius", [r["metres"] for r in table if r["kind"] == "border"] == ["4000.0"])

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
