"""1.204: the orbit line also gives the straight-line (slant) distance.

On the way down, the line to the deposit said the distance over the ground
and the height. It now adds the straight line from the ship to the deposit.

    python tests/test_1204_slant.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-slant-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import guidance as GD  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the figure --")
check("straight above is the height", abs(GD.slant_range_m(0, 3000, 1_000_000) - 3000) < 1e-6)
check("flat ground: 3-4-5", abs(GD.slant_range_m(4000, 3000, 0) - 5000) < 1e-6)
near = GD.slant_range_m(4000, 3000, 2_000_000)
check("a big body barely bends it", 4990 < near < 5010, near)
far = GD.slant_range_m(1_000_000, 0, 2_000_000)
check("on the ground it is the chord, shorter than the arc", 900_000 < far < 1_000_000, far)
check("no height given: nothing", GD.slant_range_m(100, None, 1000) is None)
check("rubbish: nothing", GD.slant_range_m("x", 5, 1000) is None)

print("\n-- the words --")
view = GD.say_where("TO DEPOSIT", 4000.0, 0.0, ", alt 3000 m", slant_m=5000.0)
check("it is said after the ground distance", "slant 5.00 km" in view["text"], view["text"])
check("it is kept as data", view.get("slant_m") == 5000.0, view)
plain = GD.say_where("TO DEPOSIT", 4000.0, 0.0)
check("without it the line is as before", plain["text"] == "TO DEPOSIT: 4.00 km, bearing 090", plain["text"])


class State:
    altitude = 3000.0
    radius_m = 0.0


class Host(GD.GuidanceMixin):
    def _orbit_target(self, system, body, rel):
        return "TO DEPOSIT", 4000.0, 0.0


line = Host()._orbit_line(None, State(), "S", "B")
check("the orbit line carries it", "slant 5.00 km" in line["text"] and "alt 3.00 km" in line["text"], line["text"])
State.altitude = None
line = Host()._orbit_line(None, State(), "S", "B")
check("no height: no slant", "slant" not in line["text"], line["text"])

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
