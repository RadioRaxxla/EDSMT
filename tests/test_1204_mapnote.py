"""1.204: a deposit's own note is read on the map beside its label.

    python tests/test_1204_mapnote.py
"""
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-mapnote-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import survey as SV  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  " + repr(extra)) if (extra and not ok) else ""))
    if not ok:
        fails += 1


check("no note, nothing", SV.own_note_text("") == "" and SV.own_note_text(None) == "")
check("stamps are not read out", SV.own_note_text(SV.stamp_note("", "Mined")) == "")
check("their line is", SV.own_note_text("North rim, steep drop") == "North rim, steep drop")
check("the first of theirs among stamps",
      SV.own_note_text(SV.stamp_note("Park on the east side\nSecond line", "Mined")) == "Park on the east side")
long = SV.own_note_text("x" * 100, limit=20)
check("a long one is cut short", len(long) == 20 and long.endswith("..."), long)

with io.open(os.path.join(REPO, "edsmt.py"), "r", encoding="utf-8") as handle:
    source = handle.read()
check("the map label carries it", 'SV.own_note_text(item["deposit"].get("notes"))' in source)

print("\nFAILURES: %d" % fails)
sys.exit(1 if fails else 0)
