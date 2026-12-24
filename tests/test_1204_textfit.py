"""1.204: words that did not fit are wrapped or shortened, not cut off.

The status line, the Find line, an empty table's advice, a signal's button,
an empty lower box in My sites, and the map's caption on a body with no
volcanism.

    python tests/test_1204_textfit.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-textfit-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import textfit as TF      # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def ten(text):
    return 10 * len(text)


print("\n-- shortening --")
check("words that fit are left alone", TF.elide("Signal 3", ten, 80) == "Signal 3")
cut = TF.elide("Signal 3   9 deposits   Iridium", ten, 150)
check("too long: the start is kept, with an ellipsis", cut.startswith("Signal 3") and cut.endswith("\u2026"), cut)
check("and it fits", ten(cut) <= 150, cut)
check("no room known yet: left alone", TF.elide("abc", ten, 0) == "abc")

print("\n-- a few lines and no more --")
check("words that fit are left alone", TF.fit_lines("one two three", ten, 60, 3) == "one two three")
short = TF.fit_lines("one two three four five six", ten, 80, 2)
check("too long: whole words, with an ellipsis", short == "one two three\u2026", short)
check("no room known yet: left alone", TF.fit_lines("one two", ten, 0, 2) == "one two")

print("\n-- wrapping --")
check("the room less the spare", TF.wrap_width(900, 1.0, 20) == 880)
check("counted at the widget scale", TF.wrap_width(900, 1.5) == 600)
check("never a sliver", TF.wrap_width(10, 1.0) == 200)

print("\n-- the windows use it --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
for label, words in (("the status line wraps", "self.status.bind(\"<Configure>\", self._wrap_status"),
                     ("an empty table's advice wraps to the table", "self.bind(\"<Configure>\", self._wrap_advice"),
                     ("Find's own line wraps", "self.status.configure(wraplength=FIT.wrap_width("),
                     ("a signal's button is shortened", "FIT.elide(")):
    check(label, words in source)
for name in ("EDSMT.spec", "EDSMT-onefile.spec"):
    with open(os.path.join(REPO, "build", name), encoding="utf-8") as handle:
        check("%s carries textfit" % name, "textfit" in handle.read())

print("\n-- the status line, run --")


class Label:
    wide, wrap = 1000, 0

    def winfo_width(self):
        return self.wide

    def cget(self, _key):
        return self.wrap

    def configure(self, wraplength):
        self.wrap = wraplength


APP.ctk.ScalingTracker.get_widget_scaling = staticmethod(lambda widget: 1.0)
line = type("A", (), {"_wrap_status": APP.EDSMT._wrap_status})()
line.status = Label()
line._wrap_status()
check("it is given the width it has", line.status.wrap == 992, line.status.wrap)

print("\n-- Due a check, empty --")


class Find:
    _advice = APP.FindWindow._advice

    def __init__(self, ticked):
        self._rows, self._kind, self._empty = [], "due", "Nothing is due."
        self.ticked = ticked

    def _commodities(self):
        return self.ticked


check("it names no filter this search does not have", Find([])._advice() == "Nothing is due.", Find([])._advice())
said = Find(["Gold"])._advice()
check("with a commodity ticked it says to untick", "Commodity to \"Any\"" in said and "Within" not in said, said)

print("\n-- a search not run yet --")


class Table:
    shown = None

    def show_empty(self, text):
        self.shown = text


class Mode:
    set_mode = APP.FindWindow.set_mode
    app = type("A", (), {"settings": None})()
    _builder, _kind, mode = None, "", "sites"

    def __init__(self):
        self.scroller, self.said = Table(), []

    def _show_filters(self):
        pass

    def _forget(self):
        pass

    def say(self, text, colour=None):
        self.said.append(text)


other = [m for m in APP.FIND_MODE_TIPS if m not in ("sites", "powerplay")][0]
new = Mode()
new.set_mode(other)
check("the last search's headings are taken off the table", new.scroller.shown is not None
      and "Search" in new.scroller.shown, new.scroller.shown)

print("\n-- My sites with nothing in it --")
check("the lower box has words", bool(APP.DEPOSITS_NO_SITE))
check("and they are shown", "DEPOSITS_HINT if listed else DEPOSITS_NO_SITE" in source)

print("\n-- the map's caption --")
check("a body with no volcanism says nothing about it",
      APP.caption_world({"planet_class": "Rocky body", "gravity": 0.12, "temperature_k": 180,
                         "volcanism": "None"}) == ["Rocky body", "0.12g", "180K"],
      APP.caption_world({"volcanism": "None"}))
check("volcanism a body has is still said",
      APP.caption_world({"planet_class": "", "gravity": 0, "temperature_k": "",
                         "volcanism": "minor rocky magma"}) == ["minor rocky magma"])

print("\n-- the Visited, not updated rows --")


class Holder:
    def bind(self, _sequence, func, add=None):
        self.fit = func

    def winfo_width(self):
        return 320


row, words = Holder(), [Label(), Label()]
APP.wrap_to(row, words)
row.fit()
check("its lines wrap to the room left by the buttons", [w.wrap for w in words] == [312, 312], [w.wrap for w in words])
check("and the window asks for it", "wrap_to(text, said)" in source)

print("\n-- the start-up notice --")
check("a thing read twice from the settings file is said once",
      'notice = "  ".join(dict.fromkeys(SETTINGS_NOTICE))' in source)

print("\nFAILURES: %d" % len(fails))
for line in fails:
    print("  - " + line)
sys.exit(1 if fails else 0)
