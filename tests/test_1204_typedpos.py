"""1.204: a position typed or pasted for a marker is read with its letters.

"21.4 S, 133.0 W" is south and west, not north and east. What cannot be
read for certain is refused, never guessed.

    python tests/test_1204_typedpos.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

# The labels carry a true minus sign, which a Windows pipe cannot take.
sys.stdout.reconfigure(encoding="utf-8")

import freemarks as FM     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(text):
    try:
        return FM.read_position(text)
    except ValueError:
        return None


print("\n-- what is read --")
for text, want in (
        ("-21.40, 63.89", (-21.40, 63.89)),
        (" -21.4 63.89 ", (-21.4, 63.89)),
        ("-21.40\u00b0, 63.89\u00b0", (-21.40, 63.89)),
        ("21.40 S, 63.89 E", (-21.40, 63.89)),
        ("21.40S 63.89W", (-21.40, -63.89)),
        ("S 21.40, W 63.89", (-21.40, -63.89)),
        ("n21.4 e63.9", (21.4, 63.9)),
        ("63.89 E, 21.40 S", (-21.40, 63.89)),
        ("21.40\u00b0 south, 63.89\u00b0 west", (-21.40, -63.89)),
        ("-21.40 S, 63.89 E", (-21.40, 63.89)),
        ("-21,40; 63,89", (-21.40, 63.89)),
        ("21,40 S 63,89 E", (-21.40, 63.89)),
        ("-21,40, 63,89", (-21.40, 63.89)),
        ("Lat: -21.40  Lon: 63.89", (-21.40, 63.89)),
        ("lon 63.89, lat -21.40", (-21.40, 63.89)),
        ("latitude -21.4 longitude 63.9", (-21.4, 63.9)),
        ("\u221221.4, \u221263.9", (-21.4, -63.9)),
        ("21.4 deg S, 63.9 deg E", (-21.4, 63.9))):
    check("%r" % text, read(text) == want, read(text))

print("\n-- what is refused --")
for text in ("", "hello", "12.5", "1, 2, 3", "21.4 S, 63.9", "21.4 N, 63.9 S",
             "21.4 E, 63.9 W", "-21.4 N, 63.9 E", "21\u00b024'36\"S 63\u00b053'E",
             "- 21.4, 63.9", "21.4 - 63.9", None):
    check("%r" % text, read(text) is None, read(text))

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    check("the marker box reads it this way", "FM.read_position(text)" in handle.read())

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
