"""1.202: your own finds on the community map are yours.

From play, 25 November: a deposit marked on 3 October was drawn as "shared
by" the commander's own name, with no UPDATE and no Edit - "There is no
deposit of yours within 100 m of here. MARK DEPOSIT records a new one." -
and marking it again put a second copy of the same spot on the map. The
find was on the community map under his name and no longer in the records
on his PC.

Now:
  * a find on the map under your CMDR name with no deposit of yours beside it
    is written back into your records when the map answers, once;
  * UPDATE works at any deposit on the map: yours is brought back and
    updated, another commander's is told to the map as still there;
  * MARK beside the same commodity already on the map says so and offers
    UPDATE, as it does beside one of your own; a second press adds one;
  * nothing tells you to mark a deposit again to make it yours.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_ownfinds.py
"""
import faulthandler
import inspect
import io
import json
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-own1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import mapremoval as MR   # noqa: E402
import ownfinds as OF     # noqa: E402
import survey as SV       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


NOW = time.time()
RADIUS = 1200000.0
SYSTEM, BODY = "HIP 29200", "HIP 29200 3 a"
# The find of 3 October, as the map holds it, and where MARK was pressed on
# 25 November: the same spot, a few metres apart.
OLD = ("-37.938698", "-143.444717")
AGAIN = (-37.939102, -143.444489)


def map_row(n, cmdr="The Announcer", commodity="Monazite", lat=OLD[0], lon=OLD[1], **more):
    row = {"id": "shared-%d" % n, "system": SYSTEM, "body": BODY, "location": "3",
           "commodity": commodity, "rigs": "4", "amount": "High", "density": "Medium",
           "lat": lat, "lon": lon, "notes": "", "cmdr": cmdr, "status": "reported",
           "shared": True, "when": "2026-11-20T10:00:00+00:00",
           "created": "2026-10-03T19:41:07.123456+00:00", "worked_out_days": None}
    row.update(more)
    return row


def own(commodity="Monazite", lat=OLD[0], lon=OLD[1], ident="d1"):
    return {"id": ident, "system": SYSTEM, "body": BODY, "location": "3", "commodity": commodity,
            "lat": lat, "lon": lon, "cmdr": "The Announcer"}


print("== whose a map row is ==")
check("your own name", OF.is_mine(map_row(1), "The Announcer"))
check("whatever the case and spacing", OF.is_mine(map_row(1, cmdr="the  announcer"), "The Announcer"))
check("with or without CMDR in front", OF.is_mine(map_row(1, cmdr="CMDR The Announcer"), "The Announcer")
      and OF.is_mine(map_row(1), "CMDR The Announcer"))
check("another commander's is not", not OF.is_mine(map_row(1, cmdr="Raxxla Two"), "The Announcer"))
check("a longer name that starts the same is not", not OF.is_mine(map_row(1, cmdr="The Announcer Two"), "The Announcer"))
check("with no name from the game, nothing is anybody's", not OF.is_mine(map_row(1), "")
      and not OF.is_mine(map_row(1, cmdr=""), ""))

print("== which come back ==")
back = OF.to_bring_back([map_row(1)], [], "The Announcer", RADIUS)
check("on the map under your name and not in your records: it comes back", [r["id"] for r in back] == ["shared-1"], back)
check("already in your records: it does not", OF.to_bring_back([map_row(1)], [own()], "The Announcer", RADIUS) == [])
check("in your records a few metres off, as the same find is: it does not",
      OF.to_bring_back([map_row(1)], [own(lat="-37.938900", lon="-143.444600")], "The Announcer", RADIUS) == [])
check("the same rock under the name you corrected it to: it does not",
      OF.to_bring_back([map_row(1)], [own(commodity="Alexandrite")], "The Announcer", RADIUS) == [])
check("another commodity 60 m away is another deposit: it comes back",
      len(OF.to_bring_back([map_row(1)], [own(commodity="Alexandrite", lat="-37.941560")],
                           "The Announcer", RADIUS)) == 1)
check("another commander's never does",
      OF.to_bring_back([map_row(2, cmdr="Raxxla Two")], [], "The Announcer", RADIUS) == [])
check("nor anything before the game has said who is playing",
      OF.to_bring_back([map_row(1)], [], "", RADIUS) == [])
double = map_row(2301, lat="%.6f" % AGAIN[0], lon="%.6f" % AGAIN[1],
                 created="2026-11-25T17:22:10+00:00")
back = OF.to_bring_back([map_row(466), double], [], "The Announcer", RADIUS)
check("the map's own double of one spot comes back as one deposit, the first",
      [r["id"] for r in back] == ["shared-466"], [r["id"] for r in back])
check("a row with no position is left alone",
      OF.to_bring_back([map_row(3, lat="", lon="")], [], "The Announcer", RADIUS) == [])
check("with no radius for the body, the same coordinates are still the same find",
      OF.to_bring_back([map_row(1)], [own()], "The Announcer", None) == []
      and len(OF.to_bring_back([map_row(1)], [own(lat="-37.900000")], "The Announcer", None)) == 1)

print("== one you delete does not come back ==")
settings = {}
gone = OF.LetGo(settings)
check("nothing let go of at first", not gone.has(map_row(1), RADIUS))
check("deleting notes where it was", gone.add(own()) is True and settings[OF.KEY][0]["commodity"] == "Monazite", settings)
check("once", gone.add(own()) is False and len(settings[OF.KEY]) == 1)
check("the map's copy of it is known", OF.LetGo(settings).has(map_row(1), RADIUS)
      and OF.LetGo(settings).has(map_row(1), None))
check("and stays out of your records", OF.to_bring_back([map_row(1)], [], "The Announcer", RADIUS,
                                                         OF.LetGo(settings)) == [])
check("another commodity there is another find",
      not OF.LetGo(settings).has(map_row(4, commodity="Gold"), RADIUS))
check("so is the same commodity on another body",
      not OF.LetGo(settings).has(map_row(5, body="HIP 29200 3 c"), RADIUS))
check("it is plain data the settings file can hold", json.loads(json.dumps(settings)) == settings)
many = {}
book = OF.LetGo(many)
for n in range(OF.KEEP_MOST + 5):
    book.add(own(lat="%.6f" % (n * 0.01 - 80.0)))
check("the list is kept to a size", len(many[OF.KEY]) == OF.KEEP_MOST, len(many[OF.KEY]))

print("== what is written back ==")
fields = OF.as_deposit(map_row(1), NOW)
check("where, what and how much, as the map holds them",
      (fields["system"], fields["body"], fields["location"], fields["commodity"], fields["rigs"],
       fields["amount"], fields["density"], fields["lat"], fields["lon"])
      == (SYSTEM, BODY, "3", "Monazite", "4", "High", "Medium", OLD[0], OLD[1]), fields)
check("under your name", fields["cmdr"] == "The Announcer")
check("dated the day you first marked it, not today", fields["recorded"] == "2026-10-03T19:41:07Z", fields["recorded"])
check("with a note saying where it came back from", OF.NOTE in fields["notes"], fields["notes"])
check("every field is one the records keep", set(fields) <= set(SV.DEPOSIT_FIELDS), set(fields) - set(SV.DEPOSIT_FIELDS))
out = OF.as_deposit(map_row(1, amount="Depleted", worked_out_days=3), NOW)
check("a worked-out one keeps when it was worked out",
      out["amount"] == "Depleted" and out.get("depleted_at", "")[:10]
      == time.strftime("%Y-%m-%d", time.gmtime(NOW - 3 * 86400)), out)
check("the line said: one", OF.brought_line(1, BODY).startswith("1 find of yours on HIP 29200 3 a was"))
check("the line said: several", OF.brought_line(3, BODY).startswith("3 finds of yours on HIP 29200 3 a were"))
check("whose: yours", OF.whose_line(map_row(1), "The Announcer") == "on the community map under your name")
check("whose: another commander's", OF.whose_line(map_row(1, cmdr="Raxxla Two"), "The Announcer")
      == "shared by Raxxla Two")

print("== in the app ==")
try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)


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


class Community:
    ready = can_read = True
    can_verify = False

    def __init__(self):
        self.calls = []

    def report_seen(self, *a):
        self.calls.append(("seen",) + a)
        return True

    def report_depletion(self, *a, **kw):
        self.calls.append(("out",) + a)
        return True

    def upload(self, cmdr, rows):
        self.calls.append(("upload", cmdr, len(rows)))
        return True

    def own_remove(self, cmdr, system, planet, commodity, lat, lon):
        self.calls.append(("own_remove", cmdr, system, planet, commodity))
        return True


def new_app(cmdr="The Announcer", at=AGAIN, commodity="Monazite"):
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.heard, app.flashes, app.lines = [], [], []
    app.speak = lambda line_id, **kw: app.heard.append(line_id) or True
    app.say = lambda text, *a, **kw: app.lines.append(text)
    app.flash = lambda *a, **kw: app.flashes.append(a)
    app.trouble = lambda *a, **kw: app.lines.append("TROUBLE %s %s" % a[:2])
    app.here = lambda: (SYSTEM, BODY)
    app.game = Thing(has_position=True, in_srv=True, lat=at[0], lon=at[1], radius_m=RADIUS,
                     detected_type="", detected_density="", cmdr=cmdr, system=SYSTEM, body=BODY,
                     body_temperature=lambda: None,
                     body_profile=lambda: {"planet_class": "", "gravity": "", "atmosphere": "",
                                           "volcanism": ""})
    app.rigs_fit_here = lambda state, rigs: ""
    app.clear_deposit_boxes = lambda: None
    app.watcher = Thing(cmdr=cmdr)
    app.community = Community()
    folder = tempfile.mkdtemp(prefix="store-", dir=TMP)
    app.store = SV.Survey(folder)
    app.shared = {}
    app.selected = None
    app.fields = {"commodity": Box(commodity), "amount": Box(""), "density": Box(""), "rigs": Box("")}
    app.saved = []
    for name in ("refresh_locations", "refresh_deposits", "refresh_commodities", "redraw",
                 "refresh_location_note", "refresh_signal_box"):
        setattr(app, name, lambda *a, **kw: None)
    app.on_pick = lambda row: None
    app.site_marks = lambda: Thing(take_rows=lambda rows: None)
    app.refine_ranged = lambda commodity="", spec=None: None
    app.share = lambda record, tonnes=None: app.saved.append(("share", record["id"]))
    app.post_discord_find = lambda record: app.saved.append(("discord", record["id"]))
    app.signal = lambda: "3"
    app.key = lambda name, fallback="": fallback
    app.crowd_figures = lambda: Thing(regrow_days=None, tonnes=None)
    app.deposit_cues = lambda *a, **kw: None
    app.remember_body = lambda *a: None
    app.map_removals = MR.Queue(folder)
    app._map_removal_said = False
    app._map_removal_try = 0.0
    return app


def answer(app, *items):
    """The map's answer for this body, as the server words it."""
    deposits = []
    for n, cmdr, commodity, lat, lon in items:
        deposits.append({"id": n, "system": SYSTEM, "planet": BODY, "spot": "3", "type": commodity,
                         "rigs": 4, "amount": "High", "density": "Medium", "lat": float(lat),
                         "lon": float(lon), "uploader": cmdr, "status": "reported",
                         "created": "2026-10-03T19:41:07.123456+00:00",
                         "last_seen": "2026-11-20T10:00:00+00:00"})
    app.take_shared(True, json.dumps({"system": SYSTEM, "body": BODY, "deposits": deposits}))


print("-- the map answers: yours come back --")
app = new_app()
answer(app, (466, "The Announcer", "Monazite", OLD[0], OLD[1]),
       (2301, "The Announcer", "Monazite", AGAIN[0], AGAIN[1]),
       (900, "Raxxla Two", "Monazite", "-37.950000", "-143.444717"))
mine = app.store.at(SYSTEM, BODY)
check("the find of 3 October is in the records again, once", len(mine) == 1
      and mine[0]["commodity"] == "Monazite" and mine[0]["lat"] == OLD[0], mine)
check("dated 3 October", mine and mine[0]["recorded"].startswith("2026-10-03"), mine and mine[0]["recorded"])
check("another commander's find is not taken", all(d["cmdr"] == "The Announcer" for d in mine), mine)
check("it is said, in one line", any(line.startswith("1 find of yours on HIP 29200 3 a was") for line in app.lines), app.lines)
check("nothing is uploaded or posted again: it is on the map already",
      app.saved == [] and not any(c[0] == "upload" for c in app.community.calls), (app.saved, app.community.calls))
check("it is on file with the records, not only in memory",
      any(d["commodity"] == "Monazite" for d in SV.Survey(app.store.folder).deposits))
said = len(app.lines)
answer(app, (466, "The Announcer", "Monazite", OLD[0], OLD[1]),
       (2301, "The Announcer", "Monazite", AGAIN[0], AGAIN[1]),
       (900, "Raxxla Two", "Monazite", "-37.950000", "-143.444717"))
check("the next answer brings nothing more", len(app.store.at(SYSTEM, BODY)) == 1 and len(app.lines) == said,
      app.lines[said:])
check("standing there, it is the deposit of yours under you",
      (app.own_deposit_here("Monazite") or [None])[0] is not None)
centre = (AGAIN[0], AGAIN[1])
rows = SV.rows_near(app.store.at(SYSTEM, BODY), centre[0], centre[1], RADIUS)
near = app.shared_near(SYSTEM, BODY, centre, RADIUS, rows)
check("the map draws it once, as yours: neither of the map's two copies beside it",
      [r["deposit"]["cmdr"] for r in near] == ["Raxxla Two"], [(r["deposit"]["id"], r["deposit"]["cmdr"]) for r in near])

quiet = new_app(cmdr="")
answer(quiet, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
check("before the game says who is playing, nothing is brought back", quiet.store.at(SYSTEM, BODY) == [])

print("-- UPDATE, standing on it --")
app = new_app()
answer(app, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
app.fields["amount"].set("Low")
row = app.update_deposit_here()
check("UPDATE changes it", row is not None and row["amount"] == "Low", (row, app.lines[-2:]))
check("and never says there is no deposit of yours here",
      not any("no deposit of yours" in line.lower() for line in app.lines), app.lines)
check("the change goes to the map as an update of that find", ("share", row["id"]) in app.saved if row else False, app.saved)

late = new_app(cmdr="")
answer(late, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
late.watcher.cmdr = late.game.cmdr = "The Announcer"
late.fields["amount"].set("Low")
row = late.update_deposit_here()
check("a find of yours the map answered with before your name was known: UPDATE brings it back and changes it",
      row is not None and row["amount"] == "Low" and len(late.store.at(SYSTEM, BODY)) == 1, (row, late.lines))

theirs = new_app()
answer(theirs, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
out = theirs.update_deposit_here()
check("another commander's deposit under you: UPDATE tells the map it is still there",
      theirs.community.calls and theirs.community.calls[-1] == ("seen", "The Announcer", SYSTEM, BODY, "3"),
      (theirs.community.calls, theirs.lines))
check("saying whose it is", any("Raxxla Two" in line and "still there" in line for line in theirs.lines), theirs.lines)
check("and nothing of theirs goes into your records", out is None and theirs.store.at(SYSTEM, BODY) == [])
empty = new_app()
empty.update_deposit_here()
check("with nothing here at all, it says so and names MARK",
      empty.lines and "yours or on the community map" in empty.lines[-1] and "MARK DEPOSIT" in empty.lines[-1],
      empty.lines)

print("-- MARK, beside one already on the map --")
app = new_app()
answer(app, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
for name, value in (("rigs", "4"), ("amount", "High"), ("density", "Medium")):
    app.fields[name].set(value)
app.mark_deposit()
check("the first press records nothing", app.store.at(SYSTEM, BODY) == [], app.store.at(SYSTEM, BODY))
check("it says the deposit is on the map already, whose, and offers UPDATE",
      app.lines and "already on the community map" in app.lines[-1] and "Raxxla Two" in app.lines[-1]
      and "UPDATE" in app.lines[-1], app.lines[-1:])
check("in the chosen voice too", app.heard[-1:] == ["deposit_already"], app.heard)
app.mark_deposit()
check("a second press within a few seconds adds a deposit of your own", len(app.store.at(SYSTEM, BODY)) == 1)
far = new_app(at=(-37.95, -143.40))
answer(far, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
for name, value in (("rigs", "4"), ("amount", "High"), ("density", "Medium")):
    far.fields[name].set(value)
far.mark_deposit()
check("well away from it, MARK records at once", len(far.store.at(SYSTEM, BODY)) == 1, far.lines)
other = new_app(commodity="Gold")
answer(other, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
for name, value in (("rigs", "4"), ("amount", "High"), ("density", "Medium")):
    other.fields[name].set(value)
other.mark_deposit()
check("another commodity beside it is another deposit: recorded at once", len(other.store.at(SYSTEM, BODY)) == 1, other.lines)

back = new_app()
answer(back, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
for name, value in (("rigs", "4"), ("amount", "High"), ("density", "Medium")):
    back.fields[name].set(value)
back.mark_deposit()
check("the case from play: MARK at the spot of 3 October says it is already marked, and adds no second copy",
      len(back.store.at(SYSTEM, BODY)) == 1 and "already marked" in back.lines[-1], back.lines[-1:])

print("-- DEPOSIT DEPLETED on another commander's --")
app = new_app()
answer(app, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
app.mark_mined()
check("with none of yours under you it is told to the map as worked out",
      app.community.calls and app.community.calls[-1][0] == "out", (app.community.calls, app.lines))

print("-- deleting, and correcting --")
app = new_app()
answer(app, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
record = app.store.at(SYSTEM, BODY)[0]
app.delete_deposit(record["id"])
check("deleted from your records", app.store.at(SYSTEM, BODY) == [])
# Changed on purpose (1.202, delete and clean-up): Delete no longer leaves the
# map's copy; it asks the map to take it off (tests/test_1202_delete.py).
check("and it asks the map to take its copy off", any(c[0] == "own_remove" for c in app.community.calls)
      and not any("keeps its copy" in line for line in app.lines), (app.community.calls, app.lines))
answer(app, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
check("the map's next answer does not bring it back", app.store.at(SYSTEM, BODY) == [], app.store.at(SYSTEM, BODY))
moved = new_app()
answer(moved, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
record = moved.store.at(SYSTEM, BODY)[0]
moved.deposit_edited(record["id"], {"lat": "-37.960000"})
answer(moved, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
check("moving a deposit does not bring its old place back as a second one",
      len(moved.store.at(SYSTEM, BODY)) == 1, moved.store.at(SYSTEM, BODY))

print("-- staff: a wrong find comes off the map from the map itself --")


class Staff(Community):
    can_verify = True

    def remove(self, *a, **kw):
        self.calls.append(("remove",) + a)
        return True


app = new_app()
app.community = Staff()
answer(app, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
picked = app.shared[(SYSTEM.lower(), BODY.lower())]["rows"][0]
app.selected = picked
check("a find from the map can be taken off by staff", app.can_remove_from_map(picked) is True)
T0 = 1000.0
app.remove_from_map(now=T0)
check("the first press only asks", not any(c[0] == "remove" for c in app.community.calls)
      and "again" in app.lines[-1] and "Raxxla Two" in app.lines[-1], app.lines[-1:])
app.remove_from_map(now=T0 + 2)
check("the second, within a few seconds, tells the map: this find, by its number",
      app.community.calls[-1] == ("remove", "The Announcer", SYSTEM, BODY, "3", 900), app.community.calls[-1:])
check("it is gone from the map on screen at once",
      app.shared[(SYSTEM.lower(), BODY.lower())]["rows"] == [] and app.selected is None)
slow = new_app()
slow.community = Staff()
answer(slow, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
slow.selected = slow.shared[(SYSTEM.lower(), BODY.lower())]["rows"][0]
slow.remove_from_map(now=T0)
slow.remove_from_map(now=T0 + 60)
check("a second press a minute later asks again", not any(c[0] == "remove" for c in slow.community.calls))
plain = new_app()
answer(plain, (900, "Raxxla Two", "Monazite", OLD[0], OLD[1]))
row = plain.shared[(SYSTEM.lower(), BODY.lower())]["rows"][0]
plain.selected = row
check("without a staff token there is nothing to press", plain.can_remove_from_map(row) is False)
plain.remove_from_map(now=T0)
plain.remove_from_map(now=T0 + 1)
check("and pressing does nothing but say why", "staff token" in plain.lines[-1], plain.lines[-1:])
mine_app = new_app()
mine_app.community = Staff()
answer(mine_app, (466, "The Announcer", "Monazite", OLD[0], OLD[1]))
check("one of your own records is not a map find: Delete is its button",
      mine_app.can_remove_from_map(mine_app.store.at(SYSTEM, BODY)[0]) is False)
check("the map number of a find", OF.map_id({"id": "shared-466"}) == 466 and OF.map_id({"id": "d1"}) is None
      and OF.map_id({"id": "shared-x"}) is None and OF.map_id(None) is None)

print("== the words ==")
source = read("edsmt.py")
check("nothing tells you to mark it yourself", "Mark it yourself" not in source, source.count("Mark it yourself"))
check("nor that only your own deposits can be updated", "There is no deposit of yours" not in source)
check("the detail panel says whose a map find is from one place", "OF.whose_line(" in source)
check("UPDATE still answers Still there?", "self.answer_theirs(True)" in inspect.getsource(A.EDSMT.update_deposit_here))
check("the staff button is on the map's detail panel", "Take off the map (staff)" in source
      and "command=self.remove_from_map" in source)
check("ownfinds is in both build specs", all('"ownfinds"' in read("build", s)
                                              for s in ("EDSMT.spec", "EDSMT-onefile.spec")))
guide = read("docs", "GUIDE.md")
check("the guide says a find under your name is yours", "under your CMDR name" in guide and "brought back" in guide)

print("-- editing a find of your own takes the old copy off the map (1.202) --")


def edit_app(commodity="Monazite"):
    app = new_app(commodity=commodity)
    app.galactic_position = lambda: {}
    answer(app, (466, "The Announcer", commodity, OLD[0], OLD[1]))
    record = app.store.at(SYSTEM, BODY)[0]
    app.community.calls.clear()
    app.lines.clear()
    return app, record


def removals(app):
    return [c for c in app.community.calls if c[0] == "own_remove"]


app, record = edit_app()
app.deposit_edited(record["id"], {"commodity": "Gold"})
check("changed to another commodity: the old copy is asked off, under the old commodity",
      len(removals(app)) == 1 and removals(app)[0][1:] == ("The Announcer", SYSTEM, BODY, "Monazite"), app.community.calls)
sent = app.map_removals.inflight
check("the request is for where it was, with the edited find as the one to keep",
      sent and sent["lat"] == "%.6f" % float(OLD[0]) and sent["edit"] is True
      and sent["reshare"]["type"] == "Gold", sent)
app.own_removed(True, json.dumps({"ok": True, "removed": 1}))
check("and when the map has done it, it says so plainly",
      app.lines[-1] == "Corrected, and the old copy is off the community map.", app.lines[-1])
check("nothing is left kept", app.map_removals.count == 0)

app, record = edit_app()
app.deposit_edited(record["id"], {"lat": "-37.960000"})
check("moved beyond the map's one spot: the old copy is asked off", len(removals(app)) == 1, app.community.calls)

app, record = edit_app()
app.deposit_edited(record["id"], {"lat": "%.6f" % (float(OLD[0]) + 0.0004)})
check("moved within the one spot: nothing is taken off", removals(app) == [] and app.map_removals.count == 0)

for changes in ({"rigs": "6"}, {"amount": "Low"}, {"density": "High"},
                {"rigs": "5", "amount": "Medium", "density": "Low"}, {"commodity": "monazite"}):
    app, record = edit_app()
    app.deposit_edited(record["id"], dict(changes))
    check("an edit of %s removes nothing" % ", ".join(sorted(changes)),
          removals(app) == [] and app.map_removals.count == 0, (changes, app.community.calls))

app, record = edit_app()
app.community.ready = False
app.deposit_edited(record["id"], {"commodity": "Gold"})
check("with the map out of reach it is kept, to go when it can", app.map_removals.count == 1
      and MR.Queue(app.store.folder).count == 1)
app.community.ready = True
app.map_removals_check(None, now=1000.0)
check("and goes on the next tick", len(removals(app)) == 1)

app, record = edit_app()
app.deposit_edited(record["id"], {"commodity": "Gold"})
app.own_removed(False, "refused it (HTTP 429): The map takes 20 of your own deletes a day. "
                       "Try again after 2026-12-03 00:00 UTC.", now=1796212800.0)
check("an edit counts toward the day's cap like a delete: capped, it is kept and said once",
      app.map_removals.count == 1 and app.lines[-1].startswith("The map takes 20"), app.lines[-3:])

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
