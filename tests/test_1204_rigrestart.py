"""1.204 (row 818): the pick-up keys still work after a restart.

Rigs marked before a restart carry the Rhino ID of the old game session.
The rule: rigs from a Rhino this session has never seen belong to the
Rhino being driven, when they are all one Rhino's. It applies to: the
pick-up keys (one rig and every rig), the rig-down keys (a rig moved), and
the A/B keys of two Rhinos.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-1204-")

import edsmt as A  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


class Game:
    def __init__(self, now, seen, began=1000.0):
        self.now, self.rhino_ids, self.game_started = now, list(seen), began

    def current_rhino(self):
        return self.now


class Fake:
    _rhino_now = A.EDSMT._rhino_now
    _adopt_rigs = A.EDSMT._adopt_rigs
    _same_rhino = staticmethod(A.EDSMT._same_rhino)

    def __init__(self, rigs, now, seen):
        self.rigs_at = {"system": "Ega", "body": "Ega A 1", "rhinos": ["111"],
                        "rigs": rigs, "placed_all": [dict(r) for r in rigs]}
        self.game = Game(now, seen)


rigs = [{"n": k, "srv": "111", "lat": 0, "lon": 0, "at": 900.0} for k in (1, 5)]
me = Fake([dict(r) for r in rigs], 222, [222])
check("after a restart the old Rhino's rigs become this Rhino's", me._adopt_rigs() is True)
check("rig 5 now answers this Rhino's key",
      any(r["n"] == 5 and me._same_rhino(r, "222") for r in me.rigs_at["rigs"]),
      me.rigs_at["rigs"])
check("the kept history follows", all(r["srv"] == "222" for r in me.rigs_at["placed_all"]))
check("and the Rhino list", me.rigs_at["rhinos"] == ["222"], me.rigs_at["rhinos"])

me = Fake([dict(r) for r in rigs], 222, [111, 222])
check("a Rhino this session knows keeps its rigs (two Rhinos)", me._adopt_rigs() is False)
two = [{"n": 1, "srv": "111"}, {"n": 1, "srv": "333"}]
me = Fake(two, 222, [222])
check("two Rhinos' rigs are left alone", me._adopt_rigs() is False)
me = Fake([dict(r) for r in rigs], 222, [222])
me.game.game_started = 800.0
check("rigs marked this game session are never moved", me._adopt_rigs() is False)
me = Fake([dict(r) for r in rigs], None, [])
check("no Rhino named yet: nothing changes", me._adopt_rigs() is False)

print("FAILURES: %d" % len(FAILURES))
if FAILURES:
    sys.exit(1)
print("Everything passed.")
