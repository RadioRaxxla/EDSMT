"""1.204: the survey can count only the ground swept while the scanner fired.

The mineral scanner is in a fire group, so it fires on Primary or Secondary
fire as the commander bound them for the SRV. With "Count ground as swept"
set to one of the two, a place is painted only when that button was down
since the place before it - held all the way, or pressed at a waypoint. The
button is the one the long press already reads from the game's binds; EDSMT
only looks at it. Left on "Wherever I drive", nothing changes.

    python tests/test_1204_scanfire.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-scanfire-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import scanfire as SF     # noqa: E402
import inputmix as IM     # noqa: E402
import gamebinds as GB    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the choice --")
check("as standard every place driven counts", SF.choice({}) == "always")
check("the setting starts that way", APP.DEFAULT_SETTINGS.get("survey_scanner_fire") == "always",
      APP.DEFAULT_SETTINGS.get("survey_scanner_fire"))
check("Primary fire can be picked", SF.choice({"survey_scanner_fire": "primary"}) == "primary")
check("Secondary fire can be picked", SF.choice({"survey_scanner_fire": "Secondary"}) == "secondary")
check("anything else is the standard", SF.choice({"survey_scanner_fire": "x"}) == "always")
check("it has a tip", "scanner" in APP.SETTING_TIPS.get("survey_scanner_fire", "").lower())

print("\n-- the gate --")
gate = SF.FireGate()
check("nothing seen: not fired", gate.take() is False)
gate.see(False)
gate.see(True)
gate.see(False)
check("a press between two places counts once", gate.take() is True and gate.take() is False)
gate.see(True)
gate.reset()
check("leaving the Rhino forgets a press", gate.take() is False)

print("\n-- what the window is told --")


class Win:
    """Stands in for the Windows calls: which keys are down."""

    def __init__(self):
        self.down = set()

    def available(self):
        return True

    def key_down(self, vk):
        return vk in self.down

    def joy_mask(self, index):
        return None

    def joy_ids(self, index):
        return None


class Front:
    front = True

    def available(self):
        return True

    def elite_in_front(self):
        return self.front


class Watcher:
    gui_focus = 0
    in_srv = True


class App:
    def __init__(self, settings):
        self.settings = settings
        self.watcher = Watcher()
        self.game = self.watcher
        self.timers = []

    def after(self, ms, call):
        self.timers.append(call)
        return len(self.timers)

    def trouble(self, what, exc):
        raise exc


def app_with(setting, binds=None):
    app = App({"survey_scanner_fire": setting})
    st = IM.state(app)
    st.reader = GB.BindReader(Win())
    st.mouse = Front()
    st.binds = binds or {"why": "", "primary": [{"device": "Mouse", "key": "Mouse_1", "modifiers": []}],
                         "secondary": [{"device": "Keyboard", "key": "Key_G", "modifiers": []}]}
    st.binds_at = st.clock()
    return app, st


app, st = app_with("always")
check("on the standard, ground counts with nothing pressed", IM.scan_counts(app) is True)

app, st = app_with("secondary")
check("Secondary fire picked, nothing pressed: not counted", IM.scan_counts(app) is False)
st.reader.win.down = {0x01}
IM.scan_look(app)
check("the other fire button does not count", IM.scan_counts(app) is False)
st.reader.win.down = {ord("G")}
IM.scan_look(app)
st.reader.win.down = set()
IM.scan_look(app)
check("the key the game's binds give Secondary fire counts, after it is let go",
      IM.scan_counts(app) is True)
check("and only for the next place", IM.scan_counts(app) is False)
st.reader.win.down = {ord("G")}
check("held while the place is taken counts too", IM.scan_counts(app) is True)
st.mouse.front = False
IM.scan_counts(app)
check("with another window in front a press is not the scanner", IM.scan_counts(app) is False)
st.mouse.front = True
app.watcher.gui_focus = 3
IM.scan_counts(app)
check("with a panel or a map open a press is not the scanner", IM.scan_counts(app) is False)
app.watcher.gui_focus = 0
check("back in the cockpit it counts again", IM.scan_counts(app) is True)

app, st = app_with("primary", binds={"why": "The game's binds were not found on this PC.",
                                      "primary": [], "secondary": []})
st.reader.win.down = {0x01}
check("binds not found: the game's own Primary fire, the left mouse button",
      IM.scan_counts(app) is True)


class NoWin(Win):
    def available(self):
        return False


app, st = app_with("primary")
st.reader = GB.BindReader(NoWin())
check("where the button cannot be read, ground counts as before", IM.scan_counts(app) is True)

app, st = app_with("primary")
check("the look is wanted in the Rhino", IM.scan_wanted(app) is True)
IM.ensure_scan(app)
check("and a timer is started for it", st.scan_after is not None and len(app.timers) == 1)
app.watcher.in_srv = False
check("not out of the Rhino", IM.scan_wanted(app) is False)
app.settings["survey_scanner_fire"] = "always"
app.watcher.in_srv = True
check("not on the standard", IM.scan_wanted(app) is False)

print("\n-- the survey --")


with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the survey asks before painting a place", "IM.scan_counts(self)" in source)
with open(os.path.join(REPO, "inputmix.py"), encoding="utf-8") as handle:
    mix = handle.read()
check("the timer is kept alive with the others", "        ensure_scan(app)" in mix)
check("Settings has the choice", 'self._choice(body, "survey_scanner_fire",' in source)
check("nothing here sends a key", "SendInput" not in source and "keybd_event" not in source)
with open(os.path.join(REPO, "scanfire.py"), encoding="utf-8") as handle:
    module = handle.read()
check("the module opens nothing for writing", "open(" not in module)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
