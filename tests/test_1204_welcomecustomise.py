"""1.204: the welcome page shows how to make EDSMT yours - each part of
Settings, with a button that opens it on that tab.

    python tests/test_1204_welcomecustomise.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-welcome-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import welcome as WL      # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


check("there are several entries", len(WL.CUSTOMISE) >= 5)
check("every one opens a real Settings tab", all(tab in APP.SETTINGS_TABS for _t, tab, _w in WL.CUSTOMISE),
      [t for _a, t, _w in WL.CUSTOMISE if t not in APP.SETTINGS_TABS])
check("each has words and a title", all(t and w for t, _tab, w in WL.CUSTOMISE))
check("no tab twice", len({tab for _t, tab, _w in WL.CUSTOMISE}) == len(WL.CUSTOMISE))

opened = []


class Parent:
    def after(self, ms, fn):
        fn()

    def set_name_credit(self, wanted):
        pass

    def open_settings(self, tab=None):
        opened.append(tab)


class Never:
    def get(self):
        return 0


class Window:
    answer = APP.WelcomeWindow.answer
    open_settings = APP.WelcomeWindow.open_settings

    def __init__(self):
        self.app, self.never_box = Parent(), Never()

    def destroy(self):
        pass


Window().open_settings("Keys")
Window().open_settings()
check("the button opens Settings on its tab", opened == ["Keys", None], opened)

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the page builds the section", "WL.CUSTOMISE_TITLE" in source and "for title, tab, words in WL.CUSTOMISE" in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
