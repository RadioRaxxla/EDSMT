"""1.204: how readable every theme's text colours are on their own grounds.

Works out the WCAG contrast ratio of each text colour on each ground it is
drawn on, in the window and on the overlay, and lists every pair under 4.5
to 1. No colour is changed here: the pairs already under are written down in
tests/contrast_known.json, so one that gets worse, or a new one, fails.

    python tests/test_1204_contrast.py            list and check
    python tests/test_1204_contrast.py --write    write the list again
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-contrast-")

import gametheme as GT  # noqa: E402
import overlay as OV    # noqa: E402

NEED = 4.5
KNOWN = os.path.join(HERE, "contrast_known.json")
TEXTS = ("TEXT", "MUTED", "DIM", "FAINT", "ORANGE", "AMBER", "GREEN", "CYAN", "RED")
GROUNDS = ("VOID", "PANEL", "RAIL", "STEEL")
# Words on a filled button.
FILLED = (("VOID", "ORANGE"), ("TEXT", "WARN"), ("TEXT", "DANGER"))
OVERLAY_TEXTS = ("TEXT", "DIM", "FAINT", "ORANGE", "AMBER", "CYAN", "RED")
OVERLAY_GROUNDS = ("VOID", "GLASS")
# Overlay colours no theme changes.
FIXED = ("GOLD", "ALARM_RED", "GREEN_OK", "SPENT", "WING_COLOUR", "WAYPOINT_COLOUR",
         "POINTER_COLOUR")

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def pairs():
    """(where, theme, text colour's name, ground's name, text, ground)."""
    for theme, palette in OV.PALETTES.items():
        for ground in GROUNDS:
            for text in TEXTS:
                yield ("app", theme, text, ground, palette[text], palette[ground])
        for text, ground in FILLED:
            yield ("app", theme, text, ground, palette[text], palette[ground])
        worn = OV.overlay_palette(palette)
        for ground in OVERLAY_GROUNDS:
            for text in OVERLAY_TEXTS:
                yield ("overlay", theme, text, ground, worn[text], worn[ground])
            for name in FIXED:
                yield ("overlay", theme, name, ground, getattr(OV, name), worn[ground])


def low_pairs():
    out = {}
    for where, theme, text, ground, fg, bg in pairs():
        ratio = GT.contrast(fg, bg)
        if ratio < NEED:
            out["%s %s %s on %s" % (where, theme, text, ground)] = (round(ratio, 2), fg, bg)
    return out


def main():
    print("-- the sum itself --")
    check("black on white is 21 to 1", round(GT.contrast("#000000", "#ffffff"), 1) == 21.0)
    check("a colour on itself is 1 to 1", round(GT.contrast("#345678", "#345678"), 2) == 1.0)

    low = low_pairs()
    seen = sum(1 for _ in pairs())
    print("\n-- %d pairs, %d under %s to 1 --" % (seen, len(low), NEED))
    for key in sorted(low):
        ratio, fg, bg = low[key]
        print("  %-48s %5.2f  %s on %s" % (key, ratio, fg, bg))

    if "--write" in sys.argv:
        with open(KNOWN, "w", encoding="utf-8", newline="\n") as handle:
            json.dump({k: v[0] for k, v in low.items()}, handle, indent=0, sort_keys=True)
            handle.write("\n")
    with open(KNOWN, encoding="utf-8") as handle:
        known = json.load(handle)
    print()
    new = sorted(k for k in low if k not in known)
    check("no pair has newly fallen under 4.5 to 1", not new, new[:8])
    worse = sorted(k for k in low if k in known and low[k][0] < known[k] - 0.01)
    check("none already under has got worse", not worse, worse[:8])
    gone = sorted(k for k in known if k not in low)
    check("the written list holds nothing that now passes", not gone, gone[:8])
    check("every theme is looked at", {p[1] for p in pairs()} == set(OV.PALETTES))

    print("\nFAILURES: %d" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
