"""1.204: the ground texture under the map, for the kind of body you are on.

    python tests/test_1204_groundtexture.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-ground-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = TMP
os.environ["EDSMT_DOCUMENTS_DIR"] = TMP

import tkinter as tk         # noqa: E402

import groundtexture as GTX  # noqa: E402
import mapimage as MI        # noqa: E402
import overlay as OV         # noqa: E402
import survey as SV          # noqa: E402
import edsmt as APP          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


# -- which ground ----------------------------------------------------------
for name, want in (("Rocky body", "rocky"), ("High metal content body", "metal"),
                   ("Metal rich body", "rich"), ("Icy body", "icy"),
                   ("Rocky ice body", "rockyice"), (SV.RICE, "rockyice"),
                   ("icy  BODY", "icy"), ("Earthlike body", "neutral"),
                   ("", "neutral"), (None, "neutral")):
    check("%r is %s" % (name, want), GTX.kind_of(name) == want, GTX.kind_of(name))

# -- the tile --------------------------------------------------------------
seen = set()
for kind in GTX.KINDS:
    first = GTX.tile(kind, "#0b0705")
    check("%s: asked for again, the same picture is handed back" % kind,
          GTX.tile(kind, "#0b0705") is first)
    GTX._tiles.clear()
    again = GTX.tile(kind, "#0b0705")
    check("%s: made again, it is the same to the pixel" % kind,
          again is not first and again.tobytes() == first.tobytes())
    seen.add(first.tobytes())
    tops = [high for _low, high in first.getextrema()]
    base = GTX.rgb("#0b0705")
    check("%s: never brighter than LIFT over the background" % kind,
          all(t <= b + GTX.LIFT for t, b in zip(tops, base)), tops)
    check("%s: there is something to see" % kind,
          max(high - low for low, high in first.getextrema()) >= 10, first.getextrema())
    # An edge is no more of a step than any other line of the tile.
    grey, size = first.convert("L"), GTX.TILE

    def step(a, b, down):
        return sum(abs(grey.getpixel((a, i) if down else (i, a))
                       - grey.getpixel((b, i) if down else (i, b))) for i in range(size))
    for down in (True, False):
        inside = max(step(at, at + 1, down) for at in range(0, size - 1, 7))
        check("%s: the edges meet (%s)" % (kind, "sides" if down else "top and foot"),
              step(size - 1, 0, down) <= inside * 1.3, (step(size - 1, 0, down), inside))
check("six different grounds", len(seen) == 6, len(seen))
check("only a few tiles are kept", len(GTX._tiles) <= GTX.KEPT, len(GTX._tiles))
for pan in ((0, 0), (5, 5), (-5, 900), (770, -1600)):
    spots = GTX.corners(1000, 700, pan)
    size = GTX.TILE
    check("tiles cover the map, dragged by %s" % (pan,),
          min(x for x, _ in spots) <= 0 and min(y for _, y in spots) <= 0
          and max(x for x, _ in spots) + size >= 1000
          and max(y for _, y in spots) + size >= 700 and len(spots) <= 6, spots)

# -- as readable as before, in every theme ---------------------------------
worst = {}
for theme in OV.PALETTES:
    colours = OV.theme_palette(theme)
    void = colours["VOID"]
    for kind in GTX.KINDS:
        ground = GTX.average(kind, void)
        for key in ("FAINT", "DIM", "RULE", "GRID"):
            was = GTX.contrast(GTX.rgb(colours[key]), GTX.rgb(void))
            now = GTX.contrast(GTX.rgb(GTX.ink(colours[key], kind, void)), ground)
            worst[key] = min(worst.get(key, 9), now / was)
        was = GTX.contrast(GTX.rgb(colours["TEXT"]), GTX.rgb(void))
        worst["TEXT"] = min(worst.get("TEXT", 9), GTX.contrast(GTX.rgb(colours["TEXT"]), ground) / was)
check("the faint lines and words stand out as much as on a plain map",
      all(worst[k] >= 0.999 for k in ("FAINT", "DIM", "RULE", "GRID")), worst)
check("the main text keeps nine tenths of its contrast or more", worst["TEXT"] >= 0.88, worst)

# -- the switch ------------------------------------------------------------
check("on by default", APP.DEFAULT_SETTINGS.get("map_ground") is True)
check("it has a tip", "map_ground" in APP.SETTING_TIPS)


class Holder:
    pass


app = Holder()
app.settings, app._known_world = {}, "Icy body"
check("the map wears the body's ground", APP.EDSMT.ground_here(app) == "icy")
app.settings = {"map_ground": False}
check("switched off, none", APP.EDSMT.ground_here(app) == "")

# -- the map ---------------------------------------------------------------
root = tk.Tk()
root.geometry("900x700+0+0")
plan = APP.PlanView(root)
plan.pack(fill="both", expand=True)
for _ in range(10):
    root.update()
rows = [{"deposit": {"id": "d%d" % i, "commodity": c, "location": "1"}, "range_m": r, "bearing": b}
        for i, (c, r, b) in enumerate((("Platinum", 900.0, 40.0), ("Painite", 1500.0, 200.0)))]
show = dict(caption="Test 1 a", signal="1", place=("Test", "Test 1 a", "1"))
plan.show(rows, **show)
check("no ground asked for, none drawn", not plan.find_withtag("ground"))
plan.ground = "rocky"
plan.show(rows, **show)
drawn = plan.find_withtag("ground")
check("a change of ground alone redraws the map", bool(drawn))
check("the ground is under everything else", plan.find_all()[:len(drawn)] == drawn, drawn)
check("every item but the ground was there before", len(plan.find_all()) > len(drawn))
image = plan._ground_image[1]
made = []
real, GTX.relief = GTX.relief, lambda *a, **k: made.append(a) or real(*a, **k)
began = time.perf_counter()
for n in range(40):
    plan._pan = [n * 9.0, n * -7.0]
    plan.redraw()
print("        a redraw with the ground: %.1f ms" % ((time.perf_counter() - began) * 25))
root.geometry("1100x800+0+0")
for _ in range(20):
    root.update()
check("drags and a resize make no new picture", plan._ground_image[1] is image and not made)
GTX.relief = real
plan.ground = "icy"
plan.redraw()
check("another body has another picture", plan._ground_image[1] is not image)
plan.ground = ""
plan.redraw()
check("switched off, the map is plain again", not plan.find_withtag("ground"))
root.destroy()

# -- the saved picture -----------------------------------------------------
plain, _scene = MI.render_map(rows, system="Test", body="Test 1 a", signal="1")
grounded, scene = MI.render_map(rows, system="Test", body="Test 1 a", signal="1", ground="icy")
x0, y0, x1, y1 = [int(v) for v in scene["plot"]]
box = (x0 + 60, y0 + 40, x0 + 160, y0 + 140)


def bare(picture):
    """How much of the box is the plain plot colour, 0 to 1."""
    here = dict((c, n) for n, c in picture.crop(box).getcolors(10000))
    return here.get(GTX.rgb(MI.PLOT), 0) / 10000.0


check("a plain picture has a plain plot", bare(plain) > 0.8, bare(plain))
check("a picture with the ground has it on the plot", bare(grounded) < 0.2, bare(grounded))
side = (x1 + 5, y0, plain.size[0], plain.size[1])
check("and nowhere else", plain.crop(side).tobytes() == grounded.crop(side).tobytes())

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
