"""1.204: what points off the edge of the map is not the commander's own marker."""
import os
import sys

os.environ["LOCALAPPDATA"] = os.path.join(os.environ.get("TEMP", "."), "edsmt-pointer")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import planview as PV  # noqa: E402

fails = 0


def check(name, ok):
    global fails
    print("  %s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok:
        fails += 1


me = PV.arrow_points(100, 100, 0, 9)
edge = PV.pointer_points(100, 100, 0, 9)
check("the commander's marker is a chevron with a notch", len(me) == 4 and (100, 100) in me)
check("the edge pointer is a plain triangle", len(edge) == 3)
check("the pointer has no notch at its centre", (100, 100) not in edge)
check("it points the way it is told", abs(edge[0][0] - 100) < 1e-6 and edge[0][1] < 100)
east = PV.pointer_points(0, 0, 90, 10)
check("east is to the right", east[0][0] > 9.9 and abs(east[0][1]) < 1e-6)
for name in ("edsmt.py", "overlay.py"):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        src = fh.read()
    for line in src.splitlines():
        if "arrow_points(" in line and ("edge" in line or "view_bearing" in line or 'group["bearing"]' in line):
            check("%s draws nothing off the edge with the commander's chevron" % name, False)
            break
    else:
        check("%s draws nothing off the edge with the commander's chevron" % name, True)
    check("%s uses the pointer" % name, "PV.pointer_points(" in src)
print("\nFAILURES: %d" % fails)
sys.exit(1 if fails else 0)
