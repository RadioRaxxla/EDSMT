"""1.204: Find and My sites can be narrowed by what is left in a find.

The map could be told "High only"; the two lists could not, and neither
could list only the worked-out finds. One Amount choice does both.

    python tests/test_1204_amountfilter.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-amountfilter-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import amountfilter as AF  # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the choice --")
check("five choices, Any amount first", AF.CHOICES[0] == "Any amount" and len(AF.CHOICES) == 5, AF.CHOICES)
check("an unknown value reads as Any amount", AF.choice("nonsense") == AF.ANY and AF.choice(None) == AF.ANY)
check("letter case does not matter", AF.choice("high ONLY") == AF.HIGH)
check("Any amount narrows nothing", not AF.narrows(AF.ANY) and AF.narrows(AF.LOW))

print("\n-- what each keeps --")
finds = [("High", False), ("Medium", False), ("Low", False), ("Depleted", False),
         ("High", True), ("", False), ("", True)]


def kept(value):
    return [pair for pair in finds if AF.keeps(pair[0], pair[1], value)]


check("Any amount keeps all seven", len(kept(AF.ANY)) == 7)
check("High only keeps High and the unread one", kept(AF.HIGH) == [("High", False), ("", False)], kept(AF.HIGH))
check("Medium or more keeps Medium, High and the unread one",
      kept(AF.MEDIUM_UP) == [("High", False), ("Medium", False), ("", False)], kept(AF.MEDIUM_UP))
check("Low only keeps Low and the unread one", kept(AF.LOW) == [("Low", False), ("", False)], kept(AF.LOW))
check("Worked out only keeps the three that are gone",
      kept(AF.WORKED_OUT) == [("Depleted", False), ("High", True), ("", True)], kept(AF.WORKED_OUT))
check("a Find row is read by amount and worked_out",
      AF.keeps_find({"amount": "High", "worked_out": True}, AF.WORKED_OUT)
      and not AF.keeps_find({"amount": "High", "worked_out": True}, AF.HIGH))
check("a site's deposit is read by amount and depleted",
      AF.keeps_deposit({"amount": "Low", "depleted": False}, AF.LOW)
      and not AF.keeps_deposit({"amount": "Low", "depleted": True}, AF.LOW))
check("an emptied list says why", "Low" in AF.none_match(AF.LOW) and AF.none_match(AF.ANY) == "")

print("\n-- Find --")


class Box:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Var(Box):
    pass


class Find:
    _keep = APP.FindWindow._keep
    _flag = APP.FindWindow._flag
    _amount = APP.FindWindow._amount
    _active = APP.FindWindow._active
    _kind = "sites"
    _filters = None

    def __init__(self, amount, hide=True):
        self.amount_box = Box(amount)
        self.hide_worked = Var(hide)
        self.only_verified = Var(False)
        self.within = Box(APP.NO_DISTANCE_LIMIT)

    def _text(self):
        return ""

    def _commodities(self):
        return []


rows = [{"system": "A", "amount": "High"}, {"system": "B", "amount": "Low"},
        {"system": "C", "amount": "High", "worked_out": True},
        {"system": "D"}]


def shown(win):
    return [row["system"] for row in rows if win._keep(row)]


check("Any amount with Hide worked-out lists A, B, D", shown(Find(AF.ANY)) == ["A", "B", "D"], shown(Find(AF.ANY)))
check("High only lists A and the unread D", shown(Find(AF.HIGH)) == ["A", "D"], shown(Find(AF.HIGH)))
check("Low only lists B and the unread D", shown(Find(AF.LOW)) == ["B", "D"], shown(Find(AF.LOW)))
check("Worked out only lists C, whatever Hide worked-out says",
      shown(Find(AF.WORKED_OUT, hide=True)) == ["C"] and shown(Find(AF.WORKED_OUT, hide=False)) == ["C"],
      shown(Find(AF.WORKED_OUT)))
win = Find(AF.HIGH)
win._kind = "sell"
check("a price table is not filtered on amount", len(shown(win)) == 4, shown(win))
check("the filter is named when it empties the list", any("High only" in word for word in Find(AF.HIGH)._active()),
      Find(AF.HIGH)._active())
check("Worked out only is named, Hide worked-out is not",
      Find(AF.WORKED_OUT)._active() == ["Amount: Worked out only"], Find(AF.WORKED_OUT)._active())
bare = Find(AF.ANY)
del bare.amount_box
check("a window with no Amount box reads as Any amount", bare._amount() == AF.ANY)

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Find has the Amount box on its place row", "self.amount_box = " in source
      and '(self.amount_box, "hide_worked")' in source)
check("the search asks the server for worked-out finds when they are wanted",
      "or AF.wants_worked_out(self._amount())" in source)
check("a saved search remembers it", '"amount": win._amount(),' in source
      and 'state.get("amount")' in source)

print("\n-- My sites --")
check("the More menu offers every choice", "for name in AF.CHOICES:" in source)
deposits = [{"commodity": "Gold", "amount": "High", "depleted": False},
            {"commodity": "Silver", "amount": "Low", "depleted": False},
            {"commodity": "Osmium", "amount": "High", "depleted": True}]


class Sites:
    _amount_kept = APP.SitesWindow._amount_kept
    amount_choice = APP.SitesWindow.amount_choice

    def __init__(self, value):
        self._amount_pick = value


def names(value):
    return [row["commodity"] for row in Sites(value)._amount_kept(deposits)]


check("Any amount lists all three deposits", names(AF.ANY) == ["Gold", "Silver", "Osmium"], names(AF.ANY))
check("High only lists Gold", names(AF.HIGH) == ["Gold"], names(AF.HIGH))
check("Worked out only lists Osmium", names(AF.WORKED_OUT) == ["Osmium"], names(AF.WORKED_OUT))
check("a window that never chose reads as Any amount", Sites(None).amount_choice() == AF.ANY)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
