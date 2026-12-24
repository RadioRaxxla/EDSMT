"""1.204 (row 752): a deposit keeps how its ground drives.

    python tests/test_1204_terrain.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-terrain-")

import survey as SV  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


check("the records have a terrain column", "terrain" in SV.DEPOSIT_FIELDS)
check("the choices are named", SV.TERRAIN_TIERS == ["Easy", "Slow", "Rough", "Not drivable"], SV.TERRAIN_TIERS)
folder = tempfile.mkdtemp(prefix="edsmt-terrain-store-")
store = SV.Survey(folder)
row = store.add_deposit(system="Sol", body="Mars 1", location="1", commodity="Gold")
check("a new deposit has none", not row.get("terrain"))
store.update_deposit(row["id"], terrain="Rough")
again = SV.Survey(folder)
got = next(d for d in again.deposits if d["id"] == row["id"])
check("the terrain is kept after a restart", got.get("terrain") == "Rough", got)

src = open(os.path.join(os.path.dirname(HERE), "edsmt.py"), encoding="utf-8").read()
check("the editor asks for it", '"terrain", "Terrain"' in src)
check("the deposit's details say it", 'lines.append("terrain: %s"' in src)

print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
