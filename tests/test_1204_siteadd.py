"""1.204: a mining location added without being there, kept as "no position
yet" until the signal is logged standing in it.

    python tests/test_1204_siteadd.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-siteadd-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import siteadd as SAD  # noqa: E402
import survey as SV  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


def refused(*args):
    try:
        SAD.read(*args)
    except ValueError as exc:
        return str(exc)
    return ""


print("== what can be typed ==")
check("the end of a body's name", SAD.full_body("Ega", "A 1") == "Ega A 1"
      and SAD.full_body("Ega", "3 a") == "Ega 3 a")
check("a whole name, or a name of its own, is left",
      SAD.full_body("Ega", "Ega A 1") == "Ega A 1" and SAD.full_body("Sol", "Mercury") == "Mercury")
check("no system, no body: refused", refused("", "A 1", "", "") == SAD.NEEDS_SYSTEM
      and refused("Ega", " ", "", "") == SAD.NEEDS_BODY)
for bad in ("0", "41", "two", "-1", "1.5"):
    check("signal %r is refused" % bad, "1 to 40" in refused("Ega", "A 1", bad, ""))
got = SAD.read(" Ega ", "A 1", "02", "monazite, Ruby,Monazite")
check("read, each material once", got == {"system": "Ega", "body": "Ega A 1", "number": "2",
                                          "names": ["Monazite", "Ruby"], "spot": None}, got)
check("a material nobody knows is refused by name", "Cheese" in refused("Ega", "A 1", "", "Ruby, Cheese"))
check("a position is read", SAD.read("Ega", "A 1", "", "", "21.4 S, 63.9 E")["spot"] == (-21.4, 63.9))
for bad in ("here", "95, 10", "10, 200"):
    check("position %r is refused, saying how" % bad,
          refused("Ega", "A 1", "", "", bad) == SAD.NEEDS_POSITION)

print("== the records ==")
store = SV.Survey(os.path.join(TMP, "book"))
row, what = SAD.record(store, SAD.read("Ega", "A 1", "", "Ruby"), "Bea")
check("the next number free, no position, no visit claimed",
      (what, row["location"], row["lat"], row["recorded"]) == ("new", "1", "", ""), row)
row, what = SAD.record(store, SAD.read("Ega", "A 1", "1", "Ruby, Monazite"))
check("again: what is new is added", what == "more" and store.offered(row) == ["Ruby", "Monazite"])
check("nothing new: said so", SAD.record(store, SAD.read("Ega", "A 1", "1", "Ruby"))[1] == "same")
row, _what = SAD.record(store, SAD.read("Ega", "A 1", "1", "", "10, 20"))
check("a position given later is filled in", SAD.placed(row) and store.offered(row) == ["Ruby", "Monazite"])
row, what = SAD.record(store, SAD.read("Ega", "A 1", "1", "", "30, 40"))
check("one already known is never moved", what == "same" and float(row["lat"]) == 10.0)
check("the next one is 2", SAD.record(store, SAD.read("Ega", "A 1", "", ""))[0]["location"] == "2")
check("it is kept", len(SV.Survey(os.path.join(TMP, "book")).locations) == 2)

print("== the app ==")
import edsmt as A  # noqa: E402

os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": TMP}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.share = lambda record, tonnes=None: None
said = []
app.say = lambda text, colour=None: said.append(text)
app.here = lambda: ("Ega", "Ega A 1")
app.tick = lambda: None
app.redraw = lambda: None
app.game = None
window = app.open_add_site()
check("the window has the system in it", window.boxes["system"].get() == "Ega")
window.go()
check("no body: it says so and stays", window.winfo_exists() and window.status.cget("text") == SAD.NEEDS_BODY)
window.boxes["body"].insert(0, "A 1")
window.boxes["number"].insert(0, "3")
window.boxes["names"].set("Monazite, Ruby")
window.go()
row = app.store.location("Ega", "Ega A 1", "3") or {}
check("added with the game shut", row and row["lat"] == "" and app.store.offered(row) == ["Monazite", "Ruby"], row)
check("its materials are kept to be shared as seen at signal 3",
      sorted(app.seen_book().mine("Ega", "Ega A 1", "3")) == ["Monazite", "Ruby"], app.seen_book().places)
check("said with what comes next", "no position yet" in said[-1] and "signal 3" in said[-1], said[-1:])
check("a location added with no number is not: its number is only ours",
      app.add_site("Ega", "Ega A 2", "", "Gold") and len(app.seen_book().places) == 1, app.seen_book().places)
check("the window closes", not window.winfo_exists())


def words(widget):
    found = []
    for child in widget.winfo_children():
        try:
            found.append(str(child.cget("text")))
        except Exception:
            pass
        found += words(child)
    return found


check("the signals list says it has no position",
      any("Signal 3" in text and "no pos" in text for text in words(app.location_box_list)),
      words(app.location_box_list))

sites = A.SitesWindow(app)
sites.location_added(row)
check("My sites lists it and says so too", SAD.NO_POSITION in sites.detail_title.cget("text"),
      sites.detail_title.cget("text"))
sites.destroy()


class Here:
    has_position, in_srv, detected_type, target_signal, cmdr = True, True, "", "", "Bea"
    system, body, lat, lon, radius_m, heading = "Ega", "Ega A 1", 10.0, 20.0, 1500000.0, 0

    def body_temperature(self):
        return 180.0

    def mining_signals(self, body=None):
        return 6


app.game = Here()
app.location_box.set("3")
app.log_location()
row = app.store.location("Ega", "Ega A 1", "3")
check("logged standing in it: the position is filled in, the materials kept",
      SAD.placed(row) and float(row["lat"]) == 10.0
      and app.store.offered(row) == ["Monazite", "Ruby"], row)
app.destroy()
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
