"""1.204: three recorded Basic lines are now said - the nearest mining
location, how many there are, and the old session's rigs cleared.

    python tests/test_1204_voicemoments.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-voicemoments-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import voicemoments as VM  # noqa: E402
import voice as VO         # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- when each is due --")
rigs = [{"at": 100.0}, {"at": 120.0}]
check("rigs all older than the log-in are the last session's", VM.from_last_session(rigs, 1000.0))
check("one rig placed after the log-in is not", not VM.from_last_session(rigs + [{"at": 1100.0}], 1000.0))
check("no rigs, or no start time, is not", not VM.from_last_session([], 1000.0)
      and not VM.from_last_session(rigs, None))
steps = VM.touchdown_voice("4", 6, False)
check("a touchdown says the nearest, then the count",
      steps == [("line", "touchdown_hint"), ("number", 4), ("number", 6), ("line", "locations_on_body")], steps)
check("the count is said once for a body",
      VM.touchdown_voice("5", 6, True) == [("line", "touchdown_hint"), ("number", 5)])
check("nothing detected says no count", ("line", "locations_on_body") not in VM.touchdown_voice("", 0, False))

print("\n-- the voice lines are the ones recorded --")
for key in ("touchdown_hint", "locations_on_body", "rigs_cleared_relog"):
    check("%s is a Basic line" % key, key in VO.LINES)

print("\n-- the window says them --")


class Speaker:
    def __init__(self):
        self.words, self.numbers = [], True

    def can_say_number(self, number, theme):
        return self.numbers

    def say_number(self, number, theme, place=None, detail=None):
        self.words.append(str(number))
        return True


class Game:
    game_started = 1000.0

    def mining_signals(self):
        return 3


class Fake:
    say_touchdown = APP.EDSMT.say_touchdown
    follow_touchdown = APP.EDSMT.follow_touchdown
    rigs_up = APP.EDSMT.rigs_up

    def __init__(self):
        self.lines, self.settings = [], {"voice_mode": True, "voice_theme": "windows"}
        self.voice, self.game = Speaker(), Game()
        self.rigs_at, self.said = None, []
        self.store = type("S", (), {"locations_on": lambda s, a, b: []})()

    def here(self):
        return ("Sol", "Earth 1")

    def voice_detail_now(self):
        return "short"

    def speak(self, line, **kw):
        self.lines.append(line)
        return True

    def say(self, text, colour=None):
        self.said.append(text)

    def keep_rig_loads(self, gone, now=None):
        pass

    def signal(self):
        return "1"

    def choose_signal(self, n):
        pass

    def trouble(self, *a):
        pass

    def clear_rig_alarm(self):
        pass

    def _rigs_here(self):
        return list((self.rigs_at or {}).get("rigs") or [])

    def _rhino_now(self):
        return None

    def share_rig_layout(self, rigs):
        pass

    def rig_event(self, name):
        pass

    def refresh_rigs_note(self):
        pass

    def redraw(self):
        pass

    def flash(self, *a):
        pass

    def key(self, name, default):
        return default


app = Fake()
state = type("St", (), {"touchdown_signal": "2", "target_signal": "x", "mining_signals": lambda s: 3})()
app.follow_touchdown(state)
check("touching down says the nearest line", app.lines[:1] == ["touchdown_hint"], app.lines)
check("then how many there are", app.lines[-1:] == ["locations_on_body"], app.lines)
check("the numbers are said by a voice that can say them", app.voice.words == ["2", "3"], app.voice.words)
quiet = Fake()
quiet.voice.numbers = False
quiet.follow_touchdown(state)
check("a voice with no numbers leaves the nearest out: never half a line",
      quiet.lines == ["locations_on_body"] and quiet.voice.words == [], (quiet.lines, quiet.voice.words))
state.touchdown_signal = "3"
app.lines.clear()
app.follow_touchdown(state)
check("a second touchdown on the same body does not recount", app.lines == ["touchdown_hint"], app.lines)

old = Fake()
old.rigs_at = {"rigs": [{"at": 100.0, "n": 1}]}
old.rigs_up()
check("clearing last session's rigs says the relog line", old.lines == ["rigs_cleared_relog"], old.lines)
new = Fake()
new.rigs_at = {"rigs": [{"at": 2000.0, "n": 1}]}
new.rigs_up()
check("clearing this session's rigs says the usual line", new.lines == ["rigs_all_up"], new.lines)

print("\n-- next pin --")
check("the plan moving on from a said pin says Next pin", VM.next_pin_due("pin:1", "pin:2", None))
check("not said twice for the same pin", not VM.next_pin_due("pin:1", "pin:2", "pin:2"))
check("not while still on the pin just said, or before any", not VM.next_pin_due("pin:1", "pin:1", None)
      and not VM.next_pin_due(None, "pin:1", None))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
