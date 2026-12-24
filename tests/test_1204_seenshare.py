"""1.204: a material noted at a location goes to the community map, and what
other commanders have noted is shown to you.

    xvfb-run -a python3.12 tests/test_1204_seenshare.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
TMP = tempfile.mkdtemp(prefix="edsmt-seenshare-")
os.environ["LOCALAPPDATA"] = os.environ["HOME"] = TMP

import edonline as EDO    # noqa: E402
import seennote as SN     # noqa: E402
import survey as SV       # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the list kept for each location --")
path = os.path.join(TMP, "book", SN.FILE_NAME)
book = SN.SeenBook(path)
check("no file is an empty book", book.load() is False and book.due() == [])
check("a note waits to go", book.change("Ega", "Ega 1", "2", ["gold"]) and book.due()[0]["names"] == ["Gold"], book.places)
check("the same one again changes nothing", book.change("ega", "EGA 1", "2", ["Gold"]) is False)
check("Ega 11 is not Ega 1 1", SN.place_key("Ega", "Ega 11", "2") != SN.place_key("Ega", "Ega 1 1", "2"))
entry = book.due(1000.0)[0]
book.sending(entry, 1000.0)
check("on its way it is not sent twice", book.due(1001.0) == [] and len(book.due(1000.0 + SN.RETRY_S)) == 1)
told = {"place": ["Ega", "Ega 1", "2"], "names": ["Gold"]}
check("no answer keeps it", book.answered(json.dumps(dict(told, error="timed out", refused=False))) is False
      and len(book.due(1000.0 + SN.RETRY_S)) == 1)
book.answered(json.dumps(dict(told, error="HTTP 404", refused=False)), 1000.0)
check("a map too old to take it is left alone for an hour", book.due(1000.0 + SN.OLD_MAP_S - 1) == []
      and len(book.due(1000.0 + SN.OLD_MAP_S)) == 1)
book.change("Ega", "Ega 1", "2", ["Silver"])
check("an answer to an older list ticks nothing off", book.answered(json.dumps(told)) is False and book.due())
check("the answer to this one does", book.answered(json.dumps(dict(told, names=["Gold", "Silver"]))) and not book.due())
book.change("Ega", "Ega 1", "5", ["Gold"])
book.save()
again = SN.SeenBook(path)
check("kept on disk, sent or not", again.load() and again.mine("Ega", "Ega 1", "2") == ["Gold", "Silver"]
      and [e["spot"] for e in again.due()] == ["5"], again.places)
check("one taken off leaves the rest to send", again.change("Ega", "Ega 1", "2", gone=["gold"])
      and again.mine("Ega", "Ega 1", "2") == ["Silver"])
again.change("Ega", "Ega 1", "2", gone=["Silver"])
check("an emptied list is sent too, then forgotten", any(e["names"] == [] for e in again.due())
      and again.answered(json.dumps(dict(told, names=[]))) and "2" not in [e["spot"] for e in again.places.values()])
with open(path, "w", encoding="utf-8") as handle:
    handle.write("{broken")
check("a damaged file is an empty book", SN.SeenBook(path).load() is False)

print("\n-- what the others have seen --")
rows = [{"system": "Ega", "planet": "Ega 1", "spot": "2", "commodity": "Gold", "commanders": 2, "cmdr": "Bee"},
        {"system": "Ega", "planet": "EGA 1", "spot": "2", "commodity": "Silver", "commanders": 1, "cmdr": "jameson"},
        {"system": "Ega", "planet": "Ega 1", "spot": "7", "commodity": "Painite", "commanders": 1, "cmdr": "Bee"},
        {"planet": "Ega 1"}, None and {}]
rows = [r for r in rows if r]
found = SN.others(rows, None, "Jameson")
check("by body and signal, without what only you noted",
      found == {("ega 1", "2"): [("Gold", 2)], ("ega 1", "7"): [("Painite", 1)]}, found)
mine = SN.SeenBook()
mine.change("Ega", "Ega 1", "2", ["Gold"])
mine.places[SN.place_key("Ega", "Ega 1", "2")]["sent"] = True
check("yours is not counted as another's", SN.others(rows, mine, "Jameson")[("ega 1", "2")] == [("Gold", 1)])
check("the line under a signal", SN.others_line([("Gold", 2), ("Silver", 1)]) == "Seen here by others: Gold (2), Silver.")
check("and none for nothing", SN.others_line(None) == "")
spots = {"2": [("Gold", 2)], "7": [("Painite", 1)], "10": [("Silver", 1)]}
check("the line for signals you have not logged", SN.elsewhere_line(spots, ["2"])
      == "Seen by others: signal 7 Painite; signal 10 Silver.", SN.elsewhere_line(spots, ["2"]))

print("\n-- Where to land --")
land = SV.rank_bodies("Ega", [{"body": "Ega 2", "landable": True}, {"body": "Ega 1", "landable": True}],
                      seen={"ega 1": ["Silver", "Gold"]})
one = {r["short"]: r for r in land}
check("a body says what has been seen on it", sorted(one["1"]["seen_types"]) == ["Gold", "Silver"] and one["2"]["seen_types"] == [])
check("and Carrying finds it", SV.fold("Gold") in one["1"]["carries"])
cell = APP.LandWindow._land_row(one["1"])[APP.LAND_HEADERS.index("Known sites")][0]
check("in the Known sites column", cell.startswith("seen: ") and "Gold" in cell, cell)

print("\n-- the wire --")


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, job):
        self.jobs.append((tag, job))


asked = []
link = EDO.CommunityClient.__new__(EDO.CommunityClient)
link.worker = Worker()
type(link).ready = property(lambda self: True)
type(link).can_read = property(lambda self: True)
link.base_url, link.share_name = "https://example.invalid", True
link._headers = lambda *a, **k: {}
EDO.post_json = lambda url, payload, headers=None: asked.append((url, payload)) or {"ok": True}
check("nothing goes without a CMDR name", link.share_seen("", "Ega", "Ega 1", "2", ["Gold"]) is False)
link.share_seen("Jameson", "Ega", "Ega 1", "2", ["Gold"])
answer = json.loads(link.worker.jobs[-1][1]())
check("the whole list, under your CMDR name, with no position",
      asked[-1][0].endswith("/v1/seen") and asked[-1][1]["header"]["uploaderID"] == "Jameson"
      and asked[-1][1]["message"] == {"system": "Ega", "planet": "Ega 1", "spot": "2", "commodities": ["Gold"]}, asked)
check("the answer names the list it was for", answer == told, answer)


def refuse(code):
    def fail(*_a, **_k):
        raise RuntimeError("HTTP %d - no" % code)
    return fail


EDO.post_json = refuse(422)
link.share_seen("Jameson", "Ega", "Ega 1", "2", ["Gold"])
check("one the map will never take is not sent for ever", json.loads(link.worker.jobs[-1][1]())["refused"] is True)
EDO.get_json = refuse(404)
link.seen_in("Ega")
check("a map too old to know has seen nothing", json.loads(link.worker.jobs[-1][1]()) == {"system": "Ega", "seen": []})

print("\n-- in the app --")


class App:
    for name in ("seen_book", "seen_changed", "send_seen", "want_seen", "take_seen", "seen_by_others", "seen_on",
                 "seen_on_bodies"):
        locals()[name] = getattr(APP.EDSMT, name)

    def __init__(self):
        self.store = type("S", (), {"folder": os.path.join(TMP, "app")})()
        self.watcher = type("W", (), {"cmdr": "Jameson"})()
        self.sent, self.reads, self.drawn = [], [], 0
        me = self

        class Community:
            ready = can_read = True

            def share_seen(self, cmdr, system, planet, spot, names):
                me.sent.append((cmdr, system, planet, spot, list(names)))
                return True

            def seen_in(self, system):
                me.reads.append(system)
                return True
        self.community = Community()

    def here(self):
        return "Ega", "Ega 1"

    def refresh_locations(self):
        self.drawn += 1

    refresh_location_note = refresh_locations

    def _land_changed(self):
        pass

    def trouble(self, what, exc):
        raise exc


app = App()
app.seen_changed("Ega", "Ega 1", "2", added=["Gold"])
check("a note is sent there and then", app.sent == [("Jameson", "Ega", "Ega 1", "2", ["Gold"])], app.sent)
check("and only once", app.send_seen() == 0)
check("the map is asked once for a system", app.want_seen("Ega") and not app.want_seen("ega") and app.reads == ["Ega"])
app.take_seen(True, json.dumps({"system": "Ega", "seen": rows}))
check("its answer is drawn", app.drawn == 2 and app.seen_on("Ega", "Ega 1")["7"] == [("Painite", 1)], app.seen_on("Ega", "Ega 1"))
check("and goes to Where to land", app.seen_on_bodies("Ega") == {"ega 1": ["Gold", "Painite"]}, app.seen_on_bodies("Ega"))
app.take_seen(False, "offline")
app.take_seen(True, "nonsense")
check("no answer, or a bad one, changes nothing", "7" in app.seen_on("Ega", "Ega 1"))
app.watcher.cmdr = ""
app.seen_changed("Ega", "Ega 1", "3", added=["Gold"])
check("with no CMDR name yet it waits", len(app.sent) == 1 and len(app.seen_book().places) == 2)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
