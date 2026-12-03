"""1.202: staff correct a find, or merge the finds on one spot, from the map window.

Another commander's find sat on the same spot as his own and he could not correct,
merge or tidy it from the app. Beside "Take off the map (staff)" there is now
"Correct (staff)" - the first press puts the picked find's details in the boxes on
the left, the second sends what was changed there - and "Merge here (staff)" - every
find of that commodity on that spot, whoever found it, made one. Both are shown only
with a staff token, both need a second press, both say what happened.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_staffmap.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-staffmap1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edonline as EDO    # noqa: E402
import ownfinds as OF     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)

SYSTEM, BODY = "Raxxla System", "Raxxla System 3 a"
LAT, LON = -37.938698, -143.444717
ME = "Raxxla One"


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Box:
    def __init__(self, text=""):
        self.text = text

    def get(self):
        return self.text

    def set(self, text):
        self.text = text


class Staff:
    ready = can_read = can_verify = True

    def __init__(self):
        self.calls = []

    def staff_correct(self, *a, **kw):
        self.calls.append(("correct",) + a)
        return True

    def staff_merge(self, *a, **kw):
        self.calls.append(("merge",) + a)
        return True


class Plain(Staff):
    can_verify = False


def row(n, cmdr, dlat=0.0, commodity="Monazite", **more):
    out = {"id": "shared-%d" % n, "system": SYSTEM, "body": BODY, "location": "3", "commodity": commodity,
           "rigs": "4", "amount": "High", "density": "Medium", "lat": "%.6f" % (LAT + dlat), "lon": "%.6f" % LON,
           "notes": "", "cmdr": cmdr, "status": "reported", "shared": True,
           "created": "2026-10-0%dT10:00:00+00:00" % n, "when": "2026-11-20T10:00:00+00:00"}
    out.update(more)
    return out


def new_app(community):
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.lines = []
    app.say = lambda text, *a, **kw: app.lines.append(text)
    app.trouble = lambda *a, **kw: app.lines.append("TROUBLE %s %s" % a[:2])
    app.here = lambda: (SYSTEM, BODY)
    app.watcher = Thing(cmdr=ME)
    app.community = community
    app.fields = {"commodity": Box(), "rigs": Box(), "amount": Box(), "density": Box()}
    app.shared = {(SYSTEM.lower(), BODY.lower()): {"at": 0, "rows": [
        row(1, ME), row(2, "Raxxla Two", dlat=0.0004), row(3, "Raxxla Three", dlat=0.0005, commodity="Gold"),
        row(4, "Raxxla Two", dlat=0.02)]}}
    app.selected = None
    app.redraw = lambda *a, **kw: app.lines.append("redraw")
    app.on_pick = lambda r: setattr(app, "picked", r)
    app.asked = []
    app.want_shared = lambda system, body, force=False: app.asked.append((system, body, force)) or True
    return app


def rows_of(app):
    return app.shared[(SYSTEM.lower(), BODY.lower())]["rows"]


print("== only with a staff token ==")
plain = new_app(Plain())
pick = rows_of(plain)[1]
plain.selected = pick
plain.correct_on_map(now=100.0)
plain.merge_on_map(now=100.0)
check("without a token both say it needs one and send nothing", not plain.community.calls
      and sum("needs a staff token" in l for l in plain.lines) == 2, plain.lines)
shown = []
plain.staff_buttons = Thing(pack=lambda **kw: shown.append("pack"), pack_forget=lambda: shown.append("hide"))
plain.show_staff_buttons(pick)
check("and the buttons are not shown", shown == ["hide"], shown)
staff = new_app(Staff())
shown.clear()
staff.staff_buttons = Thing(pack=lambda **kw: shown.append("pack"), pack_forget=lambda: shown.append("hide"))
staff.show_staff_buttons(rows_of(staff)[1])
check("with a staff token on a find from the map, they are shown", shown == ["pack"], shown)
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
frame = src[src.index("self.staff_buttons = ctk.CTkFrame"):src.index("def key(self, action, button")]
check("they sit in the same frame, beside Take off the map",
      "Take off the map (staff)" in frame and 'text="Correct (staff)"' in frame and 'text="Merge here (staff)"' in frame)

print("== Correct (staff) ==")
app = new_app(Staff())
pick = rows_of(app)[1]                      # Raxxla Two's, on the spot beside his own
app.selected = pick
app.correct_on_map(now=100.0)
check("the first press sends nothing", not app.community.calls, app.community.calls)
check("it puts the find's details in the boxes on the left",
      [app.fields[n].get() for n in ("commodity", "rigs", "amount", "density")] == ["Monazite", "4", "High", "Medium"],
      [app.fields[n].get() for n in ("commodity", "rigs", "amount", "density")])
check("and says what to do next", "press Correct (staff) again" in app.lines[-1] and "Raxxla Two" in app.lines[-1], app.lines[-1])
app.correct_on_map(now=105.0)
check("a second press with nothing changed sends nothing and says so", not app.community.calls
      and "Nothing is changed" in app.lines[-1], app.lines[-1])
app.fields["commodity"].set("Alexandrite")
app.fields["rigs"].set("6")
app.fields["amount"].set("Medium")
app.correct_on_map(now=110.0)
check("the second sends what was changed, by the find's number, under his name",
      app.community.calls == [("correct", ME, SYSTEM, BODY, 2, {"type": "Alexandrite", "rigs": 6, "amount": "Medium"})],
      app.community.calls)
check("and says it", app.lines[-1] == "Asked the community map to correct Raxxla Two's Alexandrite find.", app.lines[-1])
check("what is drawn follows at once", (pick["commodity"], pick["rigs"], pick["amount"]) == ("Alexandrite", 6, "Medium")
      and pick["cmdr"] == "Raxxla Two", pick)
app.correct_on_map(now=111.0)
check("the next press starts again, it does not resend", len(app.community.calls) == 1)
late = new_app(Staff())
late.selected = rows_of(late)[0]
late.correct_on_map(now=0.0)
late.fields["rigs"].set("9")
late.correct_on_map(now=A.STAFF_CORRECT_WAIT_S + 5)
check("left too long, the second press starts over rather than sending", not late.community.calls, late.community.calls)
bad = new_app(Staff())
bad.selected = rows_of(bad)[0]
bad.correct_on_map(now=0.0)
bad.fields["rigs"].set("many")
bad.correct_on_map(now=1.0)
check("rigs that is not a number is said, not sent", not bad.community.calls and "number" in bad.lines[-1], bad.lines[-1])
nothing = new_app(Staff())
nothing.correct_on_map(now=0.0)
check("with no find picked it says to pick one", "Pick a find from the community map" in nothing.lines[-1])
own = new_app(Staff())
own.selected = {"id": "d1", "commodity": "Monazite"}
own.correct_on_map(now=0.0)
check("a find of his own records is not for this", "Pick a find from the community map" in own.lines[-1] and not own.community.calls)

print("== Merge here (staff) ==")
app = new_app(Staff())
pick = rows_of(app)[1]
app.selected = pick
check("the finds of that commodity on that spot, whoever found them: his, Raxxla Two's - not the Gold, not the far one",
      sorted(OF.map_id(r) for r in app.finds_on_spot(pick)) == [1, 2], [r["id"] for r in app.finds_on_spot(pick)])
app.merge_on_map(now=100.0)
check("the first press only asks", not app.community.calls and "again" in app.lines[-1] and "2 finds" in app.lines[-1], app.lines[-1])
app.merge_on_map(now=102.0)
check("the second tells the map: those finds, by number", app.community.calls == [("merge", ME, SYSTEM, BODY, [1, 2])],
      app.community.calls)
check("and says it", app.lines[-1] == "Asked the community map to merge the 2 finds of Monazite on this spot into one.", app.lines[-1])
check("what is drawn follows: the earliest find is left, the others are not",
      sorted(OF.map_id(r) for r in rows_of(app)) == [1, 3, 4], [r["id"] for r in rows_of(app)])
slow = new_app(Staff())
slow.selected = rows_of(slow)[1]
slow.merge_on_map(now=0.0)
slow.merge_on_map(now=A.REMOVE_CONFIRM_S + 1)
check("the second press too late asks again", not slow.community.calls)
lone = new_app(Staff())
lone.selected = rows_of(lone)[3]
lone.merge_on_map(now=0.0)
check("a find alone on its spot has nothing to merge", not lone.community.calls and "nothing to merge" in lone.lines[-1],
      lone.lines[-1])

print("== the answer ==")
app = new_app(Staff())
app.staff_edited(True, "Merged on the community map: 1 other copy into one.")
check("what the map says is said, and this body's finds are asked for again",
      app.lines[-1].startswith("Merged on the community map") and app.asked == [(SYSTEM, BODY, True)], (app.lines, app.asked))
app.staff_edited(False, "HTTP 403")
check("a refusal is said as one", "would not do it: HTTP 403" in app.lines[-1])
check("the worker's answer is routed to it", "EDO.STAFF_EDIT_TAG" in src and "self.staff_edited(ok, message)" in src)

print("== the client ==")
sent = []


class Worker:
    def submit(self, tag, fn):
        sent.append(tag)


client = EDO.CommunityClient(Worker())
check("a client without a token cannot correct or merge",
      client.staff_correct(ME, SYSTEM, BODY, 2, {"rigs": 3}) is False and client.staff_merge(ME, SYSTEM, BODY, [1, 2]) is False)
client.token = "staff-token"
client.base_url = "https://map.example.test"
client.enabled = True
check("with one, a correction goes under its own tag", client.staff_correct(ME, SYSTEM, BODY, 2, {"rigs": 3}) is True
      and sent[-1] == EDO.STAFF_EDIT_TAG)
check("a merge needs two finds", client.staff_merge(ME, SYSTEM, BODY, [1]) is False and client.staff_merge(ME, SYSTEM, BODY, [1, 2]) is True)
check("a correction with nothing in it is not sent", client.staff_correct(ME, SYSTEM, BODY, 2, {}) is False)

print("== Correct (staff) can move a find: to where the planning circle was put (1.202) ==")
import planring as PRG   # noqa: E402


def ring_at(lat, lon, body=BODY):
    return {"system": SYSTEM, "body": body, "lat": lat, "lon": lon}


check("a circle put down since is read, one left as it was is not, one on another body is said",
      PRG.placed_since(ring_at(1.0, 2.0), None, SYSTEM, BODY) == (1.0, 2.0)
      and PRG.placed_since(ring_at(1.0, 2.0), ring_at(1.0, 2.0), SYSTEM, BODY) is None
      and PRG.placed_since(None, None, SYSTEM, BODY) is None
      and PRG.placed_since(ring_at(1.0, 2.0, "Other 4"), None, SYSTEM, BODY) == "elsewhere")

NEAR = (LAT + 0.0004, LON)              # inside the one spot of the find
FAR = (LAT + 0.0100, LON)               # well beyond the one spot
app = new_app(Staff())
app.settings["planning_ring"] = ring_at(10.0, 10.0)        # an old circle, put down before
pick = rows_of(app)[1]
app.selected = pick
app.correct_on_map(now=100.0)
check("the first press says how to move it as well", "planning circle" in app.lines[-1].lower()
      and "right-click" in app.lines[-1].lower(), app.lines[-1])
app.correct_on_map(now=101.0)
check("a circle that was there before the first press moves nothing", not app.community.calls
      and "Nothing is changed" in app.lines[-1], (app.community.calls, app.lines[-1]))
app.settings["planning_ring"] = ring_at(*NEAR)
app.correct_on_map(now=102.0)
check("a circle put down after it, within the one spot, goes with the correction: position as lat and lon",
      len(app.community.calls) == 1 and app.community.calls[0][5] == {"lat": NEAR[0], "lon": NEAR[1]},
      app.community.calls)
check("and says it moved it", "Raxxla Two's" in app.lines[-1] and "correct and move" in app.lines[-1], app.lines[-1])
check("what is drawn follows", abs(float(pick["lat"]) - NEAR[0]) < 1e-6, pick)

far = new_app(Staff())
far.settings["planning_ring"] = None
far.selected = rows_of(far)[1]
far._map_here = (SYSTEM, BODY, (LAT, LON), 100000.0)
far.correct_on_map(now=0.0)
far.settings["planning_ring"] = ring_at(*FAR)
far.correct_on_map(now=5.0)
check("a move of more than one spot asks for another press, and says how far and where to",
      not far.community.calls and "Press Correct (staff) again to move it" in far.lines[-1]
      and "circle" in far.lines[-1].lower(), (far.community.calls, far.lines[-1]))
far.correct_on_map(now=9.0)
check("the next press moves it",
      len(far.community.calls) == 1 and far.community.calls[0][5] == {"lat": FAR[0], "lon": FAR[1]}, far.community.calls)

shifted = new_app(Staff())
shifted.selected = rows_of(shifted)[1]
shifted.correct_on_map(now=0.0)
shifted.settings["planning_ring"] = ring_at(*FAR)
shifted.correct_on_map(now=5.0)
shifted.settings["planning_ring"] = ring_at(LAT + 0.0200, LON)
shifted.correct_on_map(now=8.0)
check("a circle moved again between those presses is not taken as the second yes",
      not shifted.community.calls and "Press Correct (staff) again to move it" in shifted.lines[-1],
      (shifted.community.calls, shifted.lines[-1]))
slow = new_app(Staff())
slow.selected = rows_of(slow)[1]
slow.correct_on_map(now=0.0)
slow.settings["planning_ring"] = ring_at(*FAR)
slow.correct_on_map(now=5.0)
slow.correct_on_map(now=5.0 + A.STAFF_CORRECT_WAIT_S + 1)
check("left too long, the confirming press does not move it", not slow.community.calls, slow.community.calls)

other = new_app(Staff())
other.selected = rows_of(other)[1]
other.correct_on_map(now=0.0)
other.settings["planning_ring"] = ring_at(*NEAR, body="Raxxla System 4 b")
other.correct_on_map(now=3.0)
check("a circle on another body is said and sends nothing", not other.community.calls
      and "another body" in other.lines[-1], (other.community.calls, other.lines[-1]))

both = new_app(Staff())
both.selected = rows_of(both)[1]
both.correct_on_map(now=0.0)
both.fields["rigs"].set("7")
both.settings["planning_ring"] = ring_at(*NEAR)
both.correct_on_map(now=3.0)
check("a move and a change in the boxes go in one correction",
      both.community.calls and both.community.calls[0][5] == {"rigs": 7, "lat": NEAR[0], "lon": NEAR[1]},
      both.community.calls)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
