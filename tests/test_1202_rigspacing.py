"""1.202: the spacing warning says what it measures.

From play, 25 November: EDSMT said 53 m to a rig where the game said 63 m,
and 63 where the game said 67 - "I think this happens due to the incline".
It does: the game gives a position with no height, so EDSMT measures along
the ground as if it were level, and on a slope the game's own range to a rig
is longer. EDSMT cannot measure the slope, so it no longer says TOO CLOSE
where a slope could make up the difference: between four fifths of the
spacing and the spacing it says CLOSE, level, and to check the game's range.

    python tests/test_1202_rigspacing.py
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import rigplan as RP      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("== what the level distance can and cannot say ==")
check("well inside the spacing no slope makes up the difference: too close",
      RP.spacing_cue(40.0, 63.0) == "too_close", RP.spacing_cue(40.0, 63.0))
check("the case from play, 53 m level where 63 m is wanted: close, not too close",
      RP.spacing_cue(53.0, 63.0) == "close", RP.spacing_cue(53.0, 63.0))
check("at four fifths of the spacing: close", RP.spacing_cue(0.8 * 63.0, 63.0) == "close")
check("just under four fifths: too close", RP.spacing_cue(0.8 * 63.0 - 0.1, 63.0) == "too_close")
check("at the spacing and beyond: nothing to say", RP.spacing_cue(63.0, 63.0) is None and RP.spacing_cue(90, 63) is None)
check("rubbish is nothing to say", RP.spacing_cue(None, 63) is None and RP.spacing_cue(50, 0) is None)
check("the allowance is a fifth", abs(RP.SLOPE_ALLOWANCE - 0.8) < 1e-9)

print("== the words on the boxes ==")
source = io.open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the cue asks rigplan which it is", "RP.spacing_cue(" in source)
check("CLOSE says the distance is level and to check the game's range",
      "LEVEL - CHECK THE GAME'S RANGE" in source)
check("TOO CLOSE is still said where it is certain", "TOO CLOSE TO RIG %s" in source)
guide = io.open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
check("the guide says why the two can differ", "as if the ground were level" in guide)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
