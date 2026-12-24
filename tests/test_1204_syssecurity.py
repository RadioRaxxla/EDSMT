"""1.204 (row 617): a system's security, in the game's own words, beside the
prices there; a Criminal one marked; and one line on arriving wanted with
mined cargo aboard.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_syssecurity.py
"""
import faulthandler
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-security-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmt as A           # noqa: E402
import journal as J         # noqa: E402
import syssecurity as SY    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)



print("== the game's words ==")
for symbol, words in (("$SYSTEM_SECURITY_high;", "High"), ("$SYSTEM_SECURITY_low;", "Low"),
                      ("$GALAXY_MAP_SECURITY_medium_criminal;", "Medium Criminal"),
                      ("$GAlAXY_MAP_INFO_state_anarchy;", "Un-policed"), ("", ""), (None, ""),
                      ("$SOMETHING_new;", "")):
    check("%s reads %r" % (symbol, words), SY.word(symbol) == words, SY.word(symbol))
check("only the Criminal ones are criminal", [w for w in SY.ORDER if SY.is_criminal(w)] == [
      "High Criminal", "Medium Criminal", "Low Criminal"])

print("== what the journal said ==")
check("the reader parses what this needs", all(not J.skipped(n) for n in SY.EVENTS))
book = SY.Book()
book.see({"event": "FSDJump", "StarSystem": "Ega", "SystemSecurity": "$GALAXY_MAP_SECURITY_low_criminal;",
          "Wanted": True})
check("kept by system, whatever the case", book.of(" EGA ") == "Low Criminal")
check("wanted is kept", book.wanted and book.system == "Ega")
check("said with a mined hold, with the tonnes", "wanted in Ega with 12 t" in SY.wanted_line(book, 12))
check("not with an empty one", SY.wanted_line(book, 0) == "")
book.see({"event": "Docked", "StarSystem": "Ega", "StationName": "Fair Port"})
check("docked and not wanted: no longer", not book.wanted and book.of("Ega") == "Low Criminal")
check("a price row's own word is used where you have not been",
      book.of({"system": "Far", "security": "High Criminal"}) == "High Criminal")
check("your own journal beats it", book.of({"system": "Ega", "security": "High"}) == "Low Criminal")
check("a word the game does not use is not shown", book.of({"system": "Far", "security": "<b>"}) == "")

print("== Find's column ==")
HEADS = ["System", "Demand", "Price age"]


def cells(row):
    return [(row["system"], None), ("5", None), ("1 h", None)]


same = SY.column(HEADS, cells, [{"system": "Nowhere"}], book.of)
check("nothing known: the table is as it was", same == (HEADS, cells))
heads, build = SY.column(HEADS, cells, [{"system": "Ega"}, {"system": "Nowhere"}], book.of)
check("after Demand", heads == ["System", "Demand", "Security", "Price age"], heads)
row = build({"system": "Ega"})
check("one cell a heading, the Criminal one marked with a tip",
      len(row) == 4 and row[2][:2] == ("Low Criminal", None) and "valuable hold" in A.cell_full(row[2]), row)
check("unknown is a dash, last when sorted", build({"system": "Nowhere"})[2] == ("-", None, len(SY.ORDER)))

print("== in the app ==")


class Watcher:
    def __init__(self):
        self.security = SY.Book()


class App:
    security_of = A.EDSMT.security_of
    follow_wanted = A.EDSMT.follow_wanted

    def __init__(self):
        self.watcher, self.said = Watcher(), []

    def mined_aboard(self):
        return {"Opal": 7}

    def say(self, text, colour=None):
        self.said.append(text)

    def trouble(self, what, exc):
        raise exc


app = App()
check("no visit yet: nothing said", app.follow_wanted() is False)
app.watcher.security.see({"event": "FSDJump", "StarSystem": "Ega", "Wanted": True})
check("arriving wanted: said once", app.follow_wanted() is True and app.follow_wanted() is False
      and len(app.said) == 1, app.said)
app.watcher.security.see({"event": "FSDJump", "StarSystem": "Clean"})
app.follow_wanted()
app.watcher.security.see({"event": "FSDJump", "StarSystem": "Ega", "Wanted": True})
check("and again the next time you arrive", app.follow_wanted() is True)
check("a system never seen has none", app.security_of("Nowhere") == "")
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("both of Find's price tables, Where to sell, the Powerplay page and Where to land use it",
      source.count("SY.column(") == 2 and source.count("SY.SELL_NOTE") == 1
      and "self._system_cell(row)" in source and '"security %s" % security' in source)
check("it is asked every tick", "self.follow_wanted()" in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
