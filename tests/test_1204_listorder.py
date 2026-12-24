"""1.204: the main window lists a signal's deposits in the Sites window's order."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-order-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmt as A  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  " + repr(extra)) if (extra and not ok) else ""))
    if not ok:
        fails += 1


class Fake:
    store = object()
    troubles = []

    def golden_radius(self):
        return 1250.0

    def trouble(self, what, exc):
        self.troubles.append(what)


rows = [{"id": "a", "rigs": 1}, {"id": "b", "rigs": 6}, {"id": "c", "rigs": 3}, {"id": "new", "rigs": 0}]
real = A.STR.deposits
try:
    A.STR.deposits = lambda store, system, body, location=None, **kw: [{"id": "b"}, {"id": "c"}, {"id": "a"}]
    got = A.EDSMT.in_patch_order(Fake(), rows, "Ega", "Ega 1", "1")
    check("the Sites window's order is the list's order", [r["id"] for r in got][:3] == ["b", "c", "a"], got)
    check("a row the Sites window does not list goes last, not lost", got[-1]["id"] == "new" and len(got) == 4, got)
    check("one row is left alone", A.EDSMT.in_patch_order(Fake(), rows[:1], "Ega", "Ega 1", "1") == rows[:1])

    def boom(*args, **kw):
        raise ValueError("no radius")
    A.STR.deposits = boom
    fake = Fake()
    got = A.EDSMT.in_patch_order(fake, rows, "Ega", "Ega 1", "1")
    check("a fault leaves the rows as they were, and is noted", got == rows and fake.troubles == ["Deposit order"], got)
finally:
    A.STR.deposits = real
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as fh:
    src = fh.read()
body = src.split("def refresh_deposits(self", 1)[1].split("\n    def ", 1)[0]
check("the signal's list is put in that order", "self.in_patch_order(rows, system, body, signal)" in body)
print("\nFAILURES: %d" % fails)
sys.exit(1 if fails else 0)
