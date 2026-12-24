"""1.204: FireGroup, GuiFocus and the HUD-analysis flag (Flags bit 27) are
written to journal-mining-events.log each time one changes, so a tester's
support bundle shows what the game wrote while a Rhino worked.

Synthetic Status.json files in the shape the game writes; the real reader.

    python tests/test_1204_statuslog.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-statuslog-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import journal as JN   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


folder = os.path.join(TMP, "saved")
os.makedirs(folder)
log = os.path.join(TMP, "journal-mining-events.log")
JN.EVENT_LOG = log
with open(os.path.join(folder, "Journal.2026-12-01T100000.01.log"), "w", encoding="utf-8") as fh:
    fh.write(json.dumps({"timestamp": "2026-12-01T10:00:00Z", "event": "Fileheader",
                         "part": 1, "language": "English/UK", "gameversion": "4.0.0.1"}) + "\n")


def status(flags=1 << 26, gui=0, fire=0, stamp="2026-12-01T10:00:01Z"):
    with open(os.path.join(folder, "Status.json"), "w", encoding="utf-8") as fh:
        json.dump({"timestamp": stamp, "event": "Status", "Flags": flags, "Flags2": 0,
                   "Pips": [4, 4, 4], "FireGroup": fire, "GuiFocus": gui,
                   "Fuel": {"FuelMain": 16.0, "FuelReservoir": 0.5}, "Cargo": 0.0,
                   "LegalState": "Clean", "Balance": 1}, fh)


def lines():
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh.read().splitlines() if x.strip().startswith("{")]


def mine(rows):
    return [r for r in rows if r.get("event") == "StatusChange"]


jw = JN.JournalWatcher(folder)
status()
jw.poll_status()
check("the first read is a starting point, not a change", mine(lines()) == [], lines())
status()
jw.poll_status()
check("the same file again writes nothing", mine(lines()) == [], lines())
status(fire=1, stamp="2026-12-01T10:00:05Z")
jw.poll_status()
rows = mine(lines())
check("a FireGroup change is written", len(rows) == 1 and rows[0].get("FireGroup") == 1
      and rows[0].get("changed") == ["FireGroup"], rows)
status(fire=1, gui=2, stamp="2026-12-01T10:00:06Z")
jw.poll_status()
rows = mine(lines())
check("a GuiFocus change is written", len(rows) == 2 and rows[1].get("GuiFocus") == 2
      and rows[1].get("changed") == ["GuiFocus"], rows)
status(flags=(1 << 26) | (1 << 27), fire=1, gui=2, stamp="2026-12-01T10:00:07Z")
jw.poll_status()
rows = mine(lines())
check("bit 27 going on is written", len(rows) == 3 and rows[2].get("HudAnalysis") is True
      and rows[2].get("changed") == ["HudAnalysis"], rows)
status(flags=1 << 26, fire=1, gui=2, stamp="2026-12-01T10:00:08Z")
jw.poll_status()
rows = mine(lines())
check("bit 27 going off is written", len(rows) == 4 and rows[3].get("HudAnalysis") is False, rows)
status(flags=(1 << 26) | (1 << 3), fire=1, gui=2, stamp="2026-12-01T10:00:09Z")
jw.poll_status()
check("another flag changing writes nothing", len(mine(lines())) == 4, lines())
blob = json.dumps(lines())
check("no position, credits or fuel in a line", not any(w in blob for w in ("Balance", "Latitude", "Fuel")), blob)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
