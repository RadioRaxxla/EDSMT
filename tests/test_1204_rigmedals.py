"""1.204 (row 554, rig medals): a spot with 4, 5 or 6 rigs wears a bronze, silver or gold ring.

    python tests/test_1204_rigmedals.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-medals-")

import mapcolour as MCL  # noqa: E402
import mapimage as MI  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


names = {n: (MCL.medal(n) or ("", ""))[0] for n in (0, 1, 3, 4, 5, 6, 7, "5", "", None, "x")}
check("under four rigs earns none", names[0] == names[1] == names[3] == names[""] == names[None] == names["x"] == "", names)
check("four is bronze, five silver, six gold", (names[4], names[5], names[6]) == ("bronze", "silver", "gold"), names)
check("more than six is gold, and text counts", names[7] == "gold" and names["5"] == "silver", names)
rows = [{"id": 1, "commodity": "Gold", "range_m": 100, "bearing": 0, "deposit": {"id": 1, "rigs": "6"}},
        {"id": 2, "commodity": "Gold", "range_m": 300, "bearing": 90, "deposit": {"id": 2, "rigs": "2"}}]
scene = MI.build_scene(rows, anchor=(0.0, 0.0))
medals = {m["id"]: (m["medal"] or ("",))[0] for m in scene["markers"]}
check("the picture carries the medal", medals == {1: "gold", 2: ""}, medals)
src = open(os.path.join(os.path.dirname(HERE), "edsmt.py"), encoding="utf-8").read()
check("the map draws it", 'tags=("medal",)' in src)

print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
