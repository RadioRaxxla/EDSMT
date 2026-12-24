"""1.204: a tonnes table from your own worked-out deposits.

What deposits of each Amount and Density actually gave, worked out from the
records when it is asked for.

    python tests/test_1204_tonnestable.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-tonnestable-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import survey as SV         # noqa: E402
import tonnestable as TT    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def dep(**kw):
    row = {key: "" for key in SV.DEPOSIT_FIELDS}
    row.update(kw)
    return row


print("\n-- what was read, kept with each working out --")
check("the records have the column", "cycle_reads" in SV.DEPOSIT_FIELDS)
first = dep(amount="High", density="Medium", rigs="4", mined="Iridium:40", commodity="Iridium")
cycles, _mined = SV.close_cycle(first, "2026-11-01T10:00:00Z")
kept = TT.add_read(first, cycles)
check("the Amount, Density and rigs go with it", kept == "2026-11-01=40|High|Medium|4", kept)
dropped = dep(amount="Low", density="High", rigs="6", cycle_reads=kept,
              notes="Amount Medium (was High) 02/11/2026 10:00\nAmount Low (was Medium) 02/11/2026 11:00")
got = TT.add_read(dropped, cycles + ";2026-11-02=30")
check("the Amount it was found at, not what it fell to", got.endswith(";2026-11-02=30|High|High|6"), got)
unread = dep(mined="x", notes="Mined out after 9t 01/10/2026 10:00")
got = TT.add_read(unread, "2026-10-01=9;2026-11-03=12")
check("nothing read stays nothing read", got == "2026-11-03=12|||", got)

print("\n-- the table --")
rows = [dep(cycles="2026-11-01=40", cycle_reads="2026-11-01=40|High|Medium|4"),
        dep(cycles="2026-11-02=60", cycle_reads="2026-11-02=60|High|Medium|6"),
        dep(cycles="2026-11-03=50", cycle_reads="2026-11-03=50|High|Medium|6"),
        # Worked out before the column: the Amount from its own notes.
        dep(density="Low", rigs="2", cycles="2026-09-01=14", amount="Depleted",
            notes="Amount Low (was not set) 01/09/2026 09:00\nMined out after 14t 01/09/2026 10:00"),
        dep(density="Low", cycles="2026-09-05=8"),
        dep(density="High", amount="High")]
table = TT.table(rows)
check("one line for each Amount and Density", [(r["amount"], r["density"]) for r in table] ==
      [("High", "Medium"), ("Low", "Low"), ("", "Low")], table)
top = table[0]
check("times, least, typical and most", (top["times"], top["low"], top["typical"], top["high"])
      == (3, 40, 50, 60), top)
check("the rigs it covers", top["rigs"] == "4-6", top)
check("an old record's Amount comes from its notes", table[1]["times"] == 1 and table[1]["low"] == 14)
check("never read says so", TT.cells(table[2])[0][0] == "not read", TT.cells(table[2]))
check("as many cells as headings", len(TT.cells(top)) == len(TT.HEADERS))
check("nothing worked out, no table", TT.table([dep()]) == [] and TT.table(None) == [])

print("\n-- worked out by hand --")
by_hand = dep(commodity="Iridium", mined="Iridium:942;Copper:7", amount="Depleted",
              density="Low", rigs="5")
check("set to Depleted without MARK MINED: its own tonnes still count",
      TT.worked(by_hand) == [(942, "", "Low", "5")], TT.worked(by_hand))
check("one with work left does not", TT.worked(dict(by_hand, amount="Low")) == [])
check("and what was filed is not counted twice",
      TT.worked(dict(by_hand, cycles="2026-11-01=40")) == [(40, "", "Low", "5")])

print("\n-- the window --")
import edsmt as APP       # noqa: E402

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()


class Stub:
    selected = dep(id="a", amount="High", density="Low", rigs="3",
                   commodity="Iridium", mined="Iridium:22")

    def answer_theirs(self, _still):
        return False

    def deposit_edited(self, _id, changes, tonnes=None):
        self.saved = changes
        return None


stub = Stub()
APP.EDSMT.mark_mined(stub)
check("MARK MINED keeps the reading",
      str(stub.saved.get("cycle_reads")).endswith("=22|High|Low|3"), stub.saved.get("cycle_reads"))
check("More on My sites offers it", "Tonnes table..." in source)
app = APP.ctk.CTk()
window = APP.TonnesTableWindow(app, rows)
app.update()
check("it lists the lines", len(window.table._rows) == 3, len(window.table._rows))
check("and says what it is", "3" in window.note.cget("text") or "5" in window.note.cget("text"),
      window.note.cget("text"))
window.destroy()
empty = APP.TonnesTableWindow(app, [])
app.update()
check("empty says what fills it", "worked out" in empty.table.advice.cget("text"))
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
