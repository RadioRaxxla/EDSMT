"""1.204: the rig planner.

The spacing between rigs is a setting from 30 m to 300 m (78 m unless
changed), and it is the one figure the planner, the rings and the warnings
all use.

    python tests/test_1204_riglayout.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-riglayout-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import rigplan as RP      # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- 1. the spacing is a setting, 30 m to 300 m --")
check("78 m unless changed", APP.DEFAULT_SETTINGS["rig_spacing_m"] == 78 and RP.RIG_SPACING_M == 78.0)
check("the least is 30 m", APP.PLAN_SPACING_MIN_M == 30.0, APP.PLAN_SPACING_MIN_M)
check("the most is 300 m", APP.PLAN_SPACING_MAX_M == 300.0, APP.PLAN_SPACING_MAX_M)


def spacing_with(value):
    return APP.EDSMT.planner_spacing(type("X", (), {"settings": {"rig_spacing_m": value}})())


check("a setting of 120 m is used as it is", spacing_with(120) == 120.0, spacing_with(120))
check("20 m is held at 30", spacing_with(20) == 30.0, spacing_with(20))
check("500 m is held at 300", spacing_with(500) == 300.0, spacing_with(500))
check("nonsense is the default", spacing_with("abc") == 78.0, spacing_with("abc"))
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the trace plans at the setting", "pins = trace.pins(spacing, start=start)" in source)
check("the closeness warning measures against the setting",
      "RP.spacing_cue(metres, self.planner_spacing())" in source)
check("the setting has a tip and a control",
      "rig_spacing_m" in APP.SETTING_TIPS and '"rig_spacing_m", "Rig planner: metres between rigs"' in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
