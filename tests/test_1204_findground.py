"""1.204 (row 859): the Ground filter works in Find too.

The map and the scope could leave off deposits on ground marked too rough;
Find could not. It has the same choice now, and it is the same setting. A
shared find is judged by your own deposit at that spot, or by the ground the
community map gives with it. One with no mark stays and is counted.

    python tests/test_1204_findground.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-findground-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import finder as FD         # noqa: E402
import findground as FG     # noqa: E402
import markerfilter as MF   # noqa: E402
import ownfinds as OF       # noqa: E402

sys.path.insert(0, HERE)
from waitlib import settled   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def mine(commodity, terrain, lat, spot="1", body="Ega 1"):
    return {"system": "Ega", "body": body, "location": spot, "commodity": commodity,
            "rigs": "2", "amount": "High", "density": "High", "terrain": terrain,
            "lat": "%.6f" % lat, "lon": "20.000000"}


def find(commodity, lat, spot="1", planet="Ega 1", **more):
    return dict({"id": int(lat * 100), "system": "Ega", "planet": planet, "spot": spot,
                 "type": commodity, "rigs": 2, "amount": "High", "density": "High",
                 "lat": lat, "lon": 20.0, "uploader": "Quill"}, **more)


def site(planet, spot, types, **more):
    return dict({"system": "Ega", "planet": planet, "spot": spot, "types": types, "rigs": 4,
                 "intact_confidence": 0.9, "age_days": 1}, **more)


OWN = [mine("Platinum", "Easy", 1), mine("Osmium", "Slow", 2), mine("Gold", "Rough", 3, "2"),
       mine("Silver", "Not drivable", 4, "3"), mine("Iridium", "", 5, "4")]
# Yours, back from the map, and one more by somebody else with no mark.
FINDS = [find("Platinum", 1), find("Osmium", 2), find("Gold", 3, "2"), find("Silver", 4, "3"),
         find("Iridium", 5, "4"), find("Palladium", 6, "5")]
WANT = {"Any": ["Platinum", "Osmium", "Gold", "Silver", "Iridium", "Palladium"],
        "Hide not drivable": ["Platinum", "Osmium", "Gold", "Iridium", "Palladium"],
        "Hide rough": ["Platinum", "Osmium", "Iridium", "Palladium"],
        "Easy only": ["Platinum", "Iridium", "Palladium"]}

print("\n-- what a row's ground is --")
grounds = FG.Grounds(OWN)
for choice, want in WANT.items():
    got = [r["type"] for r in FINDS if grounds.verdict(r, choice, "search") != FG.HIDDEN]
    check("%s keeps %s" % (choice, ", ".join(want)), got == want, got)
    on_map = [r["commodity"] for r in MF.apply(OWN, {"filter": MF.from_settings({"map_filter_ground": choice})})]
    check("  and of yours, what the map keeps", [n for n in got if n != "Palladium"] == on_map, on_map)
check("one with no mark is said to be unmarked", grounds.verdict(FINDS[4], "Hide rough") == FG.UNMARKED
      and grounds.verdict(FINDS[5], "Hide rough") == FG.UNMARKED
      and grounds.verdict(FINDS[0], "Hide rough") == FG.KEPT)
check("the same rock on another body is not yours",
      grounds.verdict(find("Silver", 4, planet="Ega 2"), "Easy only") == FG.UNMARKED)
check("another spot on the body is not yours", grounds.verdict(find("Silver", 9), "Easy only") == FG.UNMARKED)
check("ground the map gives counts: hidden", grounds.verdict(find("Ruby", 9, terrain="rough"), "Hide rough") == FG.HIDDEN)
check("  or kept", grounds.verdict(find("Ruby", 9, terrain="Easy"), "Hide rough") == FG.KEPT)
check("  and a word not on the scale is no mark", grounds.verdict(find("Ruby", 9, terrain="Bog"), "Easy only") == FG.UNMARKED)
check("your own mark comes before the map's",
      grounds.verdict(find("Platinum", 1, terrain="Not drivable"), "Easy only") == FG.KEPT
      and grounds.verdict(find("Silver", 4, terrain="Easy"), "Hide rough") == FG.HIDDEN)
check("a row with no position is judged by the map's mark alone",
      grounds.verdict({"system": "Ega", "planet": "Ega 1", "type": "Silver"}, "Easy only") == FG.UNMARKED)
check("nonsense is unmarked, not an error", grounds.verdict(None, "Easy only") == FG.UNMARKED)

print("\n-- a site --")
check("goes when all of it known is too rough",
      grounds.verdict(site("Ega 1", "3", ["Silver"]), "Hide rough", "sites") == FG.HIDDEN)
check("stays for one deposit you would drive to",
      grounds.verdict(site("Ega 1", "1", ["Platinum", "Osmium"]), "Easy only", "sites") == FG.KEPT)
check("stays, unmarked, for a commodity you have not marked there",
      grounds.verdict(site("Ega 1", "3", ["Silver", "Ruby"]), "Hide rough", "intact") == FG.UNMARKED)
check("the map's mark for a site is read too",
      grounds.verdict(site("Ega 9", "1", ["Ruby"], terrain="Rough"), "Hide rough", "sites") == FG.HIDDEN)

print("\n-- the words --")
check("one", FG.unmarked_line(1) == "1 shown has no ground mark, so it stays.", FG.unmarked_line(1))
check("several", FG.unmarked_line(7) == "7 shown have no ground mark, so they stay.", FG.unmarked_line(7))
check("none says nothing", FG.unmarked_line(0) == "" and FG.left_out_line(0) == "")
check("the filter is named when it empties the list",
      FD.active_filters(FD.mode_spec(FD.find_spec(ground="Hide rough"), "sites")) == ["Ground: Hide rough"])
check("prices and Many systems do not have it", not FD.mode_spec(FD.find_spec(ground="Easy only"), "prices")["ground"]
      and "ground" not in FD.mode_filters("wide") and "ground" not in FD.mode_filters("bodies"))

print("\n-- a shared find, with the field and without --")
row = OF.from_wire(find("Ruby", 9, terrain="not drivable"))
check("from_wire reads it", row["terrain"] == "Not drivable", row)
check("  and it comes back with a find of yours", OF.as_deposit(row)["terrain"] == "Not drivable")
row = OF.from_wire(find("Ruby", 9))
check("without it the ground is unmarked", row["terrain"] == "" and "terrain" not in OF.as_deposit(row), row)

print("\n-- the window --")
import edonline as EDO   # noqa: E402


def _offline(*_args, **_kwargs):
    raise RuntimeError("offline in tests")


EDO.get_json = EDO.post_json = _offline
import edsmt as A   # noqa: E402

journals = os.path.join(TMP, "journals")
os.makedirs(journals, exist_ok=True)
os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION, "tour_done": True,
               "journal_dir": journals, "find_mode": "deposits"}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None


def pump(times=6):
    settled(app, times)


def listed(win, key="type"):
    return [r.get(key) for r in win._sorted(win._visible())]


def saved():
    return A.load_settings().get("map_filter_ground")


def pick(win, value):
    """Choose from the Ground box's list, the way a click does."""
    win.ground_box._dropdown_callback(value)
    pump(3)


try:
    pump()
    for own in OWN:
        app.store.add_deposit(**own)
    app.open_find()
    pump()
    win = app.finder
    win.set_mode("deposits")
    win.within.set(A.NO_DISTANCE_LIMIT)
    win.results("search", json.dumps({"deposits": FINDS, "complete": True}))
    pump()
    check("Find has a Ground box with the map's choices, on Any",
          list(win.ground_box.cget("values")) == list(MF.GROUND_CHOICES) and win.ground_box.get() == "Any",
          win.ground_box.get())
    label = win._labels["ground"]
    check("its name stands clear of it", win.ground_box.winfo_ismapped()
          and win.ground_box.winfo_rootx() - label.winfo_rootx() - label.winfo_width() >= 4,
          (label.winfo_rootx(), label.winfo_width(), win.ground_box.winfo_rootx()))
    check("on Any every row is listed and nothing is said of ground",
          listed(win) == WANT["Any"] and win.status.cget("text") == "6 result(s).", win.status.cget("text"))
    for choice in ("Hide not drivable", "Hide rough", "Easy only"):
        pick(win, choice)
        check("%s lists the right rows" % choice, listed(win) == WANT[choice], listed(win))
        words = win.status.cget("text")
        gone = 6 - len(WANT[choice])
        check("  the line says how many went and why",
              words.startswith("%d of 6 shown - %d hidden by your filters: %d on ground your Ground "
                               "filter leaves out." % (6 - gone, gone, gone)), words)
        check("  and how many have no mark", words.endswith("  -  2 shown have no ground mark, so they stay."), words)
        check("  it is remembered", saved() == choice, saved())
        check("  and it is the map's and the scope's", app.map_prefs()["filter"]["ground"] == choice)
    check("Copy all and Export have the same rows", len(win.csv_rows()[1]) == 3 and "Silver" not in win.as_text())

    given = FINDS + [find("Ruby", 8, "6", terrain="Rough"), find("Ruby", 9, "7")]
    win.results("search", json.dumps({"deposits": given, "complete": True}))
    pick(win, "Hide rough")
    left = [r["spot"] for r in win._visible() if r["type"] == "Ruby"]
    check("a shared find that comes with its ground is filtered; one without stays", left == ["7"], left)
    check("  and it is counted with the unmarked", "3 shown have no ground mark" in win.status.cget("text"),
          win.status.cget("text"))
    win.results("search", json.dumps({"deposits": [FINDS[3]], "complete": True}))
    check("when nothing is left the list says which filter did it",
          "Ground: Hide rough" in win._advice(), win._advice())

    win._filters.reset()
    pump(3)
    check("Reset leaves it: the setting is the map's as well",
          saved() == "Hide rough" and win.ground_box.get() == "Hide rough", saved())

    sites = [site("Ega 1", "1", ["Platinum", "Osmium"]), site("Ega 1", "3", ["Silver"]),
             site("Ega 1", "2", ["Gold", "Ruby"]), site("Ega 7", "1", ["Ruby"])]
    for tag in ("sites", "intact"):
        win.results(tag, json.dumps({"sites": sites, "complete": True}))
        pump(3)
        got = [(r["planet"], r["spot"]) for r in win._visible()]
        check("%s: the site all on Not drivable goes, the rest stay" % tag,
              got == [("Ega 1", "1"), ("Ega 1", "2"), ("Ega 7", "1")], got)
        check("  and two are said to be unmarked", "2 shown have no ground mark" in win.status.cget("text"),
              win.status.cget("text"))

    win.results("sell", json.dumps({"market": [{"commodity": "Silver", "station": "Hub", "system": "Ega",
                                               "sell": 50000, "demand": 900}], "community": []}))
    pump(3)
    check("a price is never judged by ground", len(win._visible()) == 1
          and "ground" not in win.status.cget("text"), win.status.cget("text"))
    check("and the box is not on screen for prices", not win.ground_box.winfo_ismapped())

    for own in app.store.deposits:
        own["recorded"] = own["checked_at"] = "2026-01-01T00:00:00Z"
    win.set_mode("due")
    win.search_due()
    pump(3)
    check("Due a check has the box", win.ground_box.winfo_ismapped())
    check("  and leaves out your own on rough ground",
          sorted(listed(win, "commodity")) == ["Iridium", "Osmium", "Platinum"], listed(win, "commodity"))
    words = win.status.cget("text")
    check("  and says so", "due a check." in words and "2 left out by Ground." in words
          and "1 shown has no ground mark" in words, words)

    print("\n-- one setting, wherever it is changed --")
    flt = app.open_map_filter()
    pump(3)
    check("the filter window opens on Find's choice", flt.ground.get() == "Hide rough", flt.ground.get())
    flt.ground.set("Hide not drivable")
    flt.apply()
    pump(3)
    check("Apply there changes Find's box and its list", win.ground_box.get() == "Hide not drivable"
          and sorted(listed(win, "commodity")) == ["Gold", "Iridium", "Osmium", "Platinum"],
          (win.ground_box.get(), listed(win, "commodity")))
    pick(win, "Easy only")
    check("Find's box changes an open filter window", flt.ground.get() == "Easy only", flt.ground.get())
    flt.destroy()
    platinum = next(d for d in app.store.deposits if d["commodity"] == "Platinum")
    painted = []
    paint = win._paint
    win._paint = lambda: (painted.append(1), paint())
    app.set_terrain(platinum, "Not drivable")
    del win._paint
    check("marking a Terrain redraws Find's list", painted and "Platinum" not in listed(win, "commodity"),
          listed(win, "commodity"))
    check("the mark goes with the find when it is shared",
          app.share_row(platinum).get("terrain") == "Not drivable", app.share_row(platinum).get("terrain"))
    check("  as the scale words it, and blank when you have not said",
          app.share_row(dict(platinum, terrain="rough"))["terrain"] == "Rough"
          and app.share_row(dict(platinum, terrain=""))["terrain"] == ""
          and app.share_row(dict(platinum, terrain="Bog"))["terrain"] == "")

    app.take_shared(True, json.dumps({"system": "Ega", "body": "Ega 5", "deposits": [
        find("Ruby", 8, planet="Ega 5", terrain="Rough"), find("Ruby", 9, planet="Ega 5")]}))
    rows = app.shared[("ega", "ega 5")]["rows"]
    check("the map's rows carry the ground given with a find, or none",
          [r["terrain"] for r in rows] == ["Rough", ""], rows)
    check("so the map filters it the same way", [r["terrain"] for r in MF.apply(rows, app.map_prefs())] == [""])
finally:
    try:
        app.destroy()
    except Exception:
        pass

app = A.EDSMT()
app.updates.check = lambda *a, **k: None
try:
    pump()
    app.open_find()
    pump()
    check("after a restart Find opens on it", app.finder.ground_box.get() == "Easy only", app.finder.ground_box.get())
finally:
    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
