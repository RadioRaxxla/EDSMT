"""1.204: the reference card, and an overlay that outlasts a long session.

One new overlay box, REFERENCE, off until switched on:
  - the rigs that are down, always in the order of their numbers, so a rig
    is on the same line every time whatever the game's own list does;
  - the top patches on this body;
  - the minerals found here, with what the last market seen pays.

And a long run of rigs going down, signals being scanned and rigs coming
up again, to show no box goes missing and nothing piles up on a canvas.

    python tests/test_1204_refcard.py
"""
import os
import random
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-refcard-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import refcard as RC      # noqa: E402
import overlay as OV      # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


def find(name, range_m, bearing, rigs, ident, amount=""):
    return {"commodity": name, "range_m": range_m, "bearing": bearing,
            "deposit": {"id": ident, "commodity": name, "rigs": rigs, "amount": amount}}


ROWS = [find("Iridium", 400, 10, 3, "a"), find("Iridium", 520, 20, 3, "b"),
        find("Osmium", 900, 200, 2, "c"), find("Platinum", 2600, 90, 6, "d"),
        find("Gold", 700, 300, 4, "e", amount="Depleted"),
        find("Bastnäsite", 1500, 150, 1, "f")]
PRICES = {"Iridium": 50000, "Platinum": 180000, "Osmium": 30000}

print("\n-- the rigs, in the order of their numbers and no other --")
down = {"limit_m": 3000, "rigs": [
    {"n": 3, "label": "3", "range_m": 900.0, "bearing": 45.0, "commodity": "Osmium"},
    {"n": 1, "label": "1", "range_m": 3400.0, "bearing": 359.6},
    {"n": 2, "label": "2", "range_m": 120.0, "bearing": 181.2, "watched": False}]}
listed = RC.rig_list(down)
check("rig 1 is first, then 2, then 3", [rig["label"] for rig in listed] == ["1", "2", "3"], listed)
shuffled = dict(down, rigs=list(reversed(down["rigs"])))
check("whatever order they are handed in", RC.rig_list(shuffled) == listed)
moved = {"limit_m": 3000, "rigs": [dict(rig, range_m=5000.0 - rig["range_m"]) for rig in down["rigs"]]}
check("and however far each is: the nearest does not jump to the top",
      [rig["label"] for rig in RC.rig_list(moved)] == ["1", "2", "3"])
for _ in range(50):
    random.shuffle(shuffled["rigs"])
    if [rig["label"] for rig in RC.rig_list(shuffled)] != ["1", "2", "3"]:
        check("fifty shuffles, the same order every time", False)
        break
else:
    check("fifty shuffles, the same order every time", True)
check("a rig past the warning distance is marked", [rig["far"] for rig in listed] == [True, False, False])
check("the other Rhino's rig is listed and known as such", listed[1]["watched"] is False)
check("a bearing of 359.6 is not printed as 360", RC._bearing(359.6) == "000")
two = {"rigs": [{"n": 2, "label": "B2", "range_m": 1, "bearing": 0},
                {"n": 2, "label": "A2", "range_m": 1, "bearing": 0},
                {"n": 1, "label": "B1", "range_m": 1, "bearing": 0},
                {"label": "spare", "range_m": 1, "bearing": 0}]}
check("two Rhinos' rigs go by number, then by letter, the unnumbered last",
      [rig["label"] for rig in RC.rig_list(two)] == ["B1", "A2", "B2", "spare"], RC.rig_list(two))
check("no rigs, or junk, is an empty list",
      RC.rig_list(None) == [] and RC.rig_list({"rigs": [None, {"range_m": "x"}]}) == [])



def placed_rigs(rigs):
    """The marks as the app hands them over: each with where it is too."""
    import math
    for mark in (rigs or {}).get("rigs") or []:
        angle = math.radians(float(mark["bearing"]))
        mark["east"] = float(mark["range_m"]) * math.sin(angle)
        mark["north"] = float(mark["range_m"]) * math.cos(angle)
    return rigs


placed_rigs(down)
placed_rigs(moved)

print("\n-- the minerals found here --")
here = RC.minerals(ROWS, PRICES)
check("one line a mineral, dearest first, the unpriced last",
      [entry["commodity"] for entry in here] == ["Platinum", "Iridium", "Osmium", "Bastnäsite"], here)
check("with how many deposits and how many rigs they take",
      (here[1]["sites"], here[1]["rigs"]) == (2, 6), here[1])
check("and the price of a tonne", here[0]["price"] == 180000 and here[3]["price"] == 0, here)
check("a worked-out deposit is not counted", all(entry["commodity"] != "Gold" for entry in here))
check("a price is found whatever the spelling",
      RC.minerals([find("Bastnäsite", 1, 1, 1, "z")], {"BASTNASITE": 7000})[0]["price"] == 7000)
check("nothing found is an empty list", RC.minerals([], PRICES) == [] and RC.minerals(None, None) == [])

print("\n-- the top patches --")
tops = RC.patches(ROWS, PRICES)
# A top patch reaches 1,750 m by default (1.204), so the knot takes in the
# Osmium and the Bastnaesite about it: nine rigs beside the Platinum's six.
check("the knot round the two Iridium deposits and the six-rig Platinum are both found",
      len(tops) == 2 and sorted(patch["rigs"] for patch in tops) == [6, 9], tops)
check("at a saved radius of 1,250 m the knot is the two Iridium deposits",
      sorted(patch["rigs"] for patch in RC.patches(ROWS, PRICES, 1250)) == [6, 6],
      RC.patches(ROWS, PRICES, 1250))
check("numbered from one", [patch["n"] for patch in tops] == [1, 2], tops)
check("each says how far and which way", all(
    patch["range_m"] > 0 and 0 <= patch["bearing"] < 360 for patch in tops), tops)
check("and what it comes to an hour where there is a price", all(patch["cr_per_h"] for patch in tops), tops)
check("with no prices the patches are still listed, without a rate",
      len(RC.patches(ROWS, {})) == 2 and not any(p["cr_per_h"] for p in RC.patches(ROWS, {})))
placed = RC.items([{"range_m": 1000, "bearing": 90}, {"east_m": 5, "north_m": 6}, {"range_m": 1}, "junk"])
check("a find is placed from how far and which way; one already placed is kept; one with neither is left out",
      len(placed) == 2 and abs(placed[0]["east_m"] - 1000) < 0.01 and abs(placed[0]["north_m"]) < 0.01
      and (placed[1]["east_m"], placed[1]["north_m"]) == (5, 6), placed)

print("\n-- the card, cut to the room there is --")
card = RC.sections(ROWS, PRICES, down, lines=30)
heads = [line[1] for line in card if line[0] == RC.HEAD]
check("three parts: rigs, patches, minerals",
      heads == ["RIGS DOWN  3", "TOP PATCHES", "MINERALS HERE"], heads)
rig_rows = [line for line in card if line[0] == RC.ROW and line[3] in ("rig", "far")]
check("the rig lines read RIG 1, RIG 2, RIG 3",
      [line[1].split("  ")[0] for line in rig_rows] == ["RIG 1", "RIG 2", "RIG 3"], rig_rows)
check("the far rig is its own kind, to be drawn as a warning", rig_rows[0][3] == "far" and rig_rows[1][3] == "rig")
check("a rig line says how far and which way", rig_rows[1][2] == "120m  181" and rig_rows[0][2] == "3.40km  000", rig_rows)
check("a mineral line says what it pays, or that nobody has priced it",
      any(line[2] == "180k/t" for line in card if line[0] == RC.ROW)
      and any(line[2] == "no price" for line in card if line[0] == RC.ROW), card)
for room in range(0, 14):
    cut = RC.sections(ROWS, PRICES, down, lines=room)
    if len(cut) > room or (cut and cut[-1][0] == RC.HEAD):
        check("never more lines than there is room for, and never ending on a bare heading (%d)" % room, False, cut)
        break
else:
    check("never more lines than there is room for, and never ending on a bare heading", True)
small = RC.sections(ROWS, PRICES, down, lines=6)
check("in a small box every part still gets its heading and a line",
      [line[0] for line in small] == [RC.HEAD, RC.ROW] * 3, small)
check("with room for more, the rigs are all listed before anything else grows",
      [line[1].split("  ")[0] for line in RC.sections(ROWS, PRICES, down, lines=8)[:4]]
      == ["RIGS DOWN", "RIG 1", "RIG 2", "RIG 3"])
check("no rigs down: the card starts with the patches",
      RC.sections(ROWS, PRICES, None, lines=20)[0] == (RC.HEAD, "TOP PATCHES"))
check("nothing at all says so in plain words",
      RC.sections([], {}, None) == [(RC.NOTE, "nothing logged here yet")])
check("sharing the room: each part a heading and a line first, then in order",
      RC.share(7, [4, 3, 5]) == [3, 2, 2] and RC.share(3, [4, 3, 5]) == [3, 0, 0]
      and RC.share(100, [4, 0, 5]) == [4, 0, 5], RC.share(7, [4, 3, 5]))
check("distances and money read at a glance",
      (RC.metres(84.4), RC.metres(1234), RC.metres(12000)) == ("84m", "1.23km", "12km")
      and (RC.credits(950), RC.credits(18400), RC.credits(4183000)) == ("950", "18k", "4.18M"))

print("\n-- one spot reported more than once: the rigs most readings agree on --")
import onespot as ONE    # noqa: E402


def reading(ident, rigs, when, lat=10.0, cmdr="Raxxla Two", shared=True):
    return {"range_m": 100.0, "bearing": 0.0,
            "deposit": {"id": ("shared-%s" % ident) if shared else str(ident), "commodity": "Iridium",
                        "rigs": rigs, "lat": "%.6f" % lat, "lon": "20.000000",
                        "cmdr": cmdr, "shared": shared, "when": when}}


three = [reading(1, "4", "2026-11-01T10:00:00+00:00"), reading(2, "4", "2026-11-05T10:00:00+00:00"),
         reading(3, "6", "2026-12-01T10:00:00+00:00", lat=10.0002)]
got = ONE.one_target_each(three, "Raxxla One")
check("three readings of one spot are one target", len(got) == 1, len(got))
check("two say four rigs and the newest says six: four is shown",
      got and got[0]["deposit"]["rigs"] == "4", got and got[0]["deposit"])
check("the row that stands for the spot is still the newest reading",
      got and got[0]["deposit"]["id"] == "shared-3")
check("and it says how many readings agree", got and (got[0]["deposit"].get("rigs_agreed"),
      got[0]["deposit"].get("rigs_readings")) == (2, 3), got and got[0]["deposit"])
check("the reading itself is left as it was recorded", three[2]["deposit"]["rigs"] == "6"
      and "rigs_agreed" not in three[2]["deposit"])
split = [reading(1, "4", "2026-11-01T10:00:00+00:00"), reading(2, "6", "2026-12-01T10:00:00+00:00")]
got = ONE.one_target_each(split, "Raxxla One")
check("two readings that differ: the newest stands, as before, and nothing is added",
      got[0]["deposit"]["rigs"] == "6" and got[0] is split[1])
tied = split + [reading(3, "4", "2026-10-01T10:00:00+00:00"), reading(4, "6", "2026-10-02T10:00:00+00:00")]
check("two against two: the newest stands", ONE.one_target_each(tied, "Raxxla One")[0]["deposit"]["rigs"] == "6")
mine = reading("own-1", "2", "2026-09-01T10:00:00+00:00", shared=False)
got = ONE.one_target_each(three + [mine], "Raxxla One")
check("your own count is never overruled", len(got) == 1 and got[0]["deposit"]["rigs"] == "2"
      and got[0] is mine, got and got[0]["deposit"])
blank = [reading(1, "", "2026-11-01T10:00:00+00:00"), reading(2, "5", "2026-11-05T10:00:00+00:00"),
         reading(3, "5", "2026-11-03T10:00:00+00:00"), reading(4, "junk", "2026-12-05T10:00:00+00:00")]
got = ONE.one_target_each(blank, "Raxxla One")
check("a reading with no figure has no say", got[0]["deposit"]["rigs"] == "5"
      and got[0]["deposit"]["rigs_readings"] == 2, got[0]["deposit"])
check("the same figure all round changes nothing",
      ONE.one_target_each([reading(1, "3", "2026-11-01T10:00:00+00:00"),
                           reading(2, "3", "2026-11-05T10:00:00+00:00")], "x")[0].get("deposit", {}).get("rigs_agreed") is None)

print("\n-- it is a box like the others --")
check("REFERENCE is one of the boxes, last", OV.PANEL_ORDER[-1] == OV.CARD == "card", OV.PANEL_ORDER)
check("with a title, a line saying what it is, a place and a least size",
      OV.PANEL_TITLE[OV.CARD] == "REFERENCE" and OV.CARD in OV.PANEL_WHAT
      and OV.CARD in OV.DEFAULT_LAYOUT and OV.CARD in OV.MIN_PANEL)
spec = OV.DEFAULT_LAYOUT[OV.CARD]
check("its place is on the screen", 0 <= spec["x"] and spec["x"] + spec["w"] <= 1.0001
      and 0 <= spec["y"] and spec["y"] + spec["h"] <= 1.0001, spec)


def overlaps(a, b):
    return not (a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"]
                or a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"])


clash = [key for key, other in OV.DEFAULT_LAYOUT.items() if key != OV.CARD and overlaps(spec, other)]
check("and on no other box", not clash, clash)
check("clear of the middle of the screen, where the game is flown", spec["x"] >= 0.7 or spec["x"] + spec["w"] <= 0.3)
for name, _key in OV.LAYOUT_PRESETS:
    _layout, shown = OV.preset_layout(_key)
    check("the %s layout does not switch it on" % name, OV.CARD not in shown)
check("it is redrawn when the finds, the body or the rigs change, and not ten times a second",
      OV.PANEL_USES[OV.CARD] == ("rows", "body", "rigs"))

import edsmt as APP    # noqa: E402

check("off until switched on, with a tip", APP.DEFAULT_SETTINGS.get("overlay_show_card") is False
      and len(APP.SETTING_TIPS.get("overlay_show_card", "")) > 30)
check("its words have a size of their own", APP.DEFAULT_SETTINGS.get("overlay_text_card") == 100)
source = read("edsmt.py")
check("Settings has its switch and its text size",
      'self._switch(body, "overlay_show_card"' in source and '(OV.CARD, "REFERENCE")' in source)
for spec_name in ("EDSMT.spec", "EDSMT-onefile.spec"):
    check("%s carries the module" % spec_name, '"refcard"' in read("build", spec_name))
card_source = read("refcard.py")
check("the module does not import the app or open a window",
      re.search(r"^\s*(import|from)\s+(edsmt|tkinter|customtkinter|overlay)\b", card_source, re.M) is None)
check("it has no bare except", re.search(r"except\s*:", card_source) is None)

print("\n-- drawn on a real box, and a long session of rigs and scans --")
try:
    import tkinter as tk
    root = tk.Tk()
except Exception as exc:        # no display here
    root = None
    print("  SKIP  no display (%s)" % type(exc).__name__)
if root is not None:
    root.withdraw()
    OV.foreground_is_game = lambda: None

    def pump(times=2):
        settled(root, times)

    # What the overlay asks of the app: prices and colours.
    root.market_prices = lambda: PRICES
    root.colour_for = lambda name: "#37c6d4"
    settings = {"overlay_show_%s" % key: True for key in OV.PANEL_ORDER}
    over = OV.Overlay(root, tk, settings)
    over.show()
    pump()
    over.draw(ROWS, 10.0, body="Ega 1", rigs=down)
    pump()
    check("all seven boxes are up", sorted(over.panels) == sorted(OV.PANEL_ORDER), sorted(over.panels))
    canvas = over.panels[OV.CARD].canvas

    def words(box):
        return [box.itemcget(item, "text") for item in box.find_all() if box.type(item) == "text"]

    said = words(canvas)
    check("the card has its title and the body", any(text.startswith("REFERENCE") and "Ega 1" in text for text in said), said)
    lines = [text for text in said if text.startswith("RIG ")]
    check("the rigs are on it in order", [text.split("  ")[0] for text in lines] == ["RIG 1", "RIG 2", "RIG 3"], said)
    check("with the patches and the minerals", "TOP PATCHES" in said and "MINERALS HERE" in said
          and any(text.startswith("Platinum") for text in said), said)
    width, height = over.panels[OV.CARD].size()
    outside = []
    for item in canvas.find_all():
        if canvas.type(item) != "text":
            continue
        box = canvas.bbox(item)
        if box and (box[0] < 0 or box[2] > width or box[1] < 0 or box[3] > height):
            outside.append((canvas.itemcget(item, "text"), box))
    check("every word is inside the box", not outside, outside)
    ys = {}
    for item in canvas.find_withtag("cardrow"):
        text = canvas.itemcget(item, "text")
        if text.startswith("RIG "):
            ys[text.split("  ")[0]] = canvas.coords(item)[1]
    over.draw(ROWS, 10.0, body="Ega 1", rigs=moved)
    pump()
    now = {}
    for item in canvas.find_withtag("cardrow"):
        text = canvas.itemcget(item, "text")
        if text.startswith("RIG "):
            now[text.split("  ")[0]] = canvas.coords(item)[1]
    check("when the distances change, every rig stays on its own line", ys and now == ys, (ys, now))

    # 744: many cycles of rigs going down, a scan adding a find, rigs up.
    random.seed(744)
    rows = list(ROWS)
    most = {key: 0 for key in over.panels}
    first = {key: len(over.panels[key].canvas.find_all()) for key in over.panels}
    lost, raised, cycles = [], None, 300
    try:
        for cycle in range(cycles):
            count = cycle % 7                      # none, then one to six rigs down
            rigs = None if not count else {"limit_m": 3000, "rigs": [
                {"n": n, "label": str(n), "range_m": random.uniform(5, 4200),
                 "bearing": random.uniform(0, 360), "commodity": "Iridium"}
                for n in range(1, count + 1)]}
            if rigs and cycle % 5 == 0:
                rigs["far"] = True
                rigs.update(n=1, label="1", range_m=3600.0, bearing=20.0, offset=10.0)
            if cycle % 3 == 0:                     # a scan logs another find
                rows = rows + [find(random.choice(["Iridium", "Osmium", "Platinum"]),
                                    random.uniform(50, 3000), random.uniform(0, 360),
                                    random.randint(1, 6), "s%d" % cycle)]
                if len(rows) > 40:
                    rows = rows[-40:]
            over.draw(rows, (cycle * 37) % 360, body="Ega 1", rigs=placed_rigs(rigs))
            if cycle % 10 == 0:
                pump(1)
            for key in OV.PANEL_ORDER:
                panel = over.panels.get(key)
                if panel is None or not panel.alive():
                    lost.append((cycle, key))
                    continue
                most[key] = max(most[key], len(panel.canvas.find_all()))
    except Exception as exc:
        raised = repr(exc)
    check("%d cycles of rigs down, scans and rigs up without a fault" % cycles, raised is None, raised)
    check("no box went missing at any point", not lost, lost[:5])
    over.draw(ROWS, 10.0, body="Ega 1", rigs=down)
    pump()
    after = {key: len(over.panels[key].canvas.find_all()) for key in over.panels}
    check("back at the start, each box holds what it held at the start: nothing piles up",
          all(abs(after[key] - first[key]) <= 2 for key in first), (first, after))
    check("and no box ever held a runaway number of shapes", all(count < 5000 for count in most.values()), most)
    check("every box still has something on it", all(count > 0 for count in after.values()), after)
    check("the scope is still there", over.panels[OV.RADAR].alive()
          and len(over.panels[OV.RADAR].canvas.find_all()) > 5)
    names = root.tk.call("image", "names")
    check("no pictures are left behind by it", len(root.tk.splitlist(names)) < 50, len(root.tk.splitlist(names)))
    import vrscope as VS
    boxes = [VS.Box(k, c, r, s) for k, _t, c, r, s, _a, _p in over.headset_boxes()]
    check("the card is among the boxes a headset is shown", any(box.key == OV.CARD for box in boxes))
    root.destroy()

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
raise SystemExit(1 if fails else 0)
