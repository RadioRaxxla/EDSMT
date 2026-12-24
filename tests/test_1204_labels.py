"""1.204: words on the overlay do not sit on top of each other.

Three places where they did, each with things close together:
  - two finds a few degrees apart on the compass tape were written over
    each other: labels now share a row only when neither touches the other;
  - a compass letter under a rig's own label is left off, as it already is
    at the ends of the tape;
  - the names under the value bars were cut by the bottom of the box.

    python tests/test_1204_labels.py
"""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-labels-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import overlay as OV      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


# -- rows by the room a label takes -------------------------------------
def span(left, right):
    return {"left": float(left), "right": float(right)}


apart = OV.stack_labels([span(0, 100), span(120, 220), span(240, 300)])
check("labels that do not touch share one row", {m["row"] for m in apart} == {0})
touching = OV.stack_labels([span(0, 140), span(90, 230)])
check("labels that would touch are put on two rows",
      sorted(m["row"] for m in touching) == [0, 1])
three = OV.stack_labels([span(0, 140), span(90, 230), span(150, 290)])
check("the third goes back up when there is room beside the first",
      sorted(m["row"] for m in three) == [0, 0, 1], str([m["row"] for m in three]))
check("nothing in, nothing out", OV.stack_labels([]) == [])
close = OV.stack_labels([span(0, 100), span(103, 200)])
check("a hair's gap is not enough: they are kept apart",
      sorted(m["row"] for m in close) == [0, 1])


# -- drawn for real ------------------------------------------------------
def find(name, range_m, bearing, rigs, ident):
    return {"commodity": name, "range_m": range_m, "bearing": bearing,
            "deposit": {"id": ident, "commodity": name, "rigs": rigs}}


def rig(number, range_m, bearing, name):
    angle = math.radians(bearing)
    return {"n": number, "label": str(number), "range_m": range_m,
            "bearing": bearing, "commodity": name,
            "east": range_m * math.sin(angle), "north": range_m * math.cos(angle)}


ROWS = [find("Iridium", 400, 10, 3, "a"), find("Iridium", 520, 20, 3, "b"),
        find("Osmium", 900, 200, 2, "c"), find("Platinum", 2600, 90, 6, "d"),
        find("Bastnasite", 1500, 150, 1, "f")]
RIGS = {"limit_m": 3000, "rigs": [rig(3, 900, 45, "Osmium"),
                                  rig(1, 3400, 359.6, "Iridium"),
                                  rig(2, 120, 181, "Iridium"),
                                  rig(4, 640, 270, "Iridium")]}


def words(canvas):
    found = []
    for item in canvas.find_all():
        if canvas.type(item) != "text":
            continue
        text = canvas.itemcget(item, "text")
        if text.strip():
            found.append((text, canvas.bbox(item)))
    return found


def clashes(found):
    hits = []
    for first in range(len(found)):
        for second in range(first + 1, len(found)):
            a, b = found[first][1], found[second][1]
            across = min(a[2], b[2]) - max(a[0], b[0])
            down = min(a[3], b[3]) - max(a[1], b[1])
            if across > 2 and down > 2:
                hits.append((found[first][0], found[second][0]))
    return hits


try:
    import tkinter as tk
    root = tk.Tk()
except Exception as error:      # no display here: the drawing checks are skipped
    root = None
    print("  SKIP  no display for the drawn checks (%s)" % type(error).__name__)

if root is not None:
    root.withdraw()
    OV.foreground_is_game = lambda: None
    root.market_prices = lambda: {"Iridium": 50000, "Platinum": 180000, "Osmium": 30000}
    root.colour_for = lambda name: "#37c6d4"
    settings = {"overlay_show_%s" % key: True for key in OV.PANEL_ORDER}
    over = OV.Overlay(root, tk, settings)
    over.show()
    for _ in range(6):
        root.update_idletasks()
        root.update()
    for heading in (10.0, 0.0, 95.0, 181.0, 270.0, 315.0):
        over.draw(ROWS, heading, body="Ega 1", rigs=RIGS)
        for _ in range(4):
            root.update_idletasks()
            root.update()
        strip = over.panels[OV.STRIP].canvas
        hits = clashes(words(strip))
        check("heading %03d: no two words on the tape sit on each other" % heading,
              not hits, str(hits[:3]))
        for key in (OV.TARGETS, OV.DEPOSIT):
            panel = over.panels.get(key)
            if panel is None or panel.canvas is None:
                continue
            canvas = panel.canvas
            tall = canvas.winfo_height()
            low = [(canvas.itemcget(i, "text"), canvas.bbox(i))
                   for i in canvas.find_withtag("barlabel")]
            if heading == 10.0:
                check("%s: the value bars have their names" % key, bool(low))
            over_edge = [(t, b) for t, b in low if b[3] > tall]
            check("heading %03d, %s: the names under the bars are inside the box"
                  % (heading, key), not over_edge, str(over_edge[:3]))
    labels = [t for t, _b in words(over.panels[OV.STRIP].canvas)]
    check("every find still has its label on the tape",
          sum(1 for t in labels if "Iridium" in t or "Osmium" in t
              or "Platinum" in t or "Bastnasite" in t) >= len(ROWS), str(labels))
    root.destroy()

with open(os.path.join(REPO, "tests", "run_all.py"), encoding="utf-8") as handle:
    check("this test is in the 1.204 list", "test_1204_labels.py" in handle.read())
with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as handle:
    check("the changelog says so", "sit on top of each other" in handle.read())

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
