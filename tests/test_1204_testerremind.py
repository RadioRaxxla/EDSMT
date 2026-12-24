"""1.204: while Help fix EDSMT is on, each start says so once; Help can send a bundle."""
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-remind-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmt as A  # noqa: E402
import testerbundle as TB  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  " + repr(extra)) if (extra and not ok) else ""))
    if not ok:
        fails += 1


check("no line while the switch is off", TB.reminder({}) == "" and TB.reminder(None) == ""
      and TB.reminder({TB.SWITCH: False}) == "")
line = TB.reminder({TB.SWITCH: True})
check("a line while it is on", line == TB.REMINDER and "after each Rhino session" in line)
check("it says where to turn it off", "Settings > About turns it off" in line)


class Visits:
    def unseen(self, deposits, now):
        return []


class Store:
    deposits = []


class Fake:
    store = Store()
    visits = Visits()

    def __init__(self, settings, starts=True):
        self.settings = settings
        self.said = []
        self.started = 0
        self.starts = starts

    def say(self, text, colour=None):
        self.said.append(text)

    def save_visits(self):
        pass

    def asks_still_there(self):
        return False

    def trouble(self, what, exc):
        self.said.append("TROUBLE %s %r" % (what, exc))

    def start_tester_bundle(self):
        self.started += 1
        return self.starts


on = Fake({TB.SWITCH: True})
A.EDSMT.start_checks(on)
check("a start with the switch on says the line once", on.said == [TB.REMINDER], on.said)
off = Fake({TB.SWITCH: False})
A.EDSMT.start_checks(off)
check("a start with it off says nothing", off.said == [], off.said)

press = Fake({})
A.EDSMT.send_bundle_from_help(press)
check("Help's press makes and sends one, switch off or on", press.started == 1 and "to send" in press.said[-1], press.said)
bad = Fake({}, starts=False)
A.EDSMT.send_bundle_from_help(bad)
check("and says so when it could not start", "Could not start" in bad.said[-1], bad.said)

with io.open(os.path.join(REPO, "edsmt.py"), "r", encoding="utf-8") as handle:
    source = handle.read()
menu = source[source.index("self.help_menu = tk.Menu("):source.index("self.btn_help = ")]
check("the Help menu has it, last", "(TB.HELP_LABEL, lambda: self.send_bundle_from_help())):" in menu, menu[-200:])
check("its words name the team", "Radio Raxxla team" in TB.HELP_LABEL)

print("Everything passed." if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
