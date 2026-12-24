"""1.204: the map and the scope can leave off deposits on ground marked too rough.

A deposit's editor has a Terrain box: Easy, Slow, Rough or Not drivable. The
map and scope filter now has Ground beside Amount and Density, and a deposit
whose ground was never marked stays, as one with no amount does.

    python tests/test_1204_groundfilter.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-groundfilter-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import markerfilter as MF   # noqa: E402
import survey as SV         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def row(name, terrain, amount="High"):
    return {"commodity": name, "deposit": {"commodity": name, "amount": amount, "terrain": terrain}}


ROWS = [row("Platinum", "Easy"), row("Osmium", "Slow"), row("Gold", "Rough"),
        row("Silver", "Not drivable"), row("Iridium", ""), row("Palladium", "easy")]


def kept(**settings):
    flt = MF.from_settings(settings)
    return [r["commodity"] for r in MF.apply(ROWS, {"filter": flt})]


print("\n-- the choice --")
check("the choices, mildest first", MF.GROUND_CHOICES == ("Any", "Hide not drivable", "Hide rough", "Easy only"),
      MF.GROUND_CHOICES)
check("the terrain scale is the editor's own", SV.TERRAIN_TIERS == ["Easy", "Slow", "Rough", "Not drivable"])
check("it is one of the map's settings, Any until chosen",
      "map_filter_ground" in MF.KEYS and MF.DEFAULTS["map_filter_ground"] == "Any"
      and MF.from_settings({})["ground"] == "Any")
check("a setting that is nonsense reads as Any", MF.from_settings({"map_filter_ground": "Bumpy"})["ground"] == "Any")
check("an older call that gives no ground saves Any",
      MF.to_settings([], "Any", "Any", True)["map_filter_ground"] == "Any")
check("and one that does saves it",
      MF.to_settings([], "Any", "Any", True, "hide rough")["map_filter_ground"] == "Hide rough")

print("\n-- what it keeps --")
check("Any keeps everything", kept() == [r["commodity"] for r in ROWS] and not MF.narrows(MF.from_settings({})))
check("Hide not drivable drops only that", kept(map_filter_ground="Hide not drivable")
      == ["Platinum", "Osmium", "Gold", "Iridium", "Palladium"], kept(map_filter_ground="Hide not drivable"))
check("Hide rough drops Rough and Not drivable", kept(map_filter_ground="Hide rough")
      == ["Platinum", "Osmium", "Iridium", "Palladium"], kept(map_filter_ground="Hide rough"))
check("Easy only keeps Easy, however it was typed, and the unmarked",
      kept(map_filter_ground="Easy only") == ["Platinum", "Iridium", "Palladium"], kept(map_filter_ground="Easy only"))
check("a deposit with no ground marked always stays", all(
    "Iridium" in kept(map_filter_ground=choice) for choice in MF.GROUND_CHOICES))
check("it counts as narrowing", MF.narrows(MF.from_settings({"map_filter_ground": "Easy only"})))
check("it works with the other filters", kept(map_filter_ground="Hide rough",
                                              map_filter_commodities=["Osmium", "Gold"]) == ["Osmium"])
check("the window's line says it", MF.describe(MF.from_settings({"map_filter_ground": "Hide rough"}))
      == "Showing ground: hide rough.", MF.describe(MF.from_settings({"map_filter_ground": "Hide rough"})))
check("and says nothing of it on Any", MF.describe(MF.from_settings({})) == "Showing every deposit.")
check("a ground that is not on the scale is unmarked", MF.ground_rank("Bog") == -1 and MF.ground_rank(None) == -1
      and MF.ground_rank("not drivable") == 3)

print("\n-- the window --")
import edsmt as A   # noqa: E402

check("the app's settings start on Any", A.DEFAULT_SETTINGS.get("map_filter_ground") == "Any")
journals = os.path.join(TMP, "journals")
os.makedirs(journals, exist_ok=True)
os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": journals}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None


def pump(times=6):
    settled(app, times)


try:
    pump()
    win = app.open_map_filter()
    pump()
    check("the filter window has a Ground box", isinstance(getattr(win, "ground", None), A.ctk.CTkComboBox))
    check("with the four choices, on Any", list(win.ground.cget("values")) == list(MF.GROUND_CHOICES)
          and win.ground.get() == "Any", win.ground.get())
    win.ground.set("Hide rough")
    win.apply()
    saved = A.load_settings()
    check("Apply saves it", saved.get("map_filter_ground") == "Hide rough", saved.get("map_filter_ground"))
    check("and hands it to the map and the scope", app.map_prefs()["filter"]["ground"] == "Hide rough")
    check("the window says what is showing", "ground: hide rough" in win.status.cget("text"), win.status.cget("text"))
    win.clear()
    check("Show everything puts it back to Any", win.ground.get() == "Any"
          and A.load_settings().get("map_filter_ground") == "Any")
    win.geometry("460x356")
    pump(8)
    foot = win.status.winfo_rooty() + win.status.winfo_height()
    floor = win.winfo_rooty() + win.winfo_height()
    check("everything fits in the window at its smallest", win.status.winfo_ismapped() and foot <= floor,
          (foot, floor))
    win.destroy()
finally:
    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
