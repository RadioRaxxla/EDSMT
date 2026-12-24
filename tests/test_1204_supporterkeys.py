"""1.204: a key and a joystick button report the signal as worked out, and a
supporter is greeted once a session.

The Location depleted button in the data window was the only way to tell
everyone a signal is stripped. A key (unbound until picked) and a joystick
button do the same. A supporter whose voices hold is greeted by name, once
for each commander, never when the name is hidden for a stream.

    python tests/test_1204_supporterkeys.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-supporterkeys-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import inputdev as ID     # noqa: E402
import perks as PK        # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the key and the button --")
check("the key is a setting, unbound as standard", APP.DEFAULT_SETTINGS.get("hotkey_worked_out") == "",
      APP.DEFAULT_SETTINGS.get("hotkey_worked_out"))
check("it has a tip that says who is told", "everyone" in APP.SETTING_TIPS.get("hotkey_worked_out", "").lower())
check("a joystick button can do it", "worked_out" in ID.JOY_ACTIONS, ID.JOY_ACTIONS[-4:])
check("the button's setting is there", "joy_worked_out" in APP.DEFAULT_SETTINGS)
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has a row to bind it", 'self._binding(body, "hotkey_worked_out",' in source)
check("the key is read from the settings", 'wanted["worked_out"]' in source)
check("the key runs the same report as the button", 'table["worked_out"] = ("Depleted", self.mark_worked_out)' in source)

print("\n-- the greeting --")
state = {"paired": True, "supporter": True, "grant": "g"}
check("a supporter is greeted by name",
      PK.welcome(state, "Jane Doe", "") == "Welcome back, Commander Jane Doe.", PK.welcome(state, "Jane Doe", ""))
check("once for each commander", PK.welcome(state, "Jane Doe", "Jane Doe") is None)
check("a different commander is greeted", PK.welcome(state, "Sam", "Jane Doe") == "Welcome back, Commander Sam.")
check("no greeting without a name yet", PK.welcome(state, "", "") is None)
check("a name hidden for a stream is left out",
      PK.welcome(state, "Jane Doe", "", hide_name=True) == "Welcome back, Commander.")
check("a hidden name is still only said once", PK.welcome(state, "Jane Doe", "Jane Doe", hide_name=True) is None)
check("not a supporter: nothing", PK.welcome({"paired": True, "supporter": False}, "Jane Doe", "") is None)
check("not paired: nothing", PK.welcome({"paired": False, "supporter": False}, "Jane Doe", "") is None)
check("a tester who is not a supporter: nothing",
      PK.welcome({"paired": True, "supporter": False, "tester": True}, "Jane Doe", "") is None)
check("no state at all: nothing", PK.welcome(None, "Jane Doe", "") is None)

print("\n-- what the app does --")


class App:
    greet_supporter = APP.EDSMT.greet_supporter

    def __init__(self, state, cmdr, hide=False):
        self.state, self.said, self.hide = state, [], hide
        self.watcher = type("W", (), {"cmdr": cmdr})()
        self.settings = {"streamer_mode": hide}

    def perks_state(self):
        return self.state

    def say(self, text, colour=None):
        self.said.append(text)

    def trouble(self, *args):
        self.said.append("TROUBLE")


app = App(state, "Jane Doe")
app.greet_supporter()
app.greet_supporter()
check("said once however often it is asked", app.said == ["Welcome back, Commander Jane Doe."], app.said)
streaming = App(state, "Jane Doe", hide=True)
streaming.greet_supporter()
check("streamer mode leaves the name out", streaming.said == ["Welcome back, Commander."], streaming.said)
plain = App({"paired": True, "supporter": False}, "Jane Doe")
plain.greet_supporter()
check("not a supporter: nothing said", plain.said == [], plain.said)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
