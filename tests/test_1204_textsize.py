"""The sums behind Settings > Accessibility > Text size (1.204)."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import textsize as TX

PASS = 0


def check(what, good):
    global PASS
    print(("  PASS  " if good else "  FAIL  ") + what)
    if not good:
        sys.exit(1)
    PASS += 1


check("five sizes, Small first", [k for k, _n, _f in TX.SIZES] ==
      ["small", "medium", "large", "xlarge", "double"])
check("each is as much larger as it says", [f for _k, _n, f in TX.SIZES] ==
      [1.0, 1.15, 1.3, 1.6, 2.0])
check("Small is what ships", TX.DEFAULT == "small" and TX.factor(None) == 1.0)
for odd in ("", None, "huge", 7, [], "SMALL "):
    check("%r is Small" % (odd,), TX.key_of(odd) == "small")
check("capitals do not matter", TX.key_of("Large") == "large")

# Small at 100% draws exactly what Tk drew before.
check("Small is unchanged", [TX.font_px(p, "small") for p in (9, 10, 11, 15)] == [12, 13, 15, 20])
check("Double is twice", TX.font_px(9, "double") == 24)
check("Windows at 150% counts", TX.font_px(9, "small", 1.5) == 18)
check("not counted twice when Tk knows", TX.font_px(9, "small", 1.5, 2.0) == 18)
check("both together", TX.font_px(9, "large", 1.5) == 23)
check("a senseless figure from Tk is not used", TX.font_px(9, "small", 1.0, 0) == 12)
check("a senseless scaling is not used", TX.scale_of("small", -3) == 1.0
      and TX.scale_of("small", "x") == 1.0)

check("pixels", TX.scaled(20, 1.3) == 26 and TX.scaled(0, 2) == 0
      and TX.scaled(1, 0.4) == 1 and TX.scaled(-8, 2) == -16)
check("clipped to the screen", TX.clip(3000, 1920) == 1920 and TX.clip(300, 0) == 300)

names = dict((key, name) for name, key in TX.choices(1920, 1040, 822))
check("a 1080p screen: Large has room", "scroll" not in names["large"])
check("a 1080p screen: Extra large says it scrolls", "scroll" in names["xlarge"])
check("a 1080p screen: Double says it is too big", "too big" in names["double"])
names = dict((key, name) for name, key in TX.choices(3840, 2120, 822))
check("a 4K screen has room for all five", not any(" - " in n for n in names.values()))
names = dict((key, name) for name, key in TX.choices(1280, 600, 822))
check("Small never carries the note", " - " not in names["small"])

check("a page that fits fills the view", TX.page(800, 500) == (800, False))
check("one that does not keeps its height", TX.page(400, 900) == (900, True))
check("no further than the ends", TX.offset(-5, 400, 900) == 0 and TX.offset(800, 400, 900) == 500
      and TX.offset(50, 900, 400) == 0)
check("already in view: stays", TX.to_show(100, 400, 900, 200, 230) == 100)
check("below: just far enough", TX.to_show(0, 400, 900, 500, 530) == 130)
check("above: to its top", TX.to_show(300, 400, 900, 100, 130) == 100)

print("The text sizes: %d checks passed." % PASS)
