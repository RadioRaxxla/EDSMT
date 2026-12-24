"""1.204: how many minutes each rig has been down.

    python tests/test_1204_rigminutes.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rigminutes-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import edsmt as APP       # noqa: E402
import refcard as RC      # noqa: E402
import rigcharge as RCH   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


NOW = time.time()

print("\n-- the count and its words --")
check("whole minutes since it went down", RCH.down_minutes({"at": NOW - 389}, NOW) == 6)
check("just down is 0", RCH.down_minutes({"at": NOW}, NOW) == 0)
check("not known, junk or a clock put back is None",
      [RCH.down_minutes(r, NOW) for r in ({}, None, {"at": "x"}, {"at": NOW + 60})] == [None] * 4)
check("said in minutes, then hours", [RCH.down_text(n) for n in (0, 6, 59, 60, 125, None)]
      == ["0 min", "6 min", "59 min", "1 h 00", "2 h 05", ""])

print("\n-- the reference card --")
rigs = {"rigs": [{"n": 1, "label": "1", "range_m": 120.0, "bearing": 181.0, "down_min": 6},
                 {"n": 2, "label": "2", "range_m": 80.0, "bearing": 10.0}]}
lines = [line for line in RC.sections([], {}, rigs) if line[0] == RC.ROW]
check("a rig line says its minutes first", lines[0][2] == "6 min  120m  181", lines)
check("one with no time known reads as before", lines[1][2] == "80m  010", lines)

print("\n-- the rigs line on the main window --")


class Note:
    def __init__(self):
        self.said = []

    def configure(self, **kw):
        self.said.append(kw["text"])


class App:
    refresh_rigs_note = APP.EDSMT.refresh_rigs_note
    rig_minutes_tick = APP.EDSMT.rig_minutes_tick

    def __init__(self):
        self.rigs_note = Note()
        self.rigs_at = {"system": "Ega", "body": "Ega 1", "rigs": [
            {"n": 1, "at": NOW - 370, "commodity": "Iridium", "t": 4},
            {"n": 2, "at": NOW - 65, "commodity": "Osmium"}]}

    def _rigs_here(self):
        return list(self.rigs_at["rigs"])

    def _driving_rhino(self):
        return None

    def _other_note(self, rig):
        return ""

    def rig_label(self, rig):
        return str(rig["n"])

    def rigs_hint(self):
        return "no rigs"


app = App()
app.rig_minutes_tick(NOW)
check("each rig with its minutes", "1 Iridium 4/11 down 6 min, 2 Osmium 0/11 down 1 min" in app.rigs_note.said[-1],
      app.rigs_note.said)
app.rig_minutes_tick(NOW + 1)
check("not written again in the same minute", len(app.rigs_note.said) == 1, app.rigs_note.said)
app.rig_minutes_tick(NOW + 60)
check("written again when one moves on", len(app.rigs_note.said) == 2, app.rigs_note.said)
app.rigs_at["rigs"] = []
app.rig_minutes_tick(NOW + 61)
check("and when they are up", app.rigs_note.said[-1] == "no rigs", app.rigs_note.said)
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the app's tick asks, and the overlay is handed the minutes",
      source.count("self.rig_minutes_tick()") == 1 and '"down_min": RCH.down_minutes(rig, clock)' in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
