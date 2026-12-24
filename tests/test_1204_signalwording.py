"""1.204: the labels say "mining signal", the words used for the thing logged.

    python tests/test_1204_signalwording.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    src = handle.read()
for label in ('hud_header(rail, "Mining signals"', '"Send mining signals to EDDN"',
              '("The mining signal", "site")', '"%d mining signal(s)" % result["signals"]',
              '"DSS: %d mining signal(s)" % found', "Only mining signals "):
    check("uses: " + label, label in src)
for label in ('hud_header(rail, "Mining locations"', '"Send mining locations to EDDN"',
              '"%d mining location(s)" % result["signals"]'):
    check("no longer: " + label, label not in src)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
