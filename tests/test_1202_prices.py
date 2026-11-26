"""1.202: prices for what the Rhino digs.

From play, 25 November: a hold of 1,227 t of Monazite was sold at a station,
and System prices for that system went on showing three other commodities,
each "age unknown - stale", and no Monazite. "this didnt update". Four
faults, each found in the commander's own journal, Market.json and the map's
answer:

  * a price the map sent with its time written "+00:00" could not be read as
    a time, so every price shared by a commander read "age unknown - stale";
  * prices were shared with the map for 13 commodities only - the first
    surface commodities - and Monazite is not one of them;
  * a price with Demand 0 was left out everywhere, and the station's board
    said Demand 0 for the Monazite it then bought 1,227 t of at that price;
  * System prices asked the map only, and never looked at the commander's
    own read of the same board.

And asked the same evening: "instruct people when selling to sell 1 unit
first to get the journal log for that 1 for price and merits or work it out
by what they sold".

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_prices.py
"""
import faulthandler
import io
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-prices1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edonline as EDO      # noqa: E402
import pricerules as PRC    # noqa: E402
import presale as PS        # noqa: E402
import survey as SV         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


print("== a time written with +00:00 is a time ==")
plain = SV._epoch("2026-11-25T22:54:13Z")
check("the journal's own form still reads", plain > 0)
check("the map's form, with +00:00", SV._epoch("2026-11-25T22:54:13+00:00") == plain, SV._epoch("2026-11-25T22:54:13+00:00"))
check("with a fraction of a second as well", SV._epoch("2026-11-25T22:54:13.123456+00:00") == plain)
check("and with thousandths and a Z", SV._epoch("2026-11-25T22:54:13.000Z") == plain)
check("another zone is put on UTC", SV._epoch("2026-11-25T23:54:13+01:00") == plain, SV._epoch("2026-11-25T23:54:13+01:00"))
check("nonsense is still not a time", SV._epoch("yesterday") == 0 and SV._epoch("") == 0 and SV._epoch(None) == 0)

print("== which listed prices a hold can be sold at ==")
PORT = {"commodity": "Monazite", "sell": 182986, "demand": 0, "station": "Elvstrom's Pride",
        "station_type": "Coriolis", "system": "Col 285 Sector OL-V b3-6"}
check("a station with Demand 0 buys at the price it lists", PRC.buys(PORT))
check("a fleet carrier with Demand 0 does not: its demand is the buy order set on it",
      not PRC.buys(dict(PORT, station_type="FleetCarrier")) and not PRC.buys(dict(PORT, station="K7B-G5X", station_type="")))
check("a carrier with a buy order does", PRC.buys(dict(PORT, station_type="FleetCarrier", demand=300)))
check("no price is no price", not PRC.buys(dict(PORT, sell=0)) and not PRC.buys({}))
check("a Community Goal's placeholder demand is not a market", not PRC.buys(dict(PORT, demand=999999)))
check("a row that does not say its demand is kept", PRC.buys(dict(PORT, demand=None)) and PRC.buys(dict(PORT, demand="")))
check("a station with Demand 0 takes the whole hold at the price it lists",
      PRC.takes(1227, 0) == 1227 and PRC.takes(1227, None) == 1227)
check("a demand above nought is how many tonnes the listed price holds for, as before", PRC.takes(1227, 103) == 103)
check("at a carrier, no more than its buy order", PRC.takes(1227, 300, carrier=True) == 300 and PRC.takes(50, 0, carrier=True) == 0)

print("== every commodity the Rhino digs is shared, not thirteen ==")
MARKET = {"timestamp": "2026-11-25T22:54:13Z", "event": "Market", "MarketID": 4403660547,
          "StationName": "Elvstrom's Pride", "StationType": "Coriolis", "StarSystem": "Col 285 Sector OL-V b3-6",
          "Items": [
              {"Name": "$monazite_name;", "Name_Localised": "Monazite", "SellPrice": 182986, "BuyPrice": 183013, "Demand": 0, "Stock": 0},
              {"Name": "$uraninite_name;", "Name_Localised": "Uraninite", "SellPrice": 1620, "BuyPrice": 1621, "Demand": 0, "Stock": 0},
              {"Name": "$alexandrite_name;", "Name_Localised": "Alexandrite", "SellPrice": 69322, "BuyPrice": 69332, "Demand": 0, "Stock": 0},
              {"Name": "$iridium_name;", "Name_Localised": "Iridium", "SellPrice": 322961, "BuyPrice": 0, "Demand": 6339, "Stock": 0},
              {"Name": "$tea_name;", "Name_Localised": "Tea", "SellPrice": 1500, "BuyPrice": 1400, "Demand": 50, "Stock": 9}]}
old = EDO.parse_market(MARKET)
check("the fault as it was: Monazite is not one of the first thirteen",
      "Monazite" not in [i["commodity"] for i in old["items"]], [i["commodity"] for i in old["items"]])
new = EDO.parse_market(MARKET, known=SV.known_commodity)
names = [i["commodity"] for i in new["items"]]
check("with the survey's own list, Monazite, Uraninite and Alexandrite go up with Iridium",
      names == ["Monazite", "Uraninite", "Alexandrite", "Iridium"], names)
check("at the price the board listed, Demand 0 and all",
      new["items"][0]["sell"] == 182986 and new["items"][0]["demand"] == 0, new["items"][0])
check("what the Rhino does not dig is still not shared", "Tea" not in names)
check("every commodity on the survey's list is known to it by the game's own symbol",
      all(SV.known_commodity("$%s_name;" % SV.fold(name).replace(" ", "").replace("-", "")) == name
          for name in ("Monazite", "Alexandrite", "Uraninite", "Haematite", "Rhodplumsite", "Serendibite")),
      [name for name in SV.KNOWN_COMMODITIES if not SV.known_commodity(name)])
check("the reader shares by that list", "known=SV.known_commodity" in read("journal.py"))

print("== the quote on docking ==")
market = EDO.parse_market(MARKET, only_surface=False, namer=SV.english_name)
found = PS.quote({"Monazite": 1227}, market)
check("a hold of Monazite at a station with Demand 0 is quoted, whole",
      found is not None and found["tonnes"] == 1227 and found["credits"] == 1227 * 182986 and not found["unsold"], found)
carrier = dict(market, station_type="FleetCarrier")
check("at a fleet carrier with no buy order it is not", PS.quote({"Monazite": 1227}, carrier) is None)

print("== sell one tonne first ==")
hint = PS.one_first("Monazite")
check("the hint says to sell 1 t and why", hint.startswith("Sell 1 t of Monazite first") and "merits" in hint, hint)
line = PS.after_sale("Monazite", 1, 182986, 150, 1226)
check("after it: what a tonne was paid, and what the rest of the hold comes to",
      line == "1 t of Monazite sold here: 182,986 cr and 150 merits a tonne. The 1,226 t still aboard: "
              "about 224,340,836 cr and 183,900 merits.", line)
check("with no merits paid, credits only",
      PS.after_sale("Monazite", 1, 182986, 0, 1226) == "1 t of Monazite sold here: 182,986 cr a tonne. "
      "The 1,226 t still aboard: about 224,340,836 cr.", PS.after_sale("Monazite", 1, 182986, 0, 1226))
check("with nothing left aboard there is nothing to work out", PS.after_sale("Monazite", 1227, 182986, 366758, 0) == "")
check("a bigger sale is worked out by the tonne",
      PS.after_sale("Monazite", 200, 182986, 59800, 100).startswith("200 t of Monazite sold here: 182,986 cr and 299 merits a tonne. The 100 t"))

print("== the merits of one sale, when the game pays them in two lines ==")


def sale(when, count, total):
    return {"event": "MarketSell", "when": when, "commodity": "Monazite", "count": count, "total": total,
            "avg_paid": 0}


def merits(when, gained, total):
    return {"event": "PowerplayMerits", "when": when, "merits": gained, "total": total}


rate = SV.MeritRate()
rate.observe(sale("2026-11-25T22:54:00Z", 1, 182986))
rate.observe(merits("2026-11-25T22:54:00Z", 150, 2989829))
rate.observe(sale("2026-11-25T22:54:07Z", 1226, 224340836))
check("the first line of merits is paired with the sale", rate.observe(merits("2026-11-25T22:54:21Z", 183304, 3173133)) is True)
check("the second, the same second, is the same sale's", rate.observe(merits("2026-11-25T22:54:21Z", 183304, 3356437)) is True)
big = [p for p in rate.pairs if p["tonnes"] == 1226]
check("so the sale is on record once, with both", len(big) == 1 and big[0]["merits"] == 366608, big)
check("a line of merits minutes later, with no sale before it, is not",
      rate.observe(merits("2026-11-25T22:59:21Z", 40, 3356477)) is False and big[0]["merits"] == 366608)
check("read again from the top of the journal, nothing is counted twice",
      (rate.observe(sale("2026-11-25T22:54:07Z", 1226, 224340836)) or True)
      and (rate.observe(merits("2026-11-25T22:54:21Z", 183304, 3173133)) or True)
      and (rate.observe(merits("2026-11-25T22:54:21Z", 183304, 3356437)) or True)
      and len([p for p in rate.pairs if p["tonnes"] == 1226]) == 1
      and [p for p in rate.pairs if p["tonnes"] == 1226][0]["merits"] == 366608, rate.pairs)
check("what a tonne is paid is from both", abs(rate.per_tonne("Monazite") - (150 + 366608) / 1227.0) < 0.001, rate.per_tonne("Monazite"))

print("== in the app ==")
import edsmt as A            # noqa: E402

NOW = SV._epoch("2026-11-25T23:10:00Z")
check("a price shared an hour ago reads its age, not 'age unknown'",
      A.price_age("2026-11-25T22:54:13+00:00", NOW)[0] == "15 min ago", A.price_age("2026-11-25T22:54:13+00:00", NOW))
rows = [dict(PORT, seen="2026-11-25T22:54:13+00:00", source="community"),
        {"commodity": "Iridium", "sell": 322961, "demand": 6339, "station": "Elvstrom's Pride",
         "station_type": "Coriolis", "system": "Col 285 Sector OL-V b3-6", "seen": "2026-11-25T22:54:13+00:00"},
        {"commodity": "Monazite", "sell": 250000, "demand": 0, "station": "K7B-G5X", "station_type": "FleetCarrier",
         "system": "Col 285 Sector OL-V b3-6", "seen": "2026-11-25T22:54:13+00:00"}]
shown = A.system_price_rows(rows, best_only=False)
check("System prices lists Monazite at the station, Demand 0 and all",
      [(r["commodity"], r["station"]) for r in shown] == [("Iridium", "Elvstrom's Pride"), ("Monazite", "Elvstrom's Pride")],
      [(r["commodity"], r["station"], r["sell"]) for r in shown])
judged = A.judge_prices(rows, now=NOW)
check("an estimate may use it: fresh, and the carrier's left out",
      [(r["commodity"], r["station"], r["stale"]) for r in judged if r["commodity"] == "Monazite"]
      == [("Monazite", "Elvstrom's Pride", False)], [(r["commodity"], r["station"], r["stale"]) for r in judged])
import finder as FD          # noqa: E402
check("Find's price tables keep it too", FD.why_hidden(dict(PORT), None, kind="sell") != "no_demand"
      and FD.why_hidden(dict(PORT, station_type="FleetCarrier"), None, kind="sell") == "no_demand")

book = SV.MarketBook(tempfile.mkdtemp(prefix="book-", dir=TMP))
book.note_market(market)
merged = A.with_own_reads({"system": "Col 285 Sector OL-V b3-6", "rows": [
    {"commodity": "Iridium", "sell": 300000, "demand": 6000, "station": "Elvstrom's Pride",
     "system": "Col 285 Sector OL-V b3-6", "seen": "2026-11-20T10:00:00+00:00", "source": "community"}]}, book)
by = {(r["commodity"], r["station"]): r for r in merged}
check("System prices adds the commander's own read of a board in that system",
      ("Monazite", "Elvstrom's Pride") in by and by[("Monazite", "Elvstrom's Pride")]["source"] == SV.OWN_SOURCE, sorted(by))
check("and his newer read of a price replaces the map's older one",
      by[("Iridium", "Elvstrom's Pride")]["sell"] == 322961 and by[("Iridium", "Elvstrom's Pride")]["source"] == SV.OWN_SOURCE,
      by[("Iridium", "Elvstrom's Pride")])
older = A.with_own_reads({"system": "Col 285 Sector OL-V b3-6", "rows": [
    {"commodity": "Iridium", "sell": 330000, "demand": 6000, "station": "Elvstrom's Pride",
     "system": "Col 285 Sector OL-V b3-6", "seen": "2026-11-26T10:00:00+00:00", "source": "community"}]}, book)
check("the map's newer one is kept over his older read",
      {(r["commodity"], r["station"]): r for r in older}[("Iridium", "Elvstrom's Pride")]["sell"] == 330000)
check("a read in another system is not added",
      A.with_own_reads({"system": "Sol", "rows": []}, book) == [])
source = read("edsmt.py")
check("the page uses it", "with_own_reads(" in source.split("def system_results")[1].split("\n    def ")[0])
check("the hint and the line after a sale are wired", "PS.one_first(" in source and "PS.after_sale(" in source)
check("pricerules is in both build specs", all('"pricerules"' in read("build", s)
                                                for s in ("EDSMT.spec", "EDSMT-onefile.spec")))
guide = read("docs", "GUIDE.md")
check("the guide says a station buys at Demand 0, and to sell one tonne first",
      "Demand 0" in guide and "Sell 1 t first" in guide)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
