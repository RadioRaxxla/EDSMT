"""1.202: a key for each of the second Rhino's rigs, and a Rhino cannot collect
the other's.

From play: "Keybinds for rig 1-6 and then second rhino 1-6 need changing, like
alt 4 5 6 7 8 9 and left shift alt 456789. Also rhino 1 can not collect rhino
2's rigs and vice versa."

The first Rhino driven is A and the second B. Alt+4 to Alt+9 and the AltGr keys
act on Rhino A's rigs, the same keys with Shift on Rhino B's, whichever Rhino
is being driven. A rig of the other Rhino is listed after this Rhino's own, says
whose it is, and marking it up from here asks for a second press.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_rigkeys.py
"""
import faulthandler
import io
import math
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "stubs"))
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rigkeys1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import _ctkstub  # noqa: E402,F401
import edsmt as A     # noqa: E402
import journal as JN  # noqa: E402
import inputdev as IND  # noqa: E402
import overlay as OV  # noqa: E402
import rigkeys as RK  # noqa: E402
import sitewalk as SW  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


R = 1_800_000.0
HOME = (30.24, -172.67)
SYS, BODY = "Test Sector AB-C d1", "Test Sector AB-C d1 2 e"


def dest(lat, lon, bearing, metres):
    p1, l1, th, d = math.radians(lat), math.radians(lon), math.radians(bearing), metres / R
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(th))
    l2 = l1 + math.atan2(math.sin(th) * math.sin(d) * math.cos(p1),
                         math.cos(d) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), math.degrees(l2)


class State:
    def __init__(self, lat, lon, rhino=98, in_rhino=True, ids=(98, 99)):
        self.lat, self.lon, self.heading = lat, lon, 0.0
        self.radius_m = R
        self.has_position = True
        self.rhino = rhino
        self.in_rhino = in_rhino
        self.in_srv = in_rhino
        self.game_started = None
        self.rhino_ids = list(ids)

    def current_rhino(self):
        return self.rhino


def probe(ids=(98, 99)):
    app = A.EDSMT.__new__(A.EDSMT)
    app.said, app.flashed, app.events = [], [], []
    app.say = lambda t, c=None: app.said.append((t, c))
    app.flash = lambda *a, **k: app.flashed.append(a)
    app.settings = dict(A.DEFAULT_SETTINGS, rig_warn_m=1000, rig_warn_sound=False)
    app.where = (SYS, BODY)
    app.here = lambda: app.where
    app.redraw = lambda: None
    app.sound_alarm = lambda: None
    app.rig_event = lambda what, n=None: app.events.append((what, n))
    app.rigs_at, app._rigs_warned = None, False
    app.game = State(*HOME, ids=ids)
    return app


def labels(app, rigs=None):
    return [app.rig_label(r) for r in (rigs if rigs is not None else app.rigs_at["rigs"])]


print("== the defaults ==")
check("rig down for Rhino A is Alt+4 to Alt+9",
      [OV.WORK_KEYS["hotkey_rig%d" % n] for n in range(1, 7)] == ["ALT+%d" % d for d in range(4, 10)])
check("rig down for Rhino B is Shift+Alt+4 to Shift+Alt+9",
      [OV.WORK_KEYS["hotkey_rigB%d" % n] for n in range(1, 7)]
      == ["SHIFT+ALT+%d" % d for d in range(4, 10)])
check("rig up keeps its key for A and gains Shift + that key for B",
      [OV.WORK_KEYS["hotkey_rig%dup" % n] for n in range(1, 7)] == ["CTRL+ALT+%d" % d for d in range(4, 10)]
      and [OV.WORK_KEYS["hotkey_rigB%dup" % n] for n in range(1, 7)]
      == ["SHIFT+CTRL+ALT+%d" % d for d in range(4, 10)])
check("the app's defaults carry them", all(A.DEFAULT_SETTINGS.get(n) == OV.WORK_KEYS[n]
                                          for n in RK.setting_names()), RK.setting_names())
check("every one is a key the hotkey layer can register",
      all(A.parse_binding(OV.WORK_KEYS[n]) is not None for n in RK.setting_names()))
allkeys = [v for k, v in A.DEFAULT_SETTINGS.items()
           if k.startswith("hotkey_") and isinstance(v, str) and v]
check("no two actions share a default key", len(set(allkeys)) == len(allkeys))
wanted = A.EDSMT.wanted_hotkeys(A.DEFAULT_SETTINGS)
check("all twelve of B's are registered, with Shift",
      all(wanted.get("rigB%d" % n) == "SHIFT+ALT+%d" % (n + 3)
          and wanted.get("rigB%dup" % n) == "SHIFT+CTRL+ALT+%d" % (n + 3) for n in range(1, 7)), wanted)
check("A's are still registered as they were",
      all(wanted.get("rig%d" % n) == "ALT+%d" % (n + 3) for n in range(1, 7)))
check("Shift is a modifier the hotkey layer takes",
      A.parse_binding("SHIFT+ALT+4") == (A.MOD_SHIFT | A.MOD_ALT, A.VK["4"])
      and A.parse_binding("SHIFT+CTRL+ALT+4")[0] == A.MOD_SHIFT | A.MOD_CONTROL | A.MOD_ALT)
OV._ALTGR["on"] = True
check("written as a person reads them, in Settings and the guide",
      A.key_text("SHIFT+ALT+4") == "Shift+Alt+4" and A.key_text("SHIFT+CTRL+ALT+4") == "Shift+AltGr+4"
      and OV.rig_keys_words(A.DEFAULT_SETTINGS, second=True) == "Shift+Alt+4-9"
      and OV.rig_keys_words(A.DEFAULT_SETTINGS, up=True, second=True) == "Shift+AltGr+4-9",
      (OV.rig_keys_words(A.DEFAULT_SETTINGS, second=True),
       OV.rig_keys_words(A.DEFAULT_SETTINGS, up=True, second=True)))
OV._ALTGR.clear()
check("a joystick button can be given to each",
      all(a in IND.JOY_ACTIONS for a in RK.actions("B") + RK.actions("B", up=True)))

print("== the journal keeps the Rhinos in the order they were driven ==")
import json  # noqa: E402
folder = os.path.join(TMP, "journals")
os.makedirs(folder, exist_ok=True)
launch = lambda n, rid: {"timestamp": "2026-10-01T00:%02d:00Z" % n, "event": "LaunchSRV", "ID": rid,
                         "SRVType": "mev_rhino", "SRVType_Localised": "SRV Rhino", "Loadout": "starter"}
dock = lambda n, rid: {"timestamp": "2026-10-01T00:%02d:00Z" % n, "event": "DockSRV", "ID": rid,
                       "SRVType": "mev_rhino", "SRVType_Localised": "SRV Rhino"}
with open(os.path.join(folder, "Journal.2026-10-01T000000.01.log"), "w", encoding="utf-8") as fh:
    for ev in ({"timestamp": "2026-10-01T00:00:00Z", "event": "Commander", "Name": "Raxxla One"},
               launch(1, 98), dock(2, 98), launch(3, 99), dock(4, 99), launch(5, 98)):
        fh.write(json.dumps(ev) + "\n")
reader = JN.JournalWatcher(folder)
reader.poll()
check("Rhino 98 is first and 99 second, and 98 again is not a third",
      reader.rhino_ids == [98, 99], reader.rhino_ids)

print("== they reach the right Rhino through the replaceable hotkey object ==")
class FakeKeys:
    def __init__(self, queue):
        self.queue = list(queue)

    def drain(self):
        out, self.queue = self.queue, []
        return out


app = probe()
ran = []
app.drop_rigs = lambda n=None, which=None: ran.append(("down", n, which))
app.rig_up = lambda n, which=None: ran.append(("up", n, which))
app.hotkeys = FakeKeys(["rig1", "rigB1", "rig6up", "rigB6up", "rigB3"])
app.flash_said = lambda: None
app.trouble = lambda *a, **k: ran.append(("trouble", a))
try:
    app.run_hotkeys()
except Exception as exc:     # noqa: BLE001
    check("run_hotkeys ran", False, exc)
check("each key runs its own Rhino's rig",
      ran == [("down", 1, "A"), ("down", 1, "B"), ("up", 6, "A"), ("up", 6, "B"), ("down", 3, "B")], ran)

print("== A's keys and B's keys, whichever Rhino is driven ==")
app = probe()
for n in (1, 2):
    app.game = State(*dest(HOME[0], HOME[1], 0, 60 * n), rhino=98)
    app.drop_rigs(n, "A")
for n in (1, 2):
    app.game = State(*dest(HOME[0], HOME[1], 180, 60 * n), rhino=99)
    app.drop_rigs(n, "B")
check("A's two and B's two, lettered A1 A2 B1 B2", labels(app) == ["A1", "A2", "B1", "B2"], labels(app))
check("each belongs to its own Rhino",
      [r["srv"] for r in app.rigs_at["rigs"]] == ["98", "98", "99", "99"],
      [r["srv"] for r in app.rigs_at["rigs"]])
# Driving B, press A's rig 3 down: it is A's.
app.game = State(*dest(HOME[0], HOME[1], 90, 300), rhino=99)
app.drop_rigs(3, "A")
check("A's key drops Rhino A's rig while B is driven",
      any(r["n"] == 3 and r["srv"] == "98" for r in app.rigs_at["rigs"]), app.rigs_at["rigs"])
# Driving A, B's key marks B's rig up only after a second press.
app.game = State(*HOME, rhino=98)
app.said[:] = []
app.rig_up(1, "B")
check("B's rig 1 up from inside Rhino A asks for a second press, with the line",
      any(r["n"] == 1 and r["srv"] == "99" for r in app.rigs_at["rigs"])
      and "Rhino B's - only Rhino B can collect it" in app.said[-1][0]
      and "again" in app.said[-1][0], app.said[-1])
app.rig_up(1, "B")
check("the second press marks it up",
      not any(r["n"] == 1 and r["srv"] == "99" for r in app.rigs_at["rigs"]), labels(app))
app.said[:] = []
app.rig_up(1, "A")
check("A's own rig 1 up from inside Rhino A needs one press",
      not any(r["n"] == 1 and r["srv"] == "98" for r in app.rigs_at["rigs"]), labels(app))
check("and does not touch B's rig 2", any(r["n"] == 2 and r["srv"] == "99" for r in app.rigs_at["rigs"]))
# Press for B's rig 2, then A's, then B's again: the pair must match.
app = probe()
for n in (1, 2):
    app.game = State(*dest(HOME[0], HOME[1], 0, 60 * n), rhino=98)
    app.drop_rigs(n, "A")
    app.game = State(*dest(HOME[0], HOME[1], 180, 60 * n), rhino=99)
    app.drop_rigs(n, "B")
app.game = State(*HOME, rhino=98)
app.rig_up(1, "B")
app.rig_up(2, "B")
check("a second press must be the same rig: B2 after B1 asks again",
      sum(1 for r in app.rigs_at["rigs"] if r["srv"] == "99") == 2, labels(app))
app.rig_up(2, "B")
check("and then B2 goes", sum(1 for r in app.rigs_at["rigs"] if r["srv"] == "99") == 1, labels(app))
app.game = State(*HOME, rhino=99)
app.rig_up(1, "B")
check("from inside Rhino B its own rig is one press", not any(r["srv"] == "99" for r in app.rigs_at["rigs"]),
      labels(app))
app = probe()
app.game = State(*dest(HOME[0], HOME[1], 0, 60), rhino=98)
app.drop_rigs(1, "A")
app.game = State(*dest(HOME[0], HOME[1], 180, 60), rhino=99)
app.drop_rigs(1, "B")
app.game = State(*HOME, rhino=98, in_rhino=False)
app.rig_up(1, "B")
check("on foot nobody is driving, so nothing is asked twice",
      not any(r["srv"] == "99" for r in app.rigs_at["rigs"]), labels(app))

print("== only one Rhino ever launched: nothing changes ==")
app = probe(ids=(98,))
app.game = State(*HOME, rhino=98, ids=(98,))
app.drop_rigs(1, "A")
app.drop_rigs(2, "A")
check("A's keys drop plain 1 and 2", labels(app) == ["1", "2"], labels(app))
app.said[:] = []
app.drop_rigs(1, "B")
check("B's key says there is no second Rhino and drops nothing",
      labels(app) == ["1", "2"] and "second Rhino" in app.said[-1][0], app.said[-1])
app.rig_up(1, "B")
check("B's up key says so too", labels(app) == ["1", "2"] and "second Rhino" in app.said[-1][0], app.said[-1])
app.rig_up(1, "A")
check("A's up key picks rig 1 up with no second press", labels(app) == ["2"], labels(app))
app = probe(ids=())
app.game = State(*HOME, rhino=None, ids=())
app.drop_rigs(1, "A")
check("a journal that names no Rhino still takes A's key", labels(app) == ["1"], labels(app))

print("== the list puts this Rhino's rigs first and names the other's ==")
app = probe()
for n in (1, 2):
    app.game = State(*dest(HOME[0], HOME[1], 0, 60 * n), rhino=98)
    app.drop_rigs(n, "A")
    app.game = State(*dest(HOME[0], HOME[1], 180, 60 * n), rhino=99)
    app.drop_rigs(n, "B")
note = []
app.rigs_note = type("N", (), {"configure": lambda self, **kw: note.append(kw["text"])})()
app.game = State(*HOME, rhino=99)
app.refresh_rigs_note()
check("driving B: B1 B2 come before A1 A2, and A's are marked",
      note and note[-1].index("B1") < note[-1].index("A1")
      and "Rhino A's - only Rhino A can collect it" in note[-1]
      and "Rhino B's - only Rhino B can collect it" not in note[-1], note)
app.game = State(*HOME, rhino=98)
app.refresh_rigs_note()
check("driving A: A first, B's marked",
      note[-1].index("A1") < note[-1].index("B1")
      and "Rhino B's - only Rhino B can collect it" in note[-1], note[-1])
app.game = State(*HOME, rhino=98, in_rhino=False)
app.refresh_rigs_note()
check("on foot nothing is marked", "only Rhino" not in note[-1], note[-1])
two = [{"n": 1, "srv": "99"}, {"n": 1, "srv": "98"}, {"n": 2, "srv": "99"}]
check("the pure ordering keeps each side's order",
      [(r["srv"], r["n"]) for r in RK.pickup_order(two, "98")] == [("98", 1), ("99", 1), ("99", 2)])
# The COLLECT RIG cue never tells this Rhino to collect the other's.
app.game = State(*dest(HOME[0], HOME[1], 180, 63), rhino=98)
for r in app.rigs_at["rigs"]:
    r["at"] = time.time() - 600
cue = app.rig_cue(app.game)
check("beside Rhino B's rig, in Rhino A: not COLLECT RIG, but whose it is",
      cue and "COLLECT RIG" not in cue["text"] and "Rhino B's - only Rhino B can collect it" in cue["text"],
      cue)
app.game = State(*dest(HOME[0], HOME[1], 180, 63), rhino=99)
cue = app.rig_cue(app.game)
check("the same rig, in Rhino B: COLLECT RIG", cue and cue["text"].startswith("COLLECT RIG B1"), cue)

print("== settings from before: the new keys come once, with one line ==")
saved = {"hotkey_defaults": 5, "asked_to_share": True}
merged = A.upgrade_hotkeys({**A.DEFAULT_SETTINGS, **saved}, saved)
del A.SETTINGS_NOTICE[:]
merged = A.upgrade_hotkeys({**A.DEFAULT_SETTINGS, **saved}, saved)
check("a file on the old defaults gets B's twelve keys",
      all(merged[n] == OV.WORK_KEYS[n] for n in RK.setting_names()), [merged[n] for n in RK.setting_names()])
check("with one line saying so", len(A.SETTINGS_NOTICE) == 1 and "second Rhino" in A.SETTINGS_NOTICE[0],
      A.SETTINGS_NOTICE)
check("and the file is now on the new level", merged["hotkey_defaults"] == A.KEYS_LEVEL == 6)
again = A.upgrade_hotkeys({**A.DEFAULT_SETTINGS, **merged}, merged)
del A.SETTINGS_NOTICE[:]
again = A.upgrade_hotkeys({**A.DEFAULT_SETTINGS, **merged}, merged)
check("a second start says nothing", not A.SETTINGS_NOTICE, A.SETTINGS_NOTICE)
mine = {"hotkey_defaults": 5, "hotkey_rig1": "F5", "hotkey_rig2up": "CTRL+F6", "hotkey_rig3": ""}
del A.SETTINGS_NOTICE[:]
merged = A.upgrade_hotkeys({**A.DEFAULT_SETTINGS, **mine}, mine)
check("keys somebody changed are kept, even blank",
      merged["hotkey_rig1"] == "F5" and merged["hotkey_rig2up"] == "CTRL+F6" and merged["hotkey_rig3"] == "",
      (merged["hotkey_rig1"], merged["hotkey_rig2up"], merged["hotkey_rig3"]))
taken = {"hotkey_defaults": 5, "hotkey_lock": "SHIFT+ALT+4"}
merged = A.upgrade_hotkeys({**A.DEFAULT_SETTINGS, **taken}, taken)
check("a B key already on something set by hand is not doubled",
      merged["hotkey_rigB1"] == "" and merged["hotkey_lock"] == "SHIFT+ALT+4"
      and merged["hotkey_rigB2"] == "SHIFT+ALT+5", (merged["hotkey_rigB1"], merged["hotkey_lock"]))
fresh = A.upgrade_hotkeys(dict(A.DEFAULT_SETTINGS), {})
del A.SETTINGS_NOTICE[:]
fresh = A.upgrade_hotkeys(dict(A.DEFAULT_SETTINGS), {})
check("a fresh install is told nothing", not A.SETTINGS_NOTICE)
old = {"hotkey_deposit": "F10", "hotkey_location": "F9", "hotkey_rigs": "", "hotkey_border": ""}
merged = A.upgrade_hotkeys({**A.DEFAULT_SETTINGS, **old}, old)
check("a much older file reaches the same place",
      merged["hotkey_rigB1"] == "SHIFT+ALT+4" and merged["hotkey_rig1"] == "ALT+4")

print("== the words ==")
down = next(s for s in SW.STEPS if "putting" in s.heading.lower())
pick = next(s for s in SW.STEPS if "picking" in s.heading.lower())
check("the walk-through names B's down keys", "Shift+Alt+4 to Shift+Alt+9" in down.press, down.press)
check("and B's up keys, and says a Rhino collects only its own",
      "Shift+AltGr+4 to Shift+AltGr+9" in pick.press and "only its own" in pick.does
      and "second press" in pick.press, (pick.does, pick.press))
guide = read("docs", "GUIDE.md")
check("the guide has the same words", "Shift+Alt+4 to Shift+Alt+9" in guide
      and "Shift+AltGr+4 to Shift+AltGr+9" in guide)
src = read("edsmt.py")
check("Settings has a row for each of B's keys",
      'rows += [("hotkey_rigB%d" % n, "Second Rhino: rig %d down" % n)' in src
      and 'rows += [("hotkey_rigB%dup" % n, "Second Rhino: rig %d up" % n)' in src)
check("the hotkey layer registers Shift+Alt, not a Left Shift of its own: it cannot tell the two Shifts apart",
      "RegisterHotKey" in src and "VK_LSHIFT" not in src and "0xA0" not in src.split("class Hotkeys")[1][:6000])
check("run_all.py lists this check", "test_1202_rigkeys.py" in read("tests", "run_all.py"))
check("the changelog has it", "second Rhino" in read("CHANGELOG.md").split("## 1.201")[0].lower() or
      "second rhino" in read("CHANGELOG.md").lower().split("## 1.201")[0])

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
