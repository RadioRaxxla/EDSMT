"""1.204: Many systems along a route.

    python tests/test_1204_routefind.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-routefind-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import edonline as EDO    # noqa: E402
import edsmt as APP       # noqa: E402
import routefind as RTF   # noqa: E402
import widefind as WF     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


LEGS = [("Ega", (0.0, 0.0, 0.0)), ("Bolg", (60.0, 0.0, 0.0)), ("Tir", (70.0, 0.0, 0.0)),
        ("Dulos", (130.0, 0.0, 0.0))]
FILE = json.dumps({"timestamp": "2026-12-22T20:00:00Z", "event": "NavRoute", "Route": [
    {"StarSystem": n, "SystemAddress": 1, "StarPos": list(p), "StarClass": "K"} for n, p in LEGS]})

print("\n-- the plotted route --")
check("read as systems and places", RTF.parse_plotted(FILE) == LEGS)
check("half a file, a cleared route or junk is none",
      [RTF.parse_plotted(t) for t in (FILE[:60], '{"event":"NavRouteClear"}', '{"Route":[]}', "[]", "", None)] == [[]] * 6)
with open(os.path.join(TMP, "NavRoute.json"), "w", encoding="utf-8") as handle:
    handle.write(FILE)
check("from the game's folder", RTF.read_plotted(TMP) == LEGS and RTF.read_plotted(TMP + "/none") == [])
check("from where you are on it", RTF.ahead(LEGS, "bolg") == LEGS[1:] and RTF.ahead(LEGS, "Sol") == LEGS)

print("\n-- the stops --")
asked, whole = RTF.stops(LEGS, 50)
check("a jump next to the last is passed over", [s["name"] for s in asked] == ["Ega", "Bolg", "Dulos"] and whole, asked)
check("how far along counts every jump", [s["along"] for s in asked] == [0.0, 60.0, 130.0])
asked, whole = RTF.stops(RTF.line((0, 0, 0), (100, 0, 0), 50), 50)
check("a straight line has both ends and no gap over the distance", [s["at"][0] for s in asked] == [0, 50, 100] and whole)
asked, whole = RTF.stops(RTF.line((0, 0, 0), (9000, 0, 0), 50), 50)
check("a long one stops at the most requests, and knows it", len(asked) == RTF.MOST_STOPS and not whole)
check("Anywhere is a sensible distance off", (RTF.off_ly(0), RTF.off_ly(100), RTF.off_ly(1000)) == (50.0, 100.0, 500.0))

print("\n-- the search --")


def row(system, far, body=None):
    return {"system": system, "body": body or system + " 1", "distance_ly": far, "deposits": 2,
            "sites": 1, "rigs": 4, "commodities": [{"name": "Iridium", "deposits": 2}]}


THERE = {0.0: [row("Ega", 0), row("Mid", 40)], 60.0: [row("Mid", 20), row("Bolg", 0)], 130.0: [row("Far", 9)]}
calls = []


def ask(near, within):
    calls.append((near, within))
    if near == "Nowhere":
        return {"rows": [], "unplaced": "Nowhere"}
    if isinstance(near, str):
        return {"rows": [], "centre": {"system": near, "x": 100.0, "y": 0.0, "z": 0.0}}
    return {"group": "body", "complete": True, "rows": [dict(r) for r in THERE.get(near[0], [])]}


answer = RTF.search(ask, 50.0, plotted=LEGS)
check("one question a stop", [c[0][0] for c in calls] == [0.0, 60.0, 130.0], calls)
check("in the order you come to them, each once, at its nearest stop",
      [(r["system"], r["stop"], r["distance_ly"]) for r in answer["rows"]]
      == [("Ega", "Ega", 0), ("Bolg", "Bolg", 0), ("Mid", "Bolg", 20), ("Far", "Dulos", 9)], answer["rows"])
check("the line over the table", RTF.headline(answer) ==
      "4 bodies within 50 Ly of the plotted route to Dulos (130 Ly), in the order you come to them.", RTF.headline(answer))
cells = RTF.cells(answer["rows"][2])
check("a cell for every heading", len(cells) == len(RTF.HEADERS_BODY) == len(RTF.headers(answer)))
check("how far off, and where on the way", cells[2][0] == "20.0 Ly" and cells[3][0] == "60 Ly - jump 1, Bolg", cells[:4])
del calls[:]
answer = RTF.search(ask, 50.0, start=(0.0, 0.0, 0.0), to="Dest")
check("a typed system is placed first, then the line to it is walked",
      calls[0][0] == "Dest" and [c[0][0] for c in calls[1:]] == [0.0, 50.0, 100.0], calls)
check("a straight line names no jump", RTF.cells(answer["rows"][0])[3][0] == "0 Ly", RTF.cells(answer["rows"][0])[3])
check("a system nobody knows says so", "No position is known for Nowhere" in
      WF.headline(RTF.search(ask, 50.0, start=(0, 0, 0), to="Nowhere")))
check("an older server says so", "missing" in RTF.search(lambda n, w: {"rows": [], "missing": "x"}, 50.0, plotted=LEGS))
empty = RTF.search(lambda n, w: {"rows": []}, 50.0, plotted=LEGS)
check("nothing found says what to widen", RTF.headline(empty).startswith("Nothing shared within 50 Ly of the plotted route"))
part = RTF.merge(*[RTF.stops(RTF.line((0, 0, 0), (9000, 0, 0), 50), 50)[0], [{"rows": []}]], 50.0, False, "Dest")
check("a route too long to search whole says how much was", "Only the first 950 Ly were searched" in RTF.headline(part), RTF.headline(part))

print("\n-- the client --")


class Worker:
    jobs = []

    def submit(self, tag, job):
        self.jobs.append((tag, job))


seen, real = [], EDO.get_json


def fake(url, timeout=20.0, headers=None):
    seen.append(url)
    return {"rows": [row("Ega", 1.0)], "complete": True}


EDO.get_json = fake
try:
    client = EDO.CommunityClient(Worker())
    client.base_url = "https://example.invalid"
    sent = client.finder_along(50.0, plotted=LEGS, tag=WF.TAG, commodity="Iridium", power="")
    data = json.loads(Worker.jobs[-1][1]())
    check("one job, a request a stop, with the filters", sent and len(Worker.jobs) == 1 and len(seen) == 3
          and all("commodity=Iridium" in u and "within_ly=50.0" in u and "power=" not in u for u in seen), seen)
    check("answered on the search's own tag, as a route", Worker.jobs[-1][0] == WF.TAG and RTF.is_route(data))
    check("with no route it is not sent", client.finder_along(50.0) is False)
finally:
    EDO.get_json = real

print("\n-- in the window --")


class Box:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class Window:
    search_route = APP.FindWindow.search_route
    _along = APP.FindWindow._along
    typed, where = "", (0.0, 0.0, 0.0)

    def __init__(self, folder):
        self.wide_where_box = Box(RTF.ALONG)
        self.said, self.fired, self.sent = [], [], []
        this = self

        class Community:
            def finder_along(self, off, **kw):
                this.sent.append((off, kw))
                return True

        class Watcher:
            directory, system = folder, "Bolg"

        class App:
            def __init__(self):
                self.community, self.watcher = Community(), Watcher()

            def star_position(self):
                return this.where
        self.app = App()

    def _wide_spec(self):
        return WF.spec(within_ly=100)

    def _text(self):
        return self.typed

    def say(self, text, colour=None):
        self.said.append(text)

    def _fire(self, what, call):
        self.fired.append(what)
        call()


win = Window(TMP)
win.search_route()
check("blank is the plotted route from here", win.sent and win.sent[0][0] == 100
      and win.sent[0][1]["plotted"] == LEGS[1:], win.sent)
win.typed = "Dest"
win.search_route()
check("a system typed is a straight line there", win.sent[1][1]["to"] == "Dest" and win.sent[1][1]["plotted"] is None)
win.where = None
win.search_route()
check("not before the game has said where you are", len(win.sent) == 2 and "not said where you are" in win.said[-1])
win = Window(TMP + "/none")
win.search_route()
check("no route plotted says so and asks nothing", not win.sent and "No route is plotted" in win.said[-1], win.said)



class Setting(Box):
    def set(self, value):
        self.value = value


class Turned:
    _along, _where_changed = APP.FindWindow._along, APP.FindWindow._where_changed

    def __init__(self, within):
        self.within, self.wide_where_box = Setting(within), Setting(RTF.ALONG)

    def _show_filters(self):
        pass


for before, along in (("500 Ly", "50 Ly"), ("Anywhere", "50 Ly"), ("100 Ly", "100 Ly")):
    turned = Turned(before)
    turned._where_changed()
    got = turned.within.get()
    turned.wide_where_box.set(RTF.AROUND)
    turned._where_changed()
    check("Within %s is %s along a route, and comes back" % (before, along),
          (got, turned.within.get()) == (along, before), (got, turned.within.get()))
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
