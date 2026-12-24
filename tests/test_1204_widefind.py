"""1.204: Find searches deposits across many systems.

A new search in Find - Many systems - lists every body, or every system,
within reach of a system you name that carries what you are after: by
commodity, kind of body, distance, Powerplay and how much was found there.
Rows copy, open the system's page, open its deposits, and export as CSV and
XLSX like every other Find table.

    python tests/test_1204_widefind.py
"""
import json
import os
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-widefind-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import edonline as EDO    # noqa: E402
import finder as FD       # noqa: E402
import survey as SV       # noqa: E402
import widefind as WF     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- what the server is asked --")
check("nothing set asks only how far", WF.query(WF.spec()) == {"within_ly": WF.DEFAULT_LY}, WF.query(WF.spec()))
q = WF.query(WF.spec(commodities=["Monazite", "Bastnasite"], match="All ticked",
                     grounds=["Rocky", "HMC"], power="Yuri Grom", state="Fortified",
                     group="System", min_deposits=3, hide_worked=False, verified=True,
                     within_ly=100))
check("every filter goes, in the server's words", q == {
    "within_ly": 100, "commodity": "Monazite,Bastnasite", "match": "all",
    "ground": "%s,%s" % (SV.HMC, SV.ROCKY), "power": "Yuri Grom", "state": "Fortified",
    "group": "system", "min_deposits": 3, "include_depleted": "true",
    "verified_only": "true"}, q)
check("All ticked means nothing with one commodity",
      "match" not in WF.query(WF.spec(commodities=["Monazite"], match="All ticked")))
check("No power is sent as none", WF.query(WF.spec(power=WF.NO_POWER))["power"] == "none")
check("Anywhere is as far as the server goes", WF.query(WF.spec(within_ly=0))["within_ly"] == WF.MOST_LY)
check("a kind of body it does not know is left out", WF.ground_classes(["Rocky", "Gas giant"]) == [SV.ROCKY])

print("\n-- where from --")
check("the system typed", WF.centre("  Col 285  Sector ", "Ega", (1, 2, 3)) == "Col 285 Sector")
check("else the position the game gave", WF.centre("", "Ega", (1, 2, 3)) == (1.0, 2.0, 3.0))
check("else the system's name", WF.centre("", "Ega", None) == "Ega")
check("else nowhere", WF.centre("", "", None) is None)

print("\n-- the client's call --")


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, fn):
        self.jobs.append((tag, fn))


seen = []
real_get = EDO.get_json


def fake_get(url, timeout=20.0, headers=None):
    seen.append(url)
    if "older" in url:
        raise RuntimeError("HTTP 404 from the server")
    return {"count": 0, "rows": []}


EDO.get_json = fake_get
try:
    worker = Worker()
    client = EDO.CommunityClient(worker)
    client.base_url = "https://example.invalid"
    check("the client can ask", hasattr(client, "finder"))
    sent = client.finder(near="Ega", tag=WF.TAG, **WF.query(WF.spec(commodities=["Monazite"])))
    check("a named system is sent as near", sent and worker.jobs[-1][0] == WF.TAG)
    worker.jobs[-1][1]()
    asked = urllib.parse.parse_qs(urllib.parse.urlparse(seen[-1]).query)
    check("to the finder, with the name, radius and commodity",
          "/v1/finder?" in seen[-1] and asked.get("near") == ["Ega"]
          and asked.get("commodity") == ["Monazite"] and asked.get("within_ly") == ["250.0"], seen[-1])
    client.finder(near=(1.0, 2.0, 3.0), tag=WF.TAG, within_ly=50)
    worker.jobs[-1][1]()
    asked = urllib.parse.parse_qs(urllib.parse.urlparse(seen[-1]).query)
    check("a position is sent as three numbers", asked.get("near_x") == ["1.0"]
          and asked.get("near_z") == ["3.0"] and asked.get("within_ly") == ["50.0"], seen[-1])
    check("nowhere to measure from is not sent", client.finder(near=None) is False)
    client.base_url = "https://example.invalid/older"
    client.finder(near="Ega", tag=WF.TAG)
    answer = json.loads(worker.jobs[-1][1]())
    check("a server without the search answers as an empty list that says so",
          answer.get("missing") and answer.get("rows") == [], answer)
finally:
    EDO.get_json = real_get

print("\n-- the table --")
NOW = 1_800_000_000.0
STAMP = "2027-01-13T08:00:00+00:00"   # two days before NOW
ROW = {"system": "Ega", "body": "Ega 1", "bodies": 1, "distance_ly": 12.34,
       "ground": "Rocky body", "deposits": 6, "sites": 3, "rigs": 22,
       "commodities": [{"name": "Monazite", "deposits": 4, "rigs": 15},
                       {"name": "Bastnasite", "deposits": 2, "rigs": 7}],
       "worked_out_sites": 1, "verified": 0, "last_seen": STAMP,
       "power": "Yuri Grom", "state": "Fortified"}
ANSWER = {"count": 1, "total": 1, "rows": [ROW], "within_ly": 100, "group": "body",
          "centre": {"system": "Sol"}, "complete": True, "powerplay": True}
cells = WF.cells(ROW, now=NOW)
check("a row has a cell for every heading", len(cells) == len(WF.HEADERS_BODY) == len(WF.HEADERS_SYSTEM))
texts = [c[0] for c in cells]
check("it says where, how far and on what", texts[:4] == ["Ega", "Ega 1", "12.3 Ly", "Rocky body"], texts)
check("what it carries, most finds first", texts[4] == "Monazite 4, Bastnasite 2", texts[4])
check("finds, sites and rigs", texts[5:8] == ["6", "3", "22"], texts)
check("some of its sites worked out is amber", cells[8][:2] == ("1 of 3", "warn"), cells[8])
check("all of them is red", WF.cells(dict(ROW, worked_out_sites=3))[8][1] == "bad")
check("when it was last seen", texts[9] == "2 days ago", texts[9])
check("whose system it is", texts[10:] == ["Yuri Grom", "Fortified"], texts)
check("distance sorts as a number", cells[2][2] == 12.34)
check("a row with nothing known does not raise", len(WF.cells({})) == len(WF.HEADERS_BODY))
system_cells = WF.cells(dict(ROW, body="", bodies=4), system_rows=True)
check("a system row counts its bodies", system_cells[1][0] == "4"
      and WF.headers({"group": "system"})[1] == "Bodies")
many = dict(ROW, commodities=[{"name": n, "deposits": 1} for n in "ABCDEFG"])
check("a long list is cut and says how many more", WF.carries_text(many).endswith("and 3 more"), WF.carries_text(many))

print("\n-- what the line over it says --")
check("how many, how far and from where",
      WF.headline(ANSWER).startswith("1 body within 100 Ly of Sol, nearest first."), WF.headline(ANSWER))
check("a page of more says so", WF.headline(dict(ANSWER, total=40)).startswith("The nearest 1 of 40 bodies"),
      WF.headline(dict(ANSWER, total=40)))
check("nothing found says what to do", "Widen" in WF.headline(dict(ANSWER, rows=[])))
check("an unplaced system is named", "Egaa" in WF.headline({"unplaced": "Egaa", "rows": []}))
check("a server without it says it is coming", "next update" in WF.headline({"missing": "x", "rows": []}))
check("rubbish is said to be rubbish", "unreadable" in WF.headline(None))
check("green with rows, amber without", WF.tone(ANSWER) == "good" and WF.tone({"rows": []}) == "warn")

print("\n-- a row's link and its line --")
link = WF.system_link("Col 285 Sector ZL-K b22-2")
check("a system's page, its name made safe for an address",
      link.startswith("https://") and link.endswith("Col%20285%20Sector%20ZL-K%20b22-2"), link)
check("no name, no link", WF.system_link("  ") == "")
check("a row as one line to paste", WF.copy_line(ROW) == "Ega 1 - Monazite 4, Bastnasite 2 - 12.3 Ly", WF.copy_line(ROW))

print("\n-- Find has the search --")
check("Many systems is one of Find's searches", ("wide", "Many systems") in FD.MODES)
check("with its own filters on show", {"wide_where", "commodity", "within", "place", "wide_ground", "wide_power",
                                       "wide_state", "wide_group", "wide_match", "wide_least",
                                       "hide_worked", "verified"} == set(FD.mode_filters("wide")),
      FD.mode_filters("wide"))
check("its table brings its search up", FD.mode_of_kind("wide") == "wide")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the app routes its answer to Find", "WF.TAG" in source.split("FIND_TAGS = ")[1].split(")")[0])
check("Search runs it", '"wide": self.search_wide' in source)
check("its answer is drawn", "if tag == WF.TAG:" in source and "def _wide(self, data)" in source)
check("the system box is not used to narrow its rows", '"powerplay", "wide")' in source)
check("a saved search keeps its filters", '"wide": win._wide_state()' in source
      and "win._wide_restore(state.get(\"wide\"))" in source)

print("\n-- in the window --")
import edsmt as APP       # noqa: E402

check("the search has a tip", "wide" in APP.FIND_MODE_TIPS)


class Box:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Watcher:
    system = "Ega"


class FakeApp:
    watcher = Watcher()

    def star_position(self):
        return (1.0, 2.0, 3.0)


class Window:
    _wide_spec = APP.FindWindow._wide_spec
    _wide_state = APP.FindWindow._wide_state
    _wide_restore = APP.FindWindow._wide_restore
    _wide_centre = APP.FindWindow._wide_centre
    _wide_buttons = APP.FindWindow._wide_buttons
    _flag = APP.FindWindow._flag

    def __init__(self):
        self.app = FakeApp()
        self.wide_where_box = Box("Along a route")
        self.wide_ground_box, self.wide_power_box = Box("Rocky"), Box("Yuri Grom")
        self.wide_state_box, self.wide_group_box = Box("Fortified"), Box("System")
        self.wide_match_box, self.wide_least_box = Box("All ticked"), Box("3")
        self.within, self.typed = Box("100 Ly"), ""
        self.hide_worked, self.only_verified = Box(True), Box(False)
        self.copied, self.opened, self.drilled = [], [], []

    def _commodities(self):
        return ["Monazite", "Platinum"]

    def _text(self):
        return self.typed

    def copy_text(self, what, text):
        self.copied.append(text)

    def open_system_page(self, system):
        self.opened.append(system)

    def show_deposits_of(self, row):
        self.drilled.append(row["system"])


win = Window()
spec = win._wide_spec()
check("the filters on screen become the question", WF.query(spec) == {
    "within_ly": 100, "commodity": "Monazite,Platinum", "match": "all", "ground": SV.ROCKY,
    "power": "Yuri Grom", "state": "Fortified", "group": "system", "min_deposits": 3}, WF.query(spec))
check("with nothing typed it is measured from where you are", win._wide_centre() == (1.0, 2.0, 3.0))
win.typed = "Sol"
check("with a system typed, from there", win._wide_centre() == "Sol")
state = win._wide_state()
other = Window()
other.wide_ground_box, other.wide_power_box = Box("Any"), Box("Any")
other._wide_restore(state)
check("a saved search puts them back", other._wide_state() == state, other._wide_state())
other._wide_restore(None)
check("and one saved before this goes back to how the window opens",
      other._wide_state() == {"where": "Around a system", "ground": "Any", "power": "Any", "state": "Any", "group": "Body",
                              "match": "Any ticked", "least": "1"}, other._wide_state())
buttons = win._wide_buttons(ROW)
labels = [b[0] for b in buttons]
check("a row copies, opens its page and opens its deposits", labels == ["copy as text", "open in Inara", "deposits"], labels)
for _label, command, _primary in buttons:
    command()
check("each does what it says", win.copied == [WF.copy_line(ROW)] and win.opened == ["Ega"]
      and win.drilled == ["Ega"], (win.copied, win.opened, win.drilled))

with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as handle:
    check("the changelog says so", "Many systems" in handle.read())

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
