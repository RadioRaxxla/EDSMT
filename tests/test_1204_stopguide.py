"""1.204: Stop guiding has a key, a joystick button and a chat word.

The button in the data window was the only way to stop being guided to a
far deposit. Now a key (unbound until picked), a joystick button and
"!rr stop" do the same.

    python tests/test_1204_stopguide.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-stopguide-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import chattags as CT     # noqa: E402
import inputdev as ID     # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the chat word --")
for text in ("!rr stop", "!rr stop guiding", "!rr stop guide"):
    got = CT.parse_command(text)
    check("%s is understood" % text, (got or {}).get("action") == "stop_guiding", got)
check("the help line names it", "stop" in CT.HELP, CT.HELP)
check("skip still means skip the pin", (CT.parse_command("!rr skip") or {}).get("action") == "skip_pin")

print("\n-- the key and the button --")
check("the key is a setting, unbound as standard", APP.DEFAULT_SETTINGS.get("hotkey_stop_guiding") == "",
      APP.DEFAULT_SETTINGS.get("hotkey_stop_guiding"))
check("it has a tip", "guid" in APP.SETTING_TIPS.get("hotkey_stop_guiding", "").lower())
check("a joystick button can do it", "stop_guiding" in ID.JOY_ACTIONS, ID.JOY_ACTIONS[-4:])
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
with open(os.path.join(REPO, "inputmix.py"), encoding="utf-8") as handle:
    mix = handle.read()
check("Settings has a row to bind it", 'self._binding(body, "hotkey_stop_guiding",' in source)
check("the key is read from the settings", 'wanted["stop_guiding"]' in source)
check("the key runs it", 'table["stop_guiding"]' in source)
check("the chat word runs it", '"stop_guiding": lambda: app.stop_guiding_key()' in mix)

print("\n-- what it does --")


class App:
    stop_guiding_key = APP.EDSMT.stop_guiding_key

    def __init__(self, target):
        self.target, self.said, self.stopped = target, [], 0

    def far_target(self):
        return self.target

    def stop_far_guide(self):
        self.stopped += 1
        self.target = None

    def say(self, text, colour=None):
        self.said.append(text)


guided = App({"id": "7"})
guided.stop_guiding_key()
check("guiding: it stops, and says so", guided.stopped == 1 and guided.said == ["Guiding stopped."], guided.said)
idle = App(None)
idle.stop_guiding_key()
check("not guiding: nothing is stopped, and it says that", idle.stopped == 0 and len(idle.said) == 1
      and "Not guiding" in idle.said[0], idle.said)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
