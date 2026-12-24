"""1.204: EDSMT is ready for a map that asks every copy for its key.

Each copy has had a key of its own since 1.10040, and a map that asks for it
turned up three gaps: a find refused for want of a key was dropped, a copy
told "no key today" did not ask again until EDSMT was restarted, and a key
the map had no record of was kept for ever.

Every commander and system here is made up.

    python tests/test_1204_keyready.py
"""
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-keyready-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edonline as EDO    # noqa: E402
import edsmt as APP       # noqa: E402
import installkey as IK   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


OLD, NEW = "o" * 43, "n" * 43
ROW = {"system": "Made Up 1", "planet": "A 2", "type": "Platinum"}
# The map's own words, as the app shows them.
UNKNOWN = ("edsmt.example refused it (HTTP 401): The community map does not know this copy of "
           "EDSMT's key. Ask in the Radio Raxxla Discord.")
NO_KEY = "edsmt.example refused it (HTTP 401): This copy of EDSMT is too old to share with the community map."
WITHDRAWN = "edsmt.example refused it (HTTP 401): This copy of EDSMT can no longer share with the community map."


class RunsNow:
    def submit(self, tag, job):
        try:
            job()
        except Exception:      # noqa: BLE001 - the real worker does the same
            pass


def kept_after(words, key):
    client = EDO.CommunityClient(worker=RunsNow())
    client.configure("", enabled=True, share_name=True)
    client.install_key = key

    def refuse(*_a, **_k):
        raise EDO.Refused(words, 401)
    real, EDO.post_json = EDO.post_json, refuse
    try:
        client.upload("Bea Quarry", [dict(ROW)])
    finally:
        EDO.post_json = real
    return client.take_failed()


print("== a find is never lost for want of a key ==")
check("no key yet: the find is kept and goes later", kept_after(NO_KEY, "") == [ROW])
check("a key the map does not know: kept too", kept_after(UNKNOWN, OLD) == [ROW])
check("a key the map has withdrawn: not kept, it would be refused for ever", kept_after(WITHDRAWN, OLD) == [])

print("== asking again ==")
check("the map's words for a key it does not know", IK.unknown(UNKNOWN))
check("and nothing else reads as that", not any(IK.unknown(x) for x in (NO_KEY, WITHDRAWN, "", None, "HTTP 401")))


def app(key):
    asked, later = [], []
    fake = types.SimpleNamespace(
        community=types.SimpleNamespace(install_key=key, ask_install_key=lambda: asked.append(1) or True),
        after=lambda ms, job: later.append(ms))
    for name in ("ask_install_key", "take_install_key", "replace_install_key"):
        setattr(fake, name, types.MethodType(getattr(APP.EDSMT, name), fake))
    return fake, asked, later


one, asked, later = app("")
check("a copy with no key asks", one.ask_install_key() and asked == [1])
one.take_install_key(False, "edsmt.example refused it (HTTP 429): Too many keys from one address today.")
check("told no: asked again by itself in some hours", later and later[-1] >= IK.RETRY_S * 1000, later)
check("and not before", one.ask_install_key() is False and asked == [1])
two, asked, later = app("")
two.ask_install_key()
two.take_install_key(False, "could not reach edsmt.example: no route")
check("no connection: asked again in minutes, not hours", later and later[-1] <= 10 * 60 * 1000, later)

three, asked, later = app(OLD)
check("a key the map does not know is replaced", three.replace_install_key() and asked == [1])
check("nothing is sent with the old one meanwhile", three.community.install_key == "")
check("once: a map that never knows it is not asked over and over",
      three.replace_install_key() is False and asked == [1])
three.take_install_key(True, json.dumps({"key": NEW}))
check("and the new one is used and kept", three.community.install_key == NEW and IK.load(APP.DATA_DIR) == NEW)

told = []
four = types.SimpleNamespace(
    worker=types.SimpleNamespace(drain=lambda: [(IK.TAG, False, "x"), (EDO.LAYOUT_SHARE_TAG, False, UNKNOWN)]),
    take_install_key=lambda ok, message: None, replace_install_key=lambda: told.append(1))
APP.EDSMT.collect_results(four)
check("any answer that says so sets it off", told == [1], told)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
