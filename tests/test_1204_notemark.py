"""1.204: a deposit's row says "note" when the commander wrote one."""
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-note-")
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


check("no notes, no mark", not SV.own_note("") and not SV.own_note(None))
check("a line they wrote is a note", SV.own_note("North rim, steep drop"))
stamped = SV.stamp_note("", "Mined")
check("a line the app stamped is not", not SV.own_note(stamped), stamped)
check("a stamped check is not", not SV.own_note(SV.stamp_note(stamped, "Checked: still there")))
check("an import's first line is not", not SV.own_note("imported from sites.csv 01/12/2026 10:00"))
check("a pasted find's first line is not", not SV.own_note("Pasted from a shared line"))
check("their line among stamps still counts", SV.own_note(SV.stamp_note("Park on the east side", "Mined")))
check("blank lines do not count", not SV.own_note("\n  \n" + stamped))

with io.open(os.path.join(REPO, "edsmt.py"), "r", encoding="utf-8") as handle:
    source = handle.read()
start = source.index("def refresh_deposits(self):")
body = source[start:source.index("def _show_shared(", start)]
check("the list of deposits uses it", "SV.own_note(row.get(\"notes\"))" in body)
check("and says so in a plain word", "bits.append(\"note\")" in body)

print("Everything passed." if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
