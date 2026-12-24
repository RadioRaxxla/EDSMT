"""1.204 (row 622): where to set the ship down so the Rhino's scanner covers a site.

    python tests/test_1204_shipdrop.py
"""
import math
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-shipdrop-")

import dropspots as DS  # noqa: E402
import edsmt as A  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


one = DS.drop_points([(0, 0), (1000, 0), (500, 300)])
check("a site inside the range needs one drop point", len(one) == 1, one)
check("it is the middle of the site", abs(one[0]["east"] - 500) < 1 and one[0]["covers"] == 3, one)
two = DS.drop_points([(0, 0), (6000, 0), (100, 100), (6100, 50)])
check("a wide site takes two", len(two) == 2 and sum(d["covers"] for d in two) == 4, two)
check("every deposit is inside the scanner's range of a drop point",
      all(min(math.hypot(x - d["east"], y - d["north"]) for d in two) <= DS.REACH_M
          for x, y in [(0, 0), (6000, 0), (100, 100), (6100, 50)]))
check("no deposits, no points", DS.drop_points([]) == [])
check("it says so in words", "inside" in DS.words(one, 3) and "2 drop points" in DS.words(two, 4))

# The window: a fake app and a fake map.
spots = [{"deposit": {"lat": 10.0, "lon": 20.0, "amount": "High"}},
         {"deposit": {"lat": 10.0, "lon": 20.01, "amount": "High"}},
         {"deposit": {"lat": 10.0, "lon": 20.005, "amount": "Depleted"}}]
said = []
plan = types.SimpleNamespace(signal_view={"here": spots}, rows=spots, drop_marks=[], redraw=lambda: None)
me = types.SimpleNamespace(plan=plan, _map_here=("Sol", "Mars 1", (10.0, 20.0), 3000000.0),
                           say=lambda text, *a: said.append(text), _drops=[])
me.drop_offsets = lambda here: A.EDSMT.drop_offsets(me, here)
got = A.EDSMT.show_drop_points(me, True)
check("the app works out a point", len(got) == 1, got)
check("a mark goes on the map", len(plan.drop_marks) == 1, plan.drop_marks)
check("a depleted deposit is left out", "all 2 deposits" in said[-1], said)
A.EDSMT.show_drop_points(me, False)
check("it can be cleared", plan.drop_marks == [] and me._drops == [])
src = open(os.path.join(os.path.dirname(HERE), "edsmt.py"), encoding="utf-8").read()
check("the map's menu asks for it", 'self._ask("drops", True)' in src and 'if action == "drops"' in src)

print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
