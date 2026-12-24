"""1.204 (rows 620, 720, 863): the rigs still down in the order to fetch them;
how many commanders have confirmed a find; and testers thanked by their role.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_smallrows.py
"""
import faulthandler
import json
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-smallrows-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edonline as EDO      # noqa: E402
import edsmt as A           # noqa: E402
import perks as PK          # noqa: E402
import rigplan as RP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)



print("== rigs in the order to fetch them ==")
R = 1000000.0
STEP = 100.0 / (R * 3.141592653589793 / 180.0)      # 100 m of latitude
rigs = [{"n": 1, "lat": 3 * STEP, "lon": 0.0}, {"n": 2, "lat": STEP, "lon": 0.0},
        {"n": 3, "lat": 2 * STEP, "lon": 0.0}]
order, metres = RP.pickup_route(rigs, (0.0, 0.0), R)
check("nearest first, then the nearest to that", [r["n"] for r in order] == [2, 3, 1], order)
check("and the drive between them", abs(metres - 300) < 0.5, metres)
check("no body size: as they came, and no distance", RP.pickup_route(rigs, (0.0, 0.0), None) == (rigs, None))
check("a rig with no position: the same", RP.pickup_route([{"n": 1}], (0.0, 0.0), R) == ([{"n": 1}], None))
check("none down: nothing", RP.pickup_route([], (0.0, 0.0), R) == ([], 0.0))


class State:
    lat, lon, in_rhino, radius_m = 0.0, 0.0, True, R


class Rover:
    def __init__(self):
        self.game = State()

    pickup_route = A.EDSMT.pickup_route
    body_radius = A.EDSMT.body_radius

    def here(self):
        return "Ega", "Ega 1"

    def _driving_rhino(self):
        return 5 if self.game.in_rhino else None


rover = Rover()
check("the app orders them from where the Rhino is", [r["n"] for r in rover.pickup_route(rigs)[0]] == [2, 3, 1])
rover.game.in_rhino = False
check("and leaves them alone on foot or in the ship", rover.pickup_route(rigs) == (rigs, None))
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("a rig marked up says it", "still down, nearest first:" in source)

print("== who confirmed a find ==")
cell = A.FindWindow._found_cell
check("one commander: the name alone", cell({"uploader": "Quill", "confirmed_by": 1}) == ("Quill", A.DIM))
check("an older server: the name alone", cell({"uploader": "Quill"}) == ("Quill", A.DIM))
got = cell({"uploader": "Quill", "confirmed_by": 3})
check("three: the finder and two more", got[0] == "Quill +2" and got[2] == "quill", got)
check("with the sentence as its tip", A.cell_full(got) == "Quill - confirmed by 3 commanders", got)
check("a count that is not a number is not shown", cell({"uploader": "Quill", "confirmed_by": "x"})[0] == "Quill")

print("== testers by their role ==")
yes = {"paired": True, "supporter": False, "tester": True, "grant": "g1"}
check("sent once for a commander and grant", PK.tester_report(yes, "One", None) == ("One", "g1")
      and PK.tester_report(yes, "One", ("One", "g1")) is None)
check("never without the role, a name or a grant", PK.tester_report(dict(yes, tester=False), "One", None) is None
      and PK.tester_report(yes, " ", None) is None and PK.tester_report(dict(yes, grant=""), "One", None) is None)
answer = json.dumps({"testers": ["Quill", "todd jenkins", 7, "x" * 60, "bad\x07name", " Two  Words "]})
names = PK.tester_names(answer)
check("the map's answer is cleaned", names == ["Quill", "todd jenkins", "Two Words"], names)
check("anything else is nobody", PK.tester_names("nope") == PK.tester_names("[1]") == PK.tester_names(None) == [])
credits = PK.tester_credits(A.BETA_TESTERS, names)
check("everybody typed in stays, first", credits[:len(A.BETA_TESTERS)] == A.BETA_TESTERS)
check("the new ones follow, nobody twice", credits[len(A.BETA_TESTERS):] == ["CMDR Quill", "CMDR Two Words"], credits)
check("no answer: the app's own list", PK.tester_credits(A.BETA_TESTERS, None) == A.BETA_TESTERS)


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, job):
        self.jobs.append(tag)


class Client(EDO.CommunityClient):
    ready = can_read = True

    def __init__(self):
        self.worker, self.base_url = Worker(), "https://example.invalid"

    def _headers(self):
        return {}


client = Client()
check("the client sends and asks under tags of their own", client.send_tester("One", "g1") and client.ask_testers()
      and client.worker.jobs == [EDO.TESTER_TAG, EDO.TESTERS_TAG], client.worker.jobs)
check("nothing without a grant", client.send_tester("One", "") is False)
for words in ("self.report_tester()", "community.ask_testers()", "self._tester_names = PK.tester_names(message)",
              "self.app.tester_credits()"):
    check("wired: %s" % words, words in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
