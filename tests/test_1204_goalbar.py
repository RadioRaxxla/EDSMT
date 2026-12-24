"""1.204: a session goal in tonnes, shown as a bar on the strip, panel and bar.

    python tests/test_1204_goalbar.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-goal-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import streamout as SO     # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the setting --")
check("blank, zero and words mean no goal", [SO.parse_goal(v) for v in ("", "0", "abc", None, "-5", "2.5")] == [0] * 6)
check("a whole number is itself", SO.parse_goal("500") == 500 and SO.parse_goal(" 1,200 ") == 1200)
check("it is capped", SO.parse_goal("99999999") == SO.GOAL_MAX)
check("it is a setting, off as standard", APP.DEFAULT_SETTINGS.get("stream_goal_t") == 0)
check("it has a tip", "goal" in APP.SETTING_TIPS.get("stream_goal_t", "").lower())
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has a box for it", '_entry(body, "stream_goal_t",' in source)
check("the page's state is given it", 'goal_t=SO.parse_goal(' in source)

print("\n-- the state --")
none = SO.stream_state(mined={"Platinum": 40})
check("no goal: null", none["goal"] is None, none["goal"])
half = SO.stream_state(mined={"Platinum": 40, "Gold": 10}, goal_t=100)
check("half way", half["goal"] == {"target": 100, "have": 50, "share": 0.5, "done": False}, half["goal"])
over = SO.stream_state(mined={"Platinum": 140}, goal_t=100)
check("past it: the bar stops at full and says done", over["goal"]["share"] == 1.0 and over["goal"]["done"], over["goal"])
check("nothing mined yet: empty bar", SO.stream_state(goal_t=30)["goal"]["share"] == 0.0)

print("\n-- a goal in merits as well (1.204) --")
check("a setting of its own, off as standard", APP.DEFAULT_SETTINGS.get("stream_goal_merits") == 0)
check("with a tip", "merit" in APP.SETTING_TIPS.get("stream_goal_merits", "").lower())
check("Settings has a box for it, under the tonnes one",
      '_entry(body, "stream_goal_merits",' in source
      and source.index('_entry(body, "stream_goal_t",') < source.index('_entry(body, "stream_goal_merits",'))
check("the page's state is given it", 'goal_merits=SO.parse_goal(' in source)
try:
    both = SO.stream_state(mined={"Platinum": 40}, merits=600, goal_t=100, goal_merits=2400)
except TypeError as problem:
    both = {"goal": None}
    check("stream_state takes a merit goal", False, problem)
check("merits counted against their own goal",
      both.get("merit_goal") == {"target": 2400, "have": 600, "share": 0.25, "done": False}, both.get("merit_goal"))
check("beside the tonnes goal, which is as it was",
      both["goal"] == {"target": 100, "have": 40, "share": 0.4, "done": False}, both["goal"])
check("no merit goal: null", SO.stream_state(merits=600).get("merit_goal", 0) is None)
check("a merit goal with no merits yet: an empty bar",
      (SO.stream_state(goal_merits=500).get("merit_goal") or {}).get("share") == 0.0)
check("estimated merits count too, as the page shows them",
      (SO.stream_state(merits=250, merits_estimated=True, goal_merits=500).get("merit_goal") or {}).get("have") == 250)
for name in ("STRIP_PAGE", "PANEL_PAGE", "BAR_PAGE", "SCOPE_PAGE", "SCREEN_PAGE"):
    page = getattr(SO, name, "")
    check("%s draws the merit goal" % name, "merit_goal" in page and "MERIT GOAL" in page)
with open(os.path.join(REPO, "docs", "LOCAL-DATA.md"), encoding="utf-8") as handle:
    check("the data's page says what merit_goal is", "`merit_goal`" in handle.read())

print("\n-- the pages --")
for name in ("STRIP_PAGE", "PANEL_PAGE", "BAR_PAGE"):
    page = getattr(SO, name)
    check("%s draws the goal bar" % name, "goalBar(s)" in page and '"GOAL"' in page)
check("the overlay page is as it was", "goalBar" not in SO.OVERLAY_PAGE)
node = shutil.which("node")
if node:
    for name in ("STRIP_PAGE", "PANEL_PAGE", "BAR_PAGE", "SCOPE_PAGE", "SCREEN_PAGE"):
        script = re.search(r"<script>(.*?)</script>", getattr(SO, name), re.S)
        path = os.path.join(TMP, name + ".js")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(script.group(1) if script else "")
        done = subprocess.run([node, "--check", path], capture_output=True, text=True)
        check("%s script parses" % name, done.returncode == 0, done.stderr[:200])

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
