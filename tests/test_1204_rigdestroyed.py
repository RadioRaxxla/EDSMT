"""1.204 (row 820): a destroyed rig's warning says how to stop it.

The game cannot pick up a destroyed rig; EDSMT can mark any rig up. The
rule: every rig warning says how to clear it for a rig that is not coming
back. It applies to: the TOO FAR warning and the LAST WARNING.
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


words = A.too_far_words("3", 1450.0, 271.4, "Alt+Shift+6")
check("still opens as it always did", words.startswith("TOO FAR FROM RIG 3 - "), words)
check("it says why: the game destroys a rig at 5 km", "The game destroys a rig at 5 km." in words, words)
check("names the pick-up key", "Alt+Shift+6" in words, words)
check("and the map's Pick it up", "Pick it up" in words, words)
check("bearing kept", "bearing 271" in words, words)
src = open(os.path.join(os.path.dirname(HERE), "edsmt.py"), encoding="utf-8").read()
check("the warning uses it", "self.say(too_far_words(" in src)
check("the last warning says it too", "Already destroyed?" in src)

print("FAILURES: %d" % len(FAILURES))
if FAILURES:
    sys.exit(1)
print("Everything passed.")
