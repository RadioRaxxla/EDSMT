"""1.204: as the Rhino goes out, a line on screen about the ship's pips.

Shown on the first Rhino launch after EDSMT starts and never again in that
run, not without a launch, and never spoken. Made-up journal lines.

    python tests/test_1204_syspips.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-syspips-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import voicecues as VC    # noqa: E402
import edsmt as APP       # noqa: E402

LINE = ("Before you drive off: four pips to SYS on the ship keeps its shields "
        "strongest while it waits.")
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


START = time.time()


def ev(name, at=0, **kw):
    out = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(START + at)), "event": name}
    out.update(kw)
    return out


def launch(at=0, **kw):
    kw.setdefault("SRVType", "mev_rhino")
    kw.setdefault("PlayerControlled", True)
    return ev("LaunchSRV", at, **kw)


class Watcher:
    def __init__(self):
        self.events, self.flags, self.system, self.body = [], 0, "Ega", "Ega 1"

    def take_voice_events(self):
        out, self.events = self.events, []
        return out


class App:
    follow_cues = APP.EDSMT.follow_cues
    tell_ship_pips = getattr(APP.EDSMT, "tell_ship_pips", None)

    def __init__(self, **settings):
        self.watcher, self.cues = Watcher(), VC.Cues(seed=1)
        self.settings = settings
        self.said, self.flashed, self.spoken, self.alarms = [], [], [], 0

    def say(self, text, colour=None):
        self.said.append(text)

    def flash(self, title, detail="", colour=None):
        self.flashed.append((title, detail))

    def sound_alarm(self):
        self.alarms += 1

    def speak(self, *a, **k):
        self.spoken.append(a)

    def packs_allowed(self):
        return True

    def tell_ship_left(self, event):
        return False

    def run(self, first, last, *events):
        """Ticks from `first` to `last` seconds; `events` arrive on the first."""
        self.watcher.events = list(events)
        for at in range(first, last + 1):
            self.follow_cues(START + at)

    def told(self):
        return [s for s in self.said if "pips" in s]


TOUCH = ev("Touchdown", PlayerControlled=True)
# Everything that could make a voice speak is on: supporter voice, reminders.
ON = {"voice_mode": True, "voice_theme": "celestia", "voice_pack_hints": True,
      "voice_detail": "normal", "rig_warn_sound": True}

print("\n-- the first launch and the second --")
app = App(**ON)
app.run(0, 3, TOUCH)
check("landed, no launch: nothing", not app.told(), app.said)
app.run(4, 20, launch(4))
check("the first Rhino launch shows the line, once", app.told() == [LINE], app.said)
check("over the game too, once", len(app.flashed) == 1 and "SYS" in app.flashed[0][1], app.flashed)
check("the flash fits its box", app.flashed and len(app.flashed[0][0]) <= 40
      and len(app.flashed[0][1]) <= 64, app.flashed)
check("nothing is spoken for it and no alarm", not app.spoken and not app.alarms, (app.spoken, app.alarms))
app.run(21, 25, ev("DockSRV", 21, SRVType="mev_rhino", PlayerControlled=True))
app.run(30, 50, launch(30))
check("not shown on the second launch", app.told() == [LINE] and len(app.flashed) == 1, app.said)

print("\n-- the voice switched off --")
quiet = App()
quiet.run(0, 20, launch(0))
check("shown with no voice at all, with no Touchdown seen", quiet.told() == [LINE], quiet.said)
check("and nothing spoken", not quiet.spoken, quiet.spoken)

print("\n-- when there is nothing to say --")
for label, events in (
        ("no launch in the session", [TOUCH, ev("Disembark"), ev("Liftoff", PlayerControlled=True)]),
        ("another SRV, not a Rhino", [TOUCH, launch(SRVType="testbuggy")]),
        ("a crewmate's Rhino", [TOUCH, launch(PlayerControlled=False)]),
        ("the ship already sent away", [ev("Liftoff", PlayerControlled=False), launch()]),
        ("dismissed straight after the launch", [TOUCH, launch(), ev("Liftoff", PlayerControlled=False)]),
        ("back aboard straight after the launch", [TOUCH, launch(), ev("DockSRV", PlayerControlled=True)]),
        ("lost straight after the launch", [TOUCH, launch(), ev("SRVDestroyed")]),
        ("ship under fire straight after: the warning speaks for itself",
         [TOUCH, launch(), ev("UnderAttack", Target="Mothership")])):
    other = App(**ON)
    other.run(0, 20, *events)
    check(label + ": not shown", not other.told(), other.said)

old = App()
old.run(0, 20, launch(-3600))
check("a launch read back from earlier: not shown", not old.told(), old.said)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
