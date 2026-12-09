"""1.202: three rules for what a file brings in.

 - A share line pasted from a chat is a find somebody else posted. It is kept
   for whoever pastes it, marked as not theirs, and never sent to the
   community map under their name.

 - A find from another tool with no location number is never filed under
   signal 1, whichever way it came in. The other tool writes 0, or nothing,
   when the number was not known. From its bookmark file that was already
   so; from share lines pasted out of a chat it was not.
 - The finds counted for a session are the ones the commander marked in it.
   A file imported while a session runs adds nothing to that count, whatever
   date its rows carry or are given.

    python3.12 tests/test_1202_importrules.py
"""
import base64
import json
import os
import sys
import tempfile
import time
import types
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-importrules-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import importers as IM      # noqa: E402
import survey as SV         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


R = 2_100_000.0
HOME = (12.5, -45.5)


def at(bearing, metres):
    return SV.destination(HOME[0], HOME[1], bearing, metres, R)


def code(record, prefix="Spot"):
    raw = json.dumps(record, separators=(",", ":")).encode("utf-8")
    return prefix + ":" + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode("ascii")


def spot(commodity, bearing, metres, **more):
    lat, lon = at(bearing, metres)
    record = {"system": "Ega", "planet_name": "Ega 1", "planet_radius": R,
              "latitude": lat, "longitude": lon, "location_index": 2,
              "commodity": commodity, "rigs": 4, "amount": "High", "density": "Medium"}
    record.update(more)
    for key in [k for k, v in record.items() if v is None]:
        del record[key]
    return record


def fresh(name):
    store = SV.Survey(os.path.join(TMP, name))
    store.set_location("Ega", "Ega 1", "2", lat=HOME[0], lon=HOME[1], radius_m=R)
    return store


# ---------------------------------------------------------------------------
print("== a pasted share line with no location number ==")
text = "\n".join(["look at these o7",
                  code(spot("Platinum", 0, 800)),
                  code(spot("Gold", 45, 900, location_index=0)),
                  code(spot("Osmium", 90, 900, location_index=None)),
                  code(spot("Rutile", 135, 900, location_index="x")),
                  code(spot("Bauxite", 180, 900, location_index=7))])
source = IM.read_text(text)
check("the lines are read as share lines", source.kind == IM.KIND_LINES and len(source.finds) == 5,
      (source.kind, len(source.finds), source.error))
by = {f["commodity"]: f for f in source.finds}
check("a line with number 0 is not filed under signal 1",
      by["Gold"]["location"] == IM.NO_LOCATION, by["Gold"]["location"])
check("nor one with no number at all", by["Osmium"]["location"] == IM.NO_LOCATION, by["Osmium"]["location"])
check("nor one whose number is not a number", by["Rutile"]["location"] == IM.NO_LOCATION, by["Rutile"]["location"])
check("a line with a number keeps it", by["Platinum"]["location"] == "2" and by["Bauxite"]["location"] == "7",
      (by["Platinum"]["location"], by["Bauxite"]["location"]))
store = fresh("lines")
plan = IM.make_plan(source, store)
check("the preview counts them", any("3 with no location recorded" in line for line in plan.details()),
      plan.details())
result = IM.apply(plan, store, tempfile.mkdtemp(dir=TMP))
check("it imports all five", result["ok"] and result["taken"] == 5, result)
check("the unplaced ones sit under the named location",
      sorted(d["commodity"] for d in store.at("Ega", "Ega 1", IM.NO_LOCATION)) == ["Gold", "Osmium", "Rutile"],
      [d["commodity"] for d in store.at("Ega", "Ega 1", IM.NO_LOCATION)])
check("nothing is filed under signal 1", store.location("Ega", "Ega 1", "1") is None
      and not store.at("Ega", "Ega 1", "1"))
sent = [row["type"] for row in IM.community_rows(result["records"])]
check("a line with no location number is not sent to the map",
      not {"Gold", "Osmium", "Rutile"} & set(sent), sent)

print("== a pasted share line is never the importer's ==")
check("every find from a pasted line is marked as not yours",
      all(f.get("not_mine") and f.get("pasted") for f in source.finds), source.finds)
check("the preview says so", any("5 from pasted share lines" in line and "never sent" in line
                                 for line in plan.details()), plan.details())
check("and does not call them the other tool's", not any("came to the other tool" in line
                                                         for line in plan.details()), plan.details())
check("nothing in it may be shared", not IM.shareable(plan))
check("none is handed on to be sent", result["records"] == [] and sent == [], (result["records"], sent))
check("all five are counted as kept for you", result["kept"] == 5, result.get("kept"))
check("each is stored marked as not yours",
      len(store.deposits) == 5 and all(d["cmdr"] == IM.NOT_MINE for d in store.deposits),
      [d.get("cmdr") for d in store.deposits])
check("and its note says where it came from",
      all("it came from a pasted share line" in d["notes"] and IM.imported(d) for d in store.deposits),
      [d["notes"] for d in store.deposits][:1])
check("a find sent by hand in the upload's own shape is still refused there",
      IM.community_rows([dict(d) for d in store.deposits]) == [])


class Plan:
    def __init__(self, new):
        self.new = new


check("a find of your own with a number may be shared",
      IM.shareable(Plan([{"location": "2"}])) and IM.shareable(Plan([{"location": "2", "not_mine": False}])))
check("one with no number, or somebody else's, may not",
      not IM.shareable(Plan([{"location": IM.NO_LOCATION}, {"location": "2", "not_mine": True}]))
      and not IM.shareable(Plan([])))

print("== one rule for every way in ==")
check("0, nothing and words are not a place",
      not IM.placed(0) and not IM.placed(None) and not IM.placed("") and not IM.placed("x")
      and not IM.placed(2.5) and not IM.placed(1000) and not IM.placed(-1))
check("1 to 999 is", IM.placed(1) and IM.placed("2") and IM.placed(999) and IM.placed(7.0))

# ---------------------------------------------------------------------------
print("== a session's finds are the ones marked in it ==")
check("a row an import made is told by its note",
      IM.imported({"notes": IM._notes_for({"location": "2"}, "Share lines")}))
check("a row the commander logged is not", not IM.imported({"notes": "Mined 10/09/2026 01:05"})
      and not IM.imported({"notes": ""}) and not IM.imported({}))
check("nor one whose own note only mentions an import further down",
      not IM.imported({"notes": "Good patch\nImported from somewhere, he said"}))

import edsmt as A           # noqa: E402


def stamp(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


began = time.time() - 3600
run = {"started": stamp(began), "ended": stamp(began + 1800)}
note = IM._notes_for({"location": "2"}, "Share lines")
deposits = [
    {"commodity": "Platinum", "recorded": stamp(began + 60), "notes": ""},                 # marked in it
    {"commodity": "Gold", "recorded": stamp(began + 120), "notes": "Mined 01/01/2026 10:00"},
    {"commodity": "Osmium", "recorded": stamp(began + 300), "notes": note},                # imported in it
    {"commodity": "Rutile", "recorded": stamp(began + 600), "notes": note + "\nBorder walked"},
    {"commodity": "Bauxite", "recorded": stamp(began - 600), "notes": ""},                 # before it
    {"commodity": "Coltan", "recorded": stamp(began + 2400), "notes": ""},                 # after it
]
fake = types.SimpleNamespace(store=types.SimpleNamespace(deposits=deposits))
check("two marked in the session are counted, the two an import added are not",
      A.EDSMT.finds_in(fake, run) == 2, A.EDSMT.finds_in(fake, run))
check("with nothing imported the count is as before",
      A.EDSMT.finds_in(types.SimpleNamespace(store=types.SimpleNamespace(deposits=deposits[:2] + deposits[4:])),
                       run) == 2)
check("no session, no finds", A.EDSMT.finds_in(fake, {}) == 0)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
