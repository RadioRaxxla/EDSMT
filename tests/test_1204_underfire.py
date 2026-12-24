"""1.204: a place where you have come under fire is mentioned when you return.

The journal says nothing about who is about on a surface. It does say when
you are being shot at (UnderAttack), so EDSMT notes the body it happened on,
from your own journal as it happens, and says so once the next time you are
there. Made-up journal lines.

    python tests/test_1204_underfire.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-underfire-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import journal as JN      # noqa: E402
import underfire as UF    # noqa: E402
import voicecues as VC    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def stamp(t=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


def hit(target, when=None):
    return {"timestamp": stamp(when), "event": "UnderAttack", "Target": target}


print("\n-- what counts --")
check("shot at in the SRV counts", UF.hostile(hit("You"), True))
check("the ship shot at while the SRV is out counts", UF.hostile(hit("Mothership"), True))
check("with no SRV out it is not a surface matter", not UF.hostile(hit("You"), False))
check("a fighter does not count", not UF.hostile(hit("Fighter"), True))
check("hull damage alone does not count (it can be a hard landing)",
      not UF.hostile({"event": "HullDamage", "Health": 0.5}, True))
check("an interdiction is in space, not counted", not UF.hostile({"event": "Interdicted"}, True))

print("\n-- the places --")
path = os.path.join(TMP, "under-fire.json")
places = UF.Places(path)
check("nothing is said where nothing has happened", places.arrive("Ega", "Ega 1") == "")
check("noted", places.note("Ega", "Ega 1", "2026-12-09T10:00:00Z") is True)
check("not said for the attack going on now", places.arrive("Ega", "Ega 1") == "")
again = UF.Places(path)
line = again.arrive("ega", "EGA 1")
check("said on the next visit, with the day", "under fire" in line and "9 December 2026" in line, line)
check("no claim of who it was", "pirate" not in line.lower() and "npc" not in line.lower(), line)
check("only once for that place", again.arrive("Ega", "Ega 1") == "")
check("another body is quiet", again.arrive("Ega", "Ega 2") == "")
check("no body, nothing noted or said", again.note("Ega", "", stamp()) is False and again.arrive("Ega", "") == "")
with open(path, "w", encoding="utf-8") as handle:
    handle.write("[broken")
check("a broken file is not a fault", UF.Places(path).arrive("Ega", "Ega 1") == "")

print("\n-- the reader passes the line on --")
folder = os.path.join(TMP, "journal")
os.makedirs(folder)
with open(os.path.join(folder, "Journal.2026-12-22T100000.01.log"), "w", encoding="utf-8") as handle:
    for row in ({"timestamp": stamp(), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
                {"timestamp": stamp(), "event": "Location", "StarSystem": "Ega", "Body": "Ega 1"},
                {"timestamp": stamp(), "event": "ApproachBody", "StarSystem": "Ega", "Body": "Ega 1"},
                hit("You")):
        handle.write(json.dumps(row) + "\n")
reader = JN.JournalWatcher(folder)
for _ in range(3):
    reader.poll()
got = [e.get("event") for e in reader.take_voice_events()]
check("UnderAttack reaches the app", "UnderAttack" in got, got)
check("and the reader knows the body", (reader.system, reader.body) == ("Ega", "Ega 1"), (reader.system, reader.body))

print("\n-- the app --")


class Watcher:
    def __init__(self, events=(), flags=0, system="Ega", body="Ega 1"):
        self.events, self.flags, self.system, self.body = list(events), flags, system, body

    def take_voice_events(self):
        out, self.events = self.events, []
        return out


class App:
    follow_cues = APP.EDSMT.follow_cues

    def __init__(self, watcher, where):
        self.watcher, self.cues, self.settings, self.said = watcher, VC.Cues(), {}, []
        self.under_fire = UF.Places(where)

    def say(self, text, colour=None):
        self.said.append(text)

    def sound_alarm(self):
        pass

    def speak(self, *a, **k):
        return False

    def packs_allowed(self):
        return False


store = os.path.join(TMP, "app.json")
first = App(Watcher([hit("You")], flags=VC.FLAG_IN_SRV), store)
first.follow_cues()
first.follow_cues()
check("on the day, the warning about the past is not said", not [s for s in first.said if "before" in s], first.said)
later = App(Watcher(), store)
for _ in range(3):
    later.follow_cues()
check("next time there it is said, once", len([s for s in later.said if "under fire" in s]) == 1, later.said)
old = os.path.join(TMP, "old.json")
stale = App(Watcher([hit("You", time.time() - 3600)], flags=VC.FLAG_IN_SRV), old)
stale.follow_cues()
check("a line read back from earlier is not noted", not os.path.exists(old))
space = os.path.join(TMP, "space.json")
ship = App(Watcher([hit("You")]), space)
ship.follow_cues()
check("fire with no SRV out is not noted", not os.path.exists(space))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the app keeps the places in its data folder",
      'UF.Places(os.path.join(data_dir(), "under-fire.json"))' in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
