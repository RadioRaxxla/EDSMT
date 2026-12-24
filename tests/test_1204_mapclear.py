"""1.204: the map's names do not print over each other, and a tile with no
figure says what fills it.

A rig's commodity took the room beside the nearest finds before their own
names did, and a depleted find's name was written whether or not there was
room. The finds are named first now, nearest first; what will not fit is
left out. A tile showing a dash says in its tip what fills it.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_mapclear.py
"""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-mapclear-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def deposit(n, metres, bearing, commodity, rigs="3", amount="High"):
    return {"range_m": float(metres), "bearing": float(bearing),
            "deposit": {"id": "s%d" % n, "commodity": commodity, "rigs": rigs,
                        "amount": amount, "location": "3"}}


def rig(n, metres, bearing, commodity):
    return {"n": n, "east": metres * math.sin(math.radians(bearing)),
            "north": metres * math.cos(math.radians(bearing)), "commodity": commodity,
            "range_m": metres}


def touch(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


ROWS = [deposit(0, 66, 75, "Iridium"), deposit(1, 70, 305, "Iridium", "4"),
        deposit(2, 40, 10, "Iridium", "2"), deposit(3, 119, 170, "Rhodplumsite"),
        deposit(4, 130, 172, "Sapphire", "2", "Depleted"),
        deposit(5, 137, 176, "Painite", "2", "Depleted"), deposit(6, 251, 320, "Iridium", "2")]

try:
    import tkinter as tk
    tk.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as _exc:
    HAVE_DISPLAY = False
    print("  SKIP  the map needs a display (%s)" % _exc)

if HAVE_DISPLAY:
    import edsmt as A
    root = tk.Tk()
    root.geometry("900x560+0+0")
    view = A.PlanView(root)
    view.pack(fill="both", expand=True)
    root.update()

    def names(tag):
        return [(view.itemcget(i, "text"), view.bbox(i)) for i in view.find_withtag(tag)
                if view.type(i) == "text"]

    def draw():
        view.show(ROWS, caption="Ega 1", rigs={"rigs": [rig(1, 64, 75, "Iridium"), rig(2, 42, 12, "Iridium")],
                                               "limit_m": 3500})
        view.redraw()
        root.update()

    print("== the names on the map ==")
    draw()
    drawn = names("label") + names("rigtype")
    over = [(a[0], b[0]) for n, a in enumerate(drawn) for b in drawn[n + 1:] if touch(a[1], b[1])]
    check("no name is printed over another", not over, over)
    words = [t for t, _box in names("label")]
    for metres in ("66 m", "70 m"):
        check("the find %s away is named" % metres, any(metres in t for t in words), words)
    view.selected_id = "s4"
    view.redraw()
    root.update()
    words = [t for t, _box in names("label")]
    check("the picked find is always named, depleted or not",
          any(t.startswith("Sapphire") and "DEPLETED" in t for t in words), words)
    others = names("label")
    over = [(a[0], b[0]) for n, a in enumerate(others) for b in others[n + 1:] if touch(a[1], b[1])]
    check("and the others step aside for it", not over, over)

    print("== a tile with no figure ==")
    fills = getattr(A, "CARD_FILLS", {})
    band = A.CardBand(root, A.MAP_CARDS, A.MAP_CARD_TIPS)

    def note(name):
        return getattr(band.cards[name][0], "_edsmt_tooltip").text

    band.set_figures({n: (A.CARD_NONE, A.DIM) for n in A.MAP_CARDS})
    for name in ("Rhino load", "Coverage"):
        check("%s: the dash says what fills it" % name,
              fills.get(name) and fills[name] in note(name) and A.MAP_CARD_TIPS[name] in note(name), note(name))
    check("on the figure and its name too",
          band.cards["Coverage"][1]._edsmt_tooltip.text == note("Coverage")
          and band.cards["Coverage"][0].stat_title._edsmt_tooltip.text == note("Coverage"))
    check("every tile that can show a dash has words for it",
          sorted(fills) == sorted(set(A.MAP_CARDS) - {"Merits earned", "Rigs down"}), sorted(fills))
    band.set_figures({"Coverage": ("40%", A.TEXT)})
    check("with a figure the tip is as before", note("Coverage") == A.MAP_CARD_TIPS["Coverage"], note("Coverage"))
    root.destroy()

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
