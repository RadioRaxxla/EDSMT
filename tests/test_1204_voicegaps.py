"""1.204: a recorded voice with no recording stays silent, and says so.

The voice picked is the only one heard. Where it has no recording:
  - "Still there?" is still asked on screen, over the game and on the
    status line, and no other voice says it;
  - Settings says under Spoken directions which of them the voice can say,
    and greys the switch while it can say none.
The question stays off unless the commander switched it on.

    python tests/test_1204_voicegaps.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-voicegaps-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import voice as VO            # noqa: E402
import voiceblocks as VB      # noqa: E402
import edsmt as APP           # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def pack(theme, idents):
    """A made-up folder of recordings: empty files with the right names."""
    root = tempfile.mkdtemp(prefix="pack-", dir=TMP)
    folder = os.path.join(root, "voice", theme)
    os.makedirs(folder)
    for ident in idents:
        with open(os.path.join(folder, ident + ".wav"), "wb") as handle:
            handle.write(b"RIFF")
    return [root]


DIST = [ident for ident, _w in VB.DISTANCES]
COMPASS = [ident for ident, _w in VB.COMPASS]
CLOCK = [ident for ident, _w in VB.CLOCK]
said = getattr(VO, "directions_said", lambda theme, folders: None)
offered = getattr(VO, "directions_offered", lambda theme, folders: None)
note = getattr(VO, "directions_note", lambda theme, folders: "")

print("\n-- which spoken directions a voice can say --")
none = pack("ship_computer", ["signal_logged"])
check("no distance recordings: neither kind", said("ship_computer", none) == (False, False),
      said("ship_computer", none))
check("so the switch is not offered", offered("ship_computer", none) is False)
check("the note names the voice and says nothing fills in",
      "Ship computer has no recordings" in note("ship_computer", none)
      and "no other voice" in note("ship_computer", none), note("ship_computer", none))
check("and that the overlay shows the way", "overlay" in note("ship_computer", none))
clock_only = pack("on_air", CLOCK)
check("the clock positions without the distances: still neither",
      said("on_air", clock_only) == (False, False), said("on_air", clock_only))
full = pack("celestia", DIST + COMPASS + CLOCK)
check("every block: both kinds", said("celestia", full) == (True, True), said("celestia", full))
check("offered, and the note says it has them", offered("celestia", full) is True
      and "every recording" in note("celestia", full), note("celestia", full))
deposit = pack("flight_controller", DIST + COMPASS)
check("distances and compass only: the deposit, not a pin",
      said("flight_controller", deposit) == (True, False), said("flight_controller", deposit))
check("offered, and the note says what is not said",
      offered("flight_controller", deposit) is True
      and "pin, a waypoint or a rig" in note("flight_controller", deposit)
      and "not said" in note("flight_controller", deposit), note("flight_controller", deposit))
pins = pack("on_air", DIST + CLOCK)
check("distances and clock only: a pin, not the deposit", said("on_air", pins) == (False, True))
check("one distance missing: neither", said("celestia", pack("celestia", DIST[1:] + COMPASS + CLOCK))
      == (False, False))
check("Windows voice reads them all", said("windows", []) == (True, True)
      and offered("windows", []) is True and "reads" in note("windows", []))

print("\n-- one voice is never filled in by another --")
sent = []
speaker = VO.Speaker(spawn=lambda: None, folders=none)
speaker.comms = False
speaker._send = lambda text: sent.append(text) or True
check("a recorded voice with no recording of Still there? says nothing",
      not speaker.say_line("still_there", "ship_computer") and sent == [], sent)
check("nor a distance and direction", not speaker.say_clock(340, 60, "ship_computer")
      and not speaker.say_direction("nearest", 340, 90, "ship_computer") and sent == [], sent)
# Joined with row 446: the recharge reminder has no recording yet in any
# voice, so it alone is said in words until it is recorded.
check("no line but the recharge reminder is kept for the Windows voice alone",
      set(VO.SPOKEN_ONLY) <= {"rig_recharge"}, sorted(VO.SPOKEN_ONLY))

print("\n-- Still there? is on screen when it cannot be said --")


class App:
    ask_still_there = APP.EDSMT.ask_still_there
    asks_still_there = APP.EDSMT.asks_still_there

    def __init__(self, on):
        self.settings = {"ask_still_there": on, "voice_mode": True}
        self.flashed, self.lines, self.spoken, self.stamped = [], [], [], []
        self._asking = None

    def deposit_in_use(self, deposit):
        return False

    def seen_quietly(self, deposit):
        self.stamped.append(deposit["id"])

    def flash(self, title, text="", colour=None):
        self.flashed.append((title, text))

    def say(self, text, colour=None):
        self.lines.append(text)

    def key(self, name, fallback):
        return fallback

    def speak(self, line_id, force=False, theme=None, rate=None):
        self.spoken.append(line_id)
        return False            # the voice picked has no recording of it

    def trouble(self, what, exc):
        raise exc


row = {"id": "d1", "commodity": "Iridium", "amount": "Lots"}
app = App(True)
check("switched on, the question is asked", app.ask_still_there(row) is True)
check("over the game", app.flashed and "Still there" in app.flashed[0][0], app.flashed)
check("and on the status line, with the key that answers it",
      app.lines and "UPDATE" in app.lines[0], app.lines)
check("the voice was asked for its own line and nothing else", app.spoken == ["still_there"], app.spoken)
off = App(False)
check("off as standard: nothing asked, nothing said, the deposit stamped as seen",
      APP.DEFAULT_SETTINGS.get("ask_still_there") is False and off.ask_still_there(row) is False
      and off.flashed == [] and off.lines == [] and off.spoken == [] and off.stamped == ["d1"],
      (off.flashed, off.lines, off.spoken))

print("\n-- Settings --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the note sits under the Spoken directions switch",
      source.find('self._switch(body, "voice_directions", "Spoken directions")')
      < source.find("self.directions_note = ctk.CTkLabel(")
      < source.find('self._entry(body, "voice_directions_s"') and "self.directions_note" in source)
check("it follows the voice in the box", "VO.directions_note(theme, folders)" in source
      and 'theme = self._picked("voice_theme")' in source)
check("the switch is greyed while the voice can say none",
      '"normal" if VO.directions_offered(theme, folders) else "disabled"' in source)
check("it is filled as Settings loads", "self.show_directions()      # 1.204" in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
