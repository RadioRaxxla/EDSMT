"""1.204: a Mining run section - mining for profit or for merits.

This session asks one thing, Profit or Merits, and remembers it. Profit
suggests the station that pays most for what is aboard; Merits a station
where the sale should earn merits for the pledged Power. Est. value and Est.
merits then use that station (or the one chosen), not the best price seen
anywhere. With no prices, no pledge or no system that counts it says so.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_miningrun.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-miningrun-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import powerplay as PW     # noqa: E402
import sellplan as SP      # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import miningrun as MR
except Exception as exc:   # noqa: BLE001
    print("  FAIL  miningrun did not load: %s" % exc)
    print("\nFAILURES: 1")
    sys.exit(1)

NOW = time.time()


def iso(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def make_book(name, pledged=True):
    book = PW.PowerBook(os.path.join(TMP, name))
    if pledged:
        book.observe({"kind": "pledge", "event": "Powerplay", "power": "Jerome Archer",
                      "when": iso(NOW - 86400)})
    for system, power, state, pos in (
            ("HIP 29200", "Jerome Archer", "Fortified", (0.0, 0.0, 0.0)),
            ("HIP 28870", "", "Unoccupied", (12.4, 0.0, 0.0)),
            ("Ngalinn", "", "Unoccupied", (17.9, 3.0, 0.0)),
            ("Far Reach", "", "Unoccupied", (25.0, 0.0, 0.0)),
            ("Lalande 4141", "Zemina Torval", "Exploited", (26.0, 0.0, 0.0))):
        book.observe(PW.system_note({
            "event": "FSDJump", "timestamp": iso(NOW - 3600), "StarSystem": system,
            "SystemAddress": 1, "StarPos": list(pos), "ControllingPower": power,
            "PowerplayState": state, "Powers": [power] if power else []}))
    return book


PRICES = {
    "Monazite": [("Lalande 4141", "Hutton Hub", 312000, 26.0),
                 ("Ngalinn", "Burbank Port", 298500, 18.2),
                 ("HIP 28870", "Kopal Station", 289000, 12.4),
                 ("HIP 29200", "Archer's Rest", 241000, 0.0)],
    "Platinum": [("Lalande 4141", "Hutton Hub", 251000, 26.0),
                 ("HIP 28870", "Kopal Station", 236000, 12.4),
                 ("Ngalinn", "Burbank Port", 233000, 18.2)],
}


def rows_for(name):
    return [{"system": s, "station": st, "sell": p, "demand": 5000, "distance_ly": d,
             "stale": False, "age_s": 3600, "seen": iso(NOW - 3600)}
            for s, st, p, d in PRICES.get(name, [])]


class Rate:
    def per_credit(self, name=None):
        return 1.0 / 1200.0

    def per_tonne(self, name=None):
        return 200.0


HOLD = {"Monazite": 138, "Platinum": 14}
STATIONS = SP.whole_hold(HOLD, rows_for, top=0)
BOOK = make_book("pledged")

print("\n-- the question --")
check("two answers, Profit and Merits", MR.GOALS == ("Profit", "Merits"))
check("an answer is read whatever its case", MR.goal_of("merits") == "Merits"
      and MR.goal_of(" PROFIT ") == "Profit" and MR.goal_of("") == "" and MR.goal_of("x") == "")
plan = MR.recommend("", [])
check("unanswered, it asks, and suggests nothing", plan["pick"] is None
      and "profit or for merits" in plan["lines"][0].lower(), plan)

print("\n-- Profit --")
choices = MR.options("Profit", STATIONS, BOOK, Rate(), HOLD, "HIP 29200", "HIP 29200")
plan = MR.recommend("Profit", choices, book=BOOK, origin="HIP 29200")
check("the richest station for the whole hold", plan["pick"]["station"] == "Hutton Hub", plan["pick"])
check("said with the station, system, distance and credits",
      "Hutton Hub" in plan["lines"][0] and "Lalande 4141" in plan["lines"][0]
      and "26.0 Ly" in plan["lines"][0] and "Cr" in plan["lines"][0], plan["lines"])
check("and that selling there earns no merits", any("no merits" in l for l in plan["lines"]), plan["lines"])
check("every station is on the list to choose from", len(plan["options"]) == 4, len(plan["options"]))
chosen = MR.recommend("Profit", choices, picked=("ngalinn", "burbankport"), book=BOOK)
check("a station chosen from the list is the one in force", chosen["chosen"]
      and chosen["pick"]["station"] == "Burbank Port" and chosen["lines"][0].startswith("Your choice"),
      chosen["lines"])
gone = MR.recommend("Profit", choices, picked=("nowhere", "none"), book=BOOK)
check("a choice no longer on the list falls back to the suggestion",
      not gone["chosen"] and gone["pick"]["station"] == "Hutton Hub")
empty = MR.recommend("Profit", MR.options("Profit", [], BOOK), book=BOOK)
check("no prices: it says so, and what it knows", empty["pick"] is None
      and "No price" in empty["lines"][0] and "Check prices" in empty["lines"][0], empty["lines"])
check("without a Powerplay record Profit still works",
      MR.recommend("Profit", MR.options("Profit", STATIONS))["pick"]["station"] == "Hutton Hub")

print("\n-- Merits --")
choices = MR.options("Merits", STATIONS, BOOK, Rate(), HOLD, "HIP 29200", "HIP 29200")
names = [c["system"] for c in choices]
check("only systems where the sale counts", set(names) == {"Ngalinn", "HIP 28870", "HIP 29200"}, names)
check("a rival's system is left out", "Lalande 4141" not in names)
plan = MR.recommend("Merits", choices, book=BOOK, origin="HIP 29200")
check("most merits first: Ngalinn, inside the Fortified system's 20 Ly",
      plan["pick"]["system"] == "Ngalinn" and plan["pick"]["rule"] == PW.EXPAND, plan["pick"])
check("with an estimate of the merits", plan["pick"]["merits"] and any("merits" in l for l in plan["lines"]))
check("and the rule said in one line, with both ranges",
      any("20 Ly" in l and "30 Ly" in l and "same system" in l for l in plan["lines"]),
      plan["lines"])
check("with nothing left 'to be confirmed'",
      not any("to be confirmed" in l.lower() for l in plan["lines"]), plan["lines"])
no_pledge = make_book("free", pledged=False)
plan = MR.recommend("Merits", MR.options("Merits", STATIONS, no_pledge, Rate(), HOLD), book=no_pledge)
check("no pledge: says it cannot tell", plan["pick"] is None
      and "No pledge" in plan["lines"][0], plan["lines"])
far_only = SP.whole_hold(HOLD, lambda n: [r for r in rows_for(n) if r["system"] == "Lalande 4141"], top=0)
plan = MR.recommend("Merits", MR.options("Merits", far_only, BOOK, Rate(), HOLD, "HIP 29200", "HIP 29200"),
                    book=BOOK, origin="HIP 29200")
check("no priced market where it counts: names the systems that would",
      plan["pick"] is None and "HIP 28870" in plan["lines"][0] and "Ngalinn" in plan["lines"][0]
      and "Far Reach" not in plan["lines"][0], plan["lines"])
plan = MR.recommend("Merits", [], book=BOOK, origin="Lalande 4141")
check("nothing in the record counts: says the record only knows where you have been",
      plan["pick"] is None and "not visited" in plan["lines"][0], plan["lines"])
check("nothing aboard: says so", "Nothing mined aboard" in MR.recommend("Merits", [], aboard=False)["lines"][0])

print("\n-- the ranges, in one place --")
check("Fortified 20 Ly, Stronghold 30 Ly, as named constants",
      PW.FORTIFIED_REACH_LY == 20.0 and PW.STRONGHOLD_REACH_LY == 30.0
      and PW.REACH_LY == {"Fortified": 20.0, "Stronghold": 30.0})
with open(os.path.join(REPO, "powerplay.py"), encoding="utf-8") as handle:
    pp_src = handle.read()
check("and no note left that they are unsure",
      "to be confirmed" not in " ".join(pp_src.lower().split()).replace("# ", ""))

print("\n-- the station in force prices the estimate --")
pick = MR.recommend("Merits", choices, book=BOOK)["pick"]
check("price_for reads the station's own price", MR.price_for(pick, "monazite") == 298500
      and MR.price_for(pick, "Gold") == 0)
check("the basis names the station", "Burbank Port" in MR.basis(pick, {"run"})
      and "best price known" in MR.basis(pick, {"run", "fresh"}))
lines = [{"commodity": "Monazite", "tonnes": 138}, {"commodity": "Platinum", "tonnes": 14}]
got = MR.unsold_merits(Rate(), lines, {}, pick)
check("Est. merits at that station's prices",
      abs(got - (138 * 298500 + 14 * 233000) / 1200.0) < 1, got)
nowhere = dict(pick, counts=False)
check("a station where the sale earns nothing: no merits to come",
      MR.unsold_merits(Rate(), lines, {}, nowhere) == 0.0)
check("not known whether it counts: the app keeps its own estimate",
      MR.unsold_merits(Rate(), lines, {}, dict(pick, counts=None)) is None)

print("\n-- the app --")
import edsmt as A    # noqa: E402

check("the answer is a setting, unanswered to begin with",
      A.DEFAULT_SETTINGS.get("mining_run_goal") == "", A.DEFAULT_SETTINGS.get("mining_run_goal"))
check("it has a tip", "profit" in A.SETTING_TIPS.get("mining_run_goal", "").lower())
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    src = handle.read()
check("Settings has a control for it", 'self._choice(body, "mining_run_goal"' in src)


class Books:
    pass


class Fake:
    session_estimate = A.EDSMT.session_estimate

    def __init__(self, pick):
        self._pick = pick
        self.merits = Rate()
        self.earnings = Books()

    def best_price(self, name):
        return 400000, None, "fresh"

    def mining_run_pick(self):
        return self._pick


run = {"started": iso(NOW - 3600), "ended": iso(NOW), "mined": "Monazite:138;Platinum:14",
       "sold": "", "credits": "0"}
before = Fake(None).session_estimate(run)
check("no station in force: the best price, as before", before["value"] == 152 * 400000, before["value"])
est = Fake(pick).session_estimate(run)
check("Est. value uses the station the run sells at, not the best price seen",
      est["value"] == 138 * 298500 + 14 * 233000, est["value"])
check("and says it was priced there", "run" in est["kinds"], est["kinds"])
check("Est. merits to come at that station",
      abs((est["merits_unsold"] or 0) - (138 * 298500 + 14 * 233000) / 1200.0) < 1, est["merits_unsold"])
est = Fake(nowhere).session_estimate(run)
check("a station where nothing counts: no merits to come", est["merits_unsold"] == 0.0,
      est["merits_unsold"])

print("\n-- the section on This session --")
J = os.path.join(TMP, "journals")
os.makedirs(J, exist_ok=True)
os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION, "journal_dir": J,
               "earnings_page": "This session"}, handle)
app = A.EDSMT()
app.settings["tools_as_tabs"] = False
app.updates.check = lambda *a, **k: None


def pump(times=6):
    settled(app, times)


app.watcher.system = "HIP 29200"
app.watcher.holds = {"Ship": dict(HOLD)}
app.powerbook = BOOK
app.merits = Rate()
app.sell_rows_for = rows_for
pump(4)
win = app.open_earnings()
pump(4)
check("the section is on This session", getattr(win, "run_box", None) is not None
      and win.run_box.master is win.session_page, getattr(win, "run_box", None))
check("it asks first", "profit or for merits" in win.run_words.cget("text").lower(),
      win.run_words.cget("text"))
win.set_run_goal("Merits")
pump(2)
check("the answer is remembered", app.settings.get("mining_run_goal") == "Merits")
with open(A.SETTINGS_FILE, encoding="utf-8") as handle:
    check("and saved", json.load(handle).get("mining_run_goal") == "Merits")
check("and it suggests where to sell for merits", "Burbank Port" in win.run_words.cget("text"),
      win.run_words.cget("text"))
check("the app's station in force is that one",
      (app.mining_run_pick() or {}).get("station") == "Burbank Port")
win.set_run_goal("Profit")
pump(2)
check("Profit suggests the richest", "Hutton Hub" in win.run_words.cget("text"),
      win.run_words.cget("text"))
labels = list(win.run_pick.cget("values"))
check("the list to choose from has every station", len(labels) == 4, labels)
win.pick_run_station(labels[2])
pump(2)
check("a station chosen is the one in force", app.mining_run_pick()["station"]
      == win.run_plan()["options"][2]["station"] and "Your choice" in win.run_words.cget("text"),
      win.run_words.cget("text"))
try:
    app.destroy()
except Exception:
    pass

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
