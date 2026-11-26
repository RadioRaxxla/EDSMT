"""1.202: the merits a session will earn, from what a tonne has been paid.

Asked from play, 25 November: "the earned should show estimated total merits
for session based on how much you get per 1 sold ton. Use my data to figure
it out". Est. merits on Earnings is the merits the game has paid this session
plus an estimate for every tonne mined and not yet sold - each commodity at
what a tonne of it was paid in the commander's own newest sales. Powerplay's
"what the hold should earn" uses the same figure where no price is known in
the system the hold is to be sold in, instead of saying nothing.

    python tests/test_1202_merits.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.environ["LOCALAPPDATA"] = os.path.join(tempfile.mkdtemp(prefix="edsmt-merits1202-"), "appdata")

import survey as SV        # noqa: E402
import powerplay as PW     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def pair(day, commodity, tonnes, credits, merits):
    return {"when": "2026-11-%02dT20:00:00Z" % day, "commodity": commodity, "tonnes": tonnes,
            "credits": credits, "merits": merits}


rate = SV.MeritRate()
rate.pairs = [pair(1, "Monazite", 100, 30000000, 30000),      # 300 a tonne, an older week
              pair(2, "Monazite", 100, 30000000, 30000),
              pair(10, "Monazite", 50, 15000000, 12500),       # 250 a tonne since
              pair(11, "Monazite", 50, 15000000, 12500),
              pair(12, "Monazite", 72, 21600000, 18000),
              pair(13, "Monazite", 72, 21600000, 18000),
              pair(14, "Monazite", 72, 21600000, 18000),
              pair(15, "Gold", 40, 1760000, 1460),
              pair(16, "Gold, Silver", 80, 3000000, 2500),
              pair(17, "Osmium", 0, 100000, 90)]

print("== what a tonne has been paid ==")
check("from the newest sales of that commodity on its own", rate.per_tonne("Monazite") == 250.0, rate.per_tonne("Monazite"))
check("whatever the case it is written in", rate.per_tonne("monazite") == 250.0)
check("one sale is not enough", rate.per_tonne("Gold") is None, rate.per_tonne("Gold"))
check("a sale of two commodities together is neither's", rate.per_tonne("Silver") is None)
check("a sale with no tonnes is not counted", rate.per_tonne("Osmium") is None)
check("nothing learnt, nothing said", SV.MeritRate().per_tonne("Monazite") is None and rate.per_tonne("") is None)

print("== the hold, where no price is known in the system it is sold in ==")
out = PW.hold_merits(rate, {"Monazite": 72, "Gold": 10}, {})
line = [item for item in out["lines"] if item["commodity"] == "Monazite"]
check("Monazite is estimated from what a tonne was paid", line and line[0]["merits"] == 18000, out)
check("and is not listed as having no price", "Monazite" not in out["missing"], out["missing"])
check("a commodity with no sales of its own still says no price is known", out["missing"] == ["Gold"], out["missing"])
check("the total is what could be estimated", out["merits"] == 18000, out["merits"])
priced = PW.hold_merits(rate, {"Monazite": 10}, {"Monazite": 400000})
check("with a price known there, the price is what is used",
      priced["lines"][0]["merits"] == int(round(10 * 400000 * rate.per_credit("Monazite"))), priced)

print("== Powerplay's headline never says 0 merits for want of a price ==")


class Book:
    """A Powerplay record of one Stronghold and one unoccupied system beside it."""
    power = "Li Yong-Rui"
    range_rule = True
    sales = [{"commodity": "steel", "name": "Steel", "when": "2026-09-01T10:00:00Z", "avg_paid": 4000},
             {"commodity": "monazite", "name": "Monazite", "when": "2026-11-20T10:00:00Z", "avg_paid": 0},
             {"commodity": "gold", "name": "Gold", "when": "2026-11-21T10:00:00Z", "avg_paid": 9000}]

    def hold_origin(self, hold):
        return "HIP 29200"

    def verdict(self, mine, sell, range_rule=None):
        return {"goal": PW.EXPAND, "why": "inside reach.", "brief": "inside reach", "ly": 26.9, "reach": 30.0}

    def provenance(self, hold):
        return []

    def mined_where(self, hold):
        return {}

    sale_flags = PW.PowerBook.sale_flags


book = Book()
view = PW.assess(book, rate, {"Monazite": 72}, "HIP 29200", "Col 285 Sector OL-V b3-6", {})
check("no price known where it is sold, sales of your own to go by: a figure, not nought",
      "about 18,000 merits" in view["headline"], view["headline"])
none = PW.assess(book, rate, {"Gold": 10}, "HIP 29200", "Col 285 Sector OL-V b3-6", {})
check("nothing to go by at all: it says there is no estimate and why, never 'about 0 merits'",
      "about 0 merits" not in none["headline"] and "No estimate" in none["headline"]
      and "Gold" in none["headline"], none["headline"])
check("and the goal is still said", none["headline"].startswith("Expand in Col 285 Sector OL-V b3-6"), none["headline"])

print("== sales that did not count: only of what is aboard now ==")
flags = PW.flagged_for(book, {"Monazite": 72})
check("an old sale of bought Steel is nothing to do with a hold of Monazite", flags == [], flags)
flags = PW.flagged_for(book, {"Gold": 5, "Monazite": 72})
check("a bought-stock sale of something aboard is still said", [f["name"] for f in flags] == ["Gold"], flags)
check("the window asks for them by the hold", "PW.flagged_for(book, view[\"hold\"])" in open(
    os.path.join(REPO, "edsmt.py"), encoding="utf-8").read())

print("== the session: paid so far, and the tonnes still to sell ==")
import edsmt as A           # noqa: E402

lines = [{"commodity": "Monazite", "tonnes": 100, "price": 300000, "worth": 60 * 300000.0},
         {"commodity": "Gold", "tonnes": 20, "price": 44000, "worth": 20 * 44000.0}]
sold = {"monazite": 40}
unsold = A.unsold_merits(rate, lines, sold)
gold = 20 * 44000.0 * rate.per_credit("Gold")
check("each tonne not yet sold at what a tonne of it was paid; one with no sales of its own, at its worth",
      abs(unsold - (60 * 250.0 + gold)) < 0.01, (unsold, 60 * 250.0 + gold))
check("everything sold: nothing more to come", A.unsold_merits(rate, lines[:1], {"monazite": 100}) == 0.0)
check("before any rate is learnt there is no estimate", A.unsold_merits(SV.MeritRate(), lines, sold) is None
      and A.unsold_merits(None, lines, sold) is None)
check("the card adds what the game has already paid", "est.get(\"merits_unsold\")" in open(
    os.path.join(REPO, "edsmt.py"), encoding="utf-8").read())

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
