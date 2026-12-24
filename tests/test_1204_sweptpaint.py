"""1.204: the ground swept is drawn from the few places that show all of it.

Every place the SRV has been is a disc of scanner range. Drawing all of a
long drive's made the scope slow, so the ones hidden under others are left
out. The picture must stay the same and the swept figure must not change."""
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import coverage as CV
import survey as SV

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


R, SCAN, HOME = 1100000.0, 2000.0, (14.27, -80.13)


def drive(count, turn=0.25, seed=3):
    """A drive of `count` places 100 m apart, kept within 6.5 km."""
    rng, spot, heading, out = random.Random(seed), (0.0, 0.0), 0.0, [(0.0, 0.0)]
    while len(out) < count:
        heading += rng.gauss(0, turn)
        if math.hypot(*spot) > 6500:
            heading = math.atan2(-spot[0], -spot[1]) + rng.gauss(0, 0.3)
        spot = (spot[0] + 100 * math.sin(heading), spot[1] + 100 * math.cos(heading))
        out.append(spot)
    return out


def furthest_missed(places, kept, tries=20000):
    """How far outside the kept discs a spot inside any disc can be."""
    rng, worst = random.Random(9), 0.0
    for _ in range(tries):
        e, n = rng.choice(places)
        angle, reach = rng.uniform(0, 2 * math.pi), SCAN * rng.random() ** 0.1
        x, y = e + reach * math.sin(angle), n + reach * math.cos(angle)
        worst = max(worst, min(math.hypot(x - a, y - b) for a, b in kept) - SCAN)
    return worst


def listed(places):
    paint = CV.PaintList(SCAN)
    for place in places:
        paint.add(*place)
    return [places[k] for k in paint.kept]


print("== which discs are drawn ==")
long_drive = drive(2400)
kept = listed(long_drive)
check("2,400 places are drawn with a small part of them", len(kept) <= 400, len(kept))
missed = furthest_missed(long_drive, kept)
check("and nothing swept is missing by more than the slack", missed <= CV.PAINT_SLACK_M, missed)
straight = [(0.0, 100.0 * k) for k in range(300)]
line = listed(straight)
check("a straight drive loses at least a third", len(line) <= 200, len(line))
check("and keeps both its ends", straight[0] in line and straight[-1] in line)
check("with nothing missing", furthest_missed(straight, line) <= CV.PAINT_SLACK_M)
ring = [(1950 * math.sin(math.radians(a)), 1950 * math.cos(math.radians(a))) for a in range(0, 360, 60)]
check("a disc inside a ring of others goes", (0.0, 0.0) not in listed(ring * 1 + [(0.0, 0.0)]))
wide = [(2100 * math.sin(math.radians(a)), 2100 * math.cos(math.radians(a))) for a in range(0, 360, 60)]
check("one whose middle nothing else reaches stays", (0.0, 0.0) in listed(wide + [(0.0, 0.0)]))
check("one place is drawn", listed([(5.0, 5.0)]) == [(5.0, 5.0)])
check("the same place twice is drawn once", len(listed([(5.0, 5.0)] * 2)) == 1)

print("== on a coverage map ==")


def place(east, north):
    return SV.destination(HOME[0], HOME[1], math.degrees(math.atan2(east, north)), math.hypot(east, north), R)


cmap = CV.CoverageMap("Raxxla Test 1", "Raxxla Test 1 A 1", R, SCAN)
check("nothing driven, nothing to draw", cmap.paint_points() == [])
cmap.points = [place(e, n) for e, n in long_drive]
cmap.centre, cmap.border_m = HOME, 5000.0
before = cmap.coverage()["percent"]
first = cmap.paint_points()
check("a long drive just opened is all there at once", len(first) > len(long_drive) / 2
      and first[-1] == cmap.points[-1], len(first))
for _ in range(30):
    drawn = cmap.paint_points()
check("and down to a few after some looks", len(drawn) <= 400, len(drawn))
check("every one is a place that was driven", set(drawn) <= set(cmap.points))
check("the swept figure is what it was", cmap.coverage()["percent"] == before and len(cmap.points) == 2400)
began = time.perf_counter()
for _ in range(20):
    cmap.paint_points()
check("asking again costs next to nothing", (time.perf_counter() - began) / 20 < 0.01)
cmap.points.append(place(9000.0, 9000.0))
check("a new place is drawn at once", cmap.points[-1] in cmap.paint_points())
gone = cmap.points[:900]
cmap.points = list(gone)
for _ in range(10):
    fewer = cmap.paint_points()
check("places taken away are not drawn", set(fewer) <= set(gone) and len(fewer) > 0)
spots = [SV.local_offset(HOME[0], HOME[1], a, b, R) for a, b in fewer]
check("and what is left still shows it all", furthest_missed(long_drive[:900], spots) <= CV.PAINT_SLACK_M + 5)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
