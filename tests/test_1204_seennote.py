"""1.204: note a material seen at a location without saving a deposit.

The scanner reads a commodity you are not stopping for. A key, a joystick
button and "!rr seen" put it on the location's list of what it offers, so
My sites lists it there and the commodity filter finds the location.

    python tests/test_1204_seennote.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-seennote-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import chattags as CT     # noqa: E402
import inputdev as ID     # noqa: E402
import seennote as SN     # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the list --")
check("a new name is added at the end", SN.add(["Gold"], "Silver") == (["Gold", "Silver"], True), SN.add(["Gold"], "Silver"))
check("one already there is not added twice", SN.add(["Gold", "Silver"], "silver") == (["Gold", "Silver"], False))
check("an empty list takes the first", SN.add([], "Gold") == (["Gold"], True) and SN.add(None, "Gold") == (["Gold"], True))
check("no name adds nothing", SN.add(["Gold"], "") == (["Gold"], False))
check("it says what was noted, and that no deposit was saved",
      SN.line("Gold", "2", True) == "Gold noted as seen at signal 2. No deposit saved.", SN.line("Gold", "2", True))
check("and when it was already there", "already listed" in SN.line("Gold", "2", False))

print("\n-- the chat word, the key and the button --")
check("!rr seen is understood", (CT.parse_command("!rr seen") or {}).get("action") == "seen", CT.parse_command("!rr seen"))
check("the help line names it", "seen" in CT.HELP, CT.HELP)
check("the key is a setting, unbound as standard", APP.DEFAULT_SETTINGS.get("hotkey_seen") == "",
      APP.DEFAULT_SETTINGS.get("hotkey_seen"))
check("it has a tip", "deposit" in APP.SETTING_TIPS.get("hotkey_seen", "").lower())
check("a joystick button can do it", "seen" in ID.JOY_ACTIONS, ID.JOY_ACTIONS[-5:])
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
with open(os.path.join(REPO, "inputmix.py"), encoding="utf-8") as handle:
    mix = handle.read()
check("Settings has a row to bind it", 'self._binding(body, "hotkey_seen",' in source)
check("the key is read from the settings", 'wanted["seen"]' in source)
check("the key runs it", 'table["seen"]' in source)
check("the chat word runs it", '"seen": lambda: app.note_seen()' in mix)

print("\n-- what it does --")


class Store:
    def __init__(self, row):
        self.row, self.saved = row, None

    def location(self, system, body, number):
        return self.row

    @staticmethod
    def offered(row):
        return [c for c in str((row or {}).get("commodities") or "").split(";") if c]

    def set_location(self, system, body, number, **fields):
        self.saved = (system, body, number, fields)
        self.row["commodities"] = ";".join(fields["commodities"])


class App:
    note_seen = APP.EDSMT.note_seen

    def __init__(self, reading, row):
        self.game = type("G", (), {"detected_type": reading})()
        self.store = Store(row)
        self.said, self.flashed, self.drawn = [], [], 0

    def here(self):
        return "HIP 29200", "HIP 29200 4 b"

    def signal(self):
        return "2"

    def say(self, text, colour=None):
        self.said.append(text)

    def flash(self, title, detail="", colour=None):
        self.flashed.append(title)

    def seen_changed(self, system, body, number, added=(), gone=()):
        self.shared = (system, body, number, list(added))

    def refresh_locations(self):
        self.drawn += 1

    def redraw(self):
        self.drawn += 1


app = App("Gold", {"commodities": "Silver"})
check("with a reading and a logged signal it is noted", app.note_seen() is True, app.said)
check("on that signal, after what was there", app.store.saved is not None
      and app.store.saved[:3] == ("HIP 29200", "HIP 29200 4 b", "2")
      and app.store.saved[3] == {"commodities": ["Silver", "Gold"]}, app.store.saved)
check("and it goes to everybody's map", app.shared == ("HIP 29200", "HIP 29200 4 b", "2", ["Gold"]), app.shared)
check("it says so, and that no deposit was saved", app.said[-1] == SN.line("Gold", "2", True), app.said)
check("and the lists are drawn again", app.drawn >= 1)
again = App("Gold", {"commodities": "Silver;Gold"})
check("a material already listed is not written again", again.note_seen() is False and again.store.saved is None
      and "already listed" in again.said[-1], again.said)
none = App("", {"commodities": "Silver"})
check("with no reading it says so and writes nothing", none.note_seen() is False and none.store.saved is None
      and none.said[-1] == SN.NO_READING, none.said)
bare = App("Gold", None)
check("with the signal not logged it says to log it first", bare.note_seen() is False
      and bare.said[-1] == SN.NOT_LOGGED, bare.said)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
