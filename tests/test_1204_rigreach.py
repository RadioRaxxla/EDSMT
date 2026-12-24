"""1.204 (row 719): a double-click on a rig's square still reaches 9 px each way.

    python tests/test_1204_rigreach.py
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-rigreach-")

import edsmt as A  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


def double(dx, dy):
    got = []
    me = types.SimpleNamespace(_rig_hits=[(100, 100, "rig-1")], on_edit_rig=got.append,
                               _plan=None, on_edit=None)
    A.PlanView._double_clicked(me, types.SimpleNamespace(x=100 + dx, y=100 + dy))
    return got


check("dead centre opens the rig", double(0, 0) == ["rig-1"])
check("9 px across still opens it", double(9, 0) == ["rig-1"])
check("9 px each way, corner, still opens it", double(-9, 9) == ["rig-1"])
check("10 px across does not", double(10, 0) == [])
check("10 px down does not", double(0, -10) == [])

print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
