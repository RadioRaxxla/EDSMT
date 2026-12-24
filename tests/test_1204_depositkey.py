"""1.204: one key marks the deposit under the Rhino as worked out.

DEPOSIT DEPLETED acts on the deposit that is picked, which need not be the
one being driven over, and it had no key. A key (unbound until picked), a
joystick button and a deck button now mark the deposit under the commander
as worked out through the same path as the button: one of yours first, then
one of yours on the map, then another commander's. Nothing far away is ever
touched, and one already worked out is left as it stands.

    python tests/test_1204_depositkey.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-depositkey-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import deckbuttons as DK  # noqa: E402
import inputdev as ID     # noqa: E402
import recheck as RC      # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- which deposit one press acts on --")
choose = getattr(RC, "stripped_target", None)
check("the choice is made in one place", callable(choose))
if choose is None:
    def choose(*_args):
        return ("", None)
mine = {"id": "1", "commodity": "Platinum", "amount": "Medium"}
done = {"id": "2", "commodity": "Platinum", "amount": "Depleted"}
theirs = {"id": "9", "commodity": "Iridium", "cmdr": "Sam", "amount": "High"}
calls = []


def never():
    calls.append("asked")
    return None


check("one of yours under you wins", choose((mine, 12.0), never, never) == ("own", mine))
check("and nothing else is looked for", calls == [], calls)
check("one of yours already worked out is left alone", choose((done, 3.0), never, never) == ("done", done))
check("none in your records: yours on the map is brought back",
      choose(None, lambda: (mine, 40.0), never) == ("own", mine))
check("none of yours at all: another commander's find",
      choose(None, lambda: None, lambda: (theirs, 20.0)) == ("theirs", theirs))
check("another commander's already worked out is left alone",
      choose(None, lambda: None, lambda: (dict(theirs, amount="Depleted"), 20.0))[0] == "done")
check("nothing under you: nothing", choose(None, lambda: None, lambda: None) == ("none", None))

print("\n-- the key, the joystick button and the deck button --")
check("the key is a setting, unbound as standard", APP.DEFAULT_SETTINGS.get("hotkey_deposit_out") == "",
      APP.DEFAULT_SETTINGS.get("hotkey_deposit_out"))
tip = APP.SETTING_TIPS.get("hotkey_deposit_out", "")
check("it has a tip that says which deposit", "under" in tip.lower() and "worked out" in tip.lower(), tip)
check("a joystick button can do it", "deposit_out" in ID.JOY_ACTIONS, ID.JOY_ACTIONS[-4:])
check("the button's setting is there", APP.DEFAULT_SETTINGS.get("joy_deposit_out") == "")
check("a deck button can do it", "deposit_out" in DK.NAMES, sorted(DK.NAMES))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has a row to bind it", 'self._binding(body, "hotkey_deposit_out",' in source)
check("the key is registered when bound",
      APP.EDSMT.wanted_hotkeys(dict(APP.DEFAULT_SETTINGS, hotkey_deposit_out="Ctrl+Alt+D")).get("deposit_out")
      == "Ctrl+Alt+D")
check("and not registered when blank", "deposit_out" not in APP.EDSMT.wanted_hotkeys(dict(APP.DEFAULT_SETTINGS)))
check("the key runs it", 'table["deposit_out"]' in source)
check("a key of its own is not flagged as a clash", APP.key_clash("Ctrl+Alt+D") == "")

print("\n-- what the app does --")


class Game:
    has_position = True


class App:
    deposit_out_key = getattr(APP.EDSMT, "deposit_out_key", None)

    def __init__(self, own=None, on_map=None, other=None, position=True, picked=None):
        self.own, self.on_map, self.other = own, on_map, other
        self.live = None
        self.game = Game() if position else None
        self.selected, self.said, self.mined, self.answers = picked, [], [], []
        self._asking = None

    def own_deposit_here(self, commodity="", live=False):
        if live:
            if self.live is not None:
                return self.live
            return None if self.own and self.own[0].get("amount") == "Depleted" else self.own
        return self.own

    def own_from_map_here(self, commodity=""):
        return self.on_map

    def other_deposit_here(self):
        return self.other

    def mark_mined(self):
        self.mined.append(self.selected)
        return self.selected

    def answer_theirs(self, still):
        self.answers.append((still, (self._asking or {}).get("theirs")))
        self._asking = None
        return True

    def say(self, text, colour=None):
        self.said.append(text)


if App.deposit_out_key is None:
    check("the app has the action", False)
else:
    far = {"id": "77", "commodity": "Ruby", "amount": "High"}
    app = App(own=(mine, 12.0), picked=far)
    app.deposit_out_key()
    check("the deposit under you is marked, not the one picked elsewhere", app.mined == [mine], app.mined)
    app = App(own=(mine, 12.0))
    app._asking = {"id": "9", "commodity": "Iridium", "theirs": theirs}
    app.deposit_out_key()
    check("a question about another find does not take the press", app.mined == [mine] and app.answers == [],
          (app.mined, app.answers))
    app = App(own=(done, 3.0), picked=far)
    app.deposit_out_key()
    check("already worked out: nothing is stamped twice, and it says so",
          app.mined == [] and len(app.said) == 1 and "already" in app.said[0], app.said)
    app = App(own=(done, 2.0))
    app.live = (mine, 9.0)
    app.deposit_out_key()
    check("a nearer worked-out one does not take the press from the one still being mined",
          app.mined == [mine], app.mined)

    class Store:
        def at(self, *_args, **_kwargs):
            return [dict(done, lat=0.0, lon=0.0), dict(mine, lat=0.0, lon=0.00005)]

    class Under:
        game = type("G", (), {"has_position": True, "lat": 0.0, "lon": 0.0, "radius_m": 1e6})()
        store = Store()

        def here(self):
            return ("Sys", "Body")

    near = APP.EDSMT.own_deposit_here(Under(), "")
    live = APP.EDSMT.own_deposit_here(Under(), "", live=True)
    check("the app's own search can leave the worked-out ones out",
          near[0]["id"] == done["id"] and live[0]["id"] == mine["id"], (near, live))
    app = App(on_map=(mine, 30.0))
    app.deposit_out_key()
    check("one of yours on the map is marked", app.mined == [mine], app.mined)
    app = App(other=(theirs, 20.0))
    app.deposit_out_key()
    check("another commander's find is reported worked out to the map",
          app.mined == [] and app.answers == [(False, theirs)], app.answers)
    app = App(picked=far)
    app.deposit_out_key()
    check("nothing under you: the picked deposit is not touched, and it says why",
          app.mined == [] and app.answers == [] and len(app.said) == 1 and "no deposit" in app.said[0].lower(),
          app.said)
    app = App(own=(mine, 1.0), position=False)
    app.deposit_out_key()
    check("no position from the game: nothing is marked", app.mined == [] and len(app.said) == 1, app.said)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
