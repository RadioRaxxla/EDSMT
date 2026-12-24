"""1.204: nothing nags and no window hides behind the app.

  - driving onto a deposit of yours asks nothing: it is stamped as seen;
  - another commander's find asks nothing either;
  - no start puts a window up by itself;
  - the question exists only for a commander who switched it on;
  - every window of the app belongs to the main one (transient), so none can
    open behind it, and only the Welcome window may hold the keyboard.
"""
import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-quiet-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmt as A  # noqa: E402
import recheck as RC  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  " + repr(extra)) if (extra and not ok) else ""))
    if not ok:
        fails += 1


class Store:
    def __init__(self, rows):
        self.deposits = rows
        self.updates = []

    def update_deposit(self, ident, **changes):
        self.updates.append((ident, changes))
        for row in self.deposits:
            if row["id"] == ident:
                row.update(changes)
                return row
        return None


class Fake:
    asks_still_there = A.EDSMT.asks_still_there
    seen_quietly = A.EDSMT.seen_quietly

    def __init__(self, on=None):
        self.settings = {} if on is None else {"ask_still_there": on}
        self.row = {"id": "d1", "commodity": "Monazite", "amount": "High"}
        self.store = Store([self.row])
        self.visits = RC.Visits(self.settings)
        self.flashes, self.lines, self.heard, self.shared, self.windows = [], [], [], [], []
        self._asking = None

    def deposit_in_use(self, deposit):
        return False

    def flash(self, title, detail="", colour=None):
        self.flashes.append(title)

    def say(self, text, colour=None):
        self.lines.append(text)

    def speak(self, cue):
        self.heard.append(cue)

    def key(self, name, default):
        return default

    def share(self, row):
        self.shared.append(row)

    def save_visits(self):
        pass

    def trouble(self, what, exc):
        self.lines.append("TROUBLE %s %r" % (what, exc))

    def show_visited_list(self):
        self.windows.append("visited")
        return object()


print("== as it comes: nothing is asked ==")
check("the setting is off unless switched on", A.DEFAULT_SETTINGS.get("ask_still_there") is False)
app = Fake()
asked = A.EDSMT.ask_still_there(app, app.row)
check("driving onto your deposit asks nothing", asked is False and app._asking is None)
check("no flash over the game, no voice, no line", not app.flashes and not app.heard and not app.lines,
      (app.flashes, app.heard, app.lines))
check("it is stamped as seen today", app.row.get("checked_at") and RC.recently_checked(app.row, time.time()),
      app.row)
check("and nothing is sent to the community map", app.shared == [])
theirs = {"id": "t1", "commodity": "Rutile", "amount": "High", "cmdr": "Someone"}
check("another commander's find asks nothing", A.EDSMT.ask_theirs(app, theirs) is False
      and not app.flashes and not app.heard, (app.flashes, app.heard))
app.visits.add("d1", time.time() - 60)
got = A.EDSMT.start_checks(app)
check("a start puts no window up", got is None and app.windows == [], app.windows)
check("and says nothing about a list", not app.lines, app.lines)

print("== switched on: asked over the game, never in a window ==")
on = Fake(on=True)
asked = A.EDSMT.ask_still_there(on, on.row)
check("asked once, over the game and in the voice", asked is True and on.flashes == [RC.ASK]
      and on.heard == ["still_there"], (on.flashes, on.heard))
on.visits.add("d1", time.time() - 60)
got = A.EDSMT.start_checks(on)
check("a start still puts no window up", got is None and on.windows == [], on.windows)
check("one line in the app says where the list is", any("Help > Visited" in t for t in on.lines), on.lines)
on.lines[:] = []
A.EDSMT.start_checks(on)
check("and it is said once, not at every start", not on.lines, on.lines)

print("== every window belongs to the main one ==")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as fh:
    src = fh.read()
parts = re.split(r"\nclass (\w+)\(([^)]*)\):", src)
loose, holders = [], []
for at in range(1, len(parts) - 2, 3):
    name, bases, body = parts[at], parts[at + 1], parts[at + 2]
    # ToolShell is a tool the commander opened by a click (My sites on a second screen): it is raised, and is its own window on purpose.
    # Popup is what the windows are made from, not one of them.
    if ("Toplevel" in bases or "Popup" in bases) and ".transient(" not in body \
            and name not in ("ToolShell", "Popup"):
        loose.append(name)
    if "grab_set(" in body:
        holders.append(name)
check("no window can open behind the app", loose == [], loose)
check("only the Welcome window holds the keyboard", holders in ([], ["WelcomeWindow"]), holders)
body = src.split("def start_checks(self", 1)[1].split("\n    def ", 1)[0]
check("the start check opens nothing", "show_visited_list(" not in body and "VisitedWindow(" not in body)
check("the switch is a default, a tip and a switch", src.count('"ask_still_there"') >= 4, src.count('"ask_still_there"'))
print("\nFAILURES: %d" % fails)
sys.exit(1 if fails else 0)
