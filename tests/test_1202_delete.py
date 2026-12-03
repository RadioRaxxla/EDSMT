"""1.202: deleting a find of your own takes it off the community map, and it is never brought back.

From play, 28 November: a Monazite deposit of his own deleted five times, and
each time, seconds later, "brought back". Delete took it out of his records and
said the map kept its copy; then the map's answer for the body showed a find
under his CMDR name, and it was restored. The map also held several copies of
that spot, a few tens of metres apart, from before the server learnt that one
spot is one deposit.

Now:
  * Delete asks the map to take every copy of that spot under your name off, and
    says what happened: how many copies, or that the map could not be reached and
    it will be taken off when it can;
  * a request the map has not taken is kept in the data folder and sent again,
    after a restart as well;
  * where it was is remembered across a restart, with the map's own distance for
    one spot (not 40 m), so no copy of that spot comes back into the records.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_delete.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-del1202-")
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


# A body of 6000 km: a thousandth of a degree is about 105 m on it.
RADIUS = 6000000.0
M = 180.0 / (3.141592653589793 * RADIUS)       # one metre of latitude, in degrees
SYSTEM, BODY = "Raxxla System", "Raxxla System 3 a"
LAT, LON = -37.938698, -143.444717

print("== the map's own distance for one spot ==")
a = {"lat": LAT, "lon": LON}
check("60 m apart on a 6000 km body is one spot", OF.one_spot(a, {"lat": LAT + 60 * M, "lon": LON}))
check("a thousandth of a degree is the reach, on both axes",
      OF.one_spot(a, {"lat": LAT + 0.0009, "lon": LON}) and not OF.one_spot(a, {"lat": LAT + 0.0011, "lon": LON}))
check("longitude is measured on the ground: 0.0012 of it at 38 degrees is one spot",
      OF.one_spot(a, {"lat": LAT, "lon": LON + 0.0012}) and not OF.one_spot(a, {"lat": LAT, "lon": LON + 0.0020}))
check("across 180 degrees", OF.one_spot({"lat": 5.0, "lon": 179.9998}, {"lat": 5.0, "lon": -179.9997}))
check("with no position it is not", not OF.one_spot({"lat": "", "lon": ""}, a))

print("== the let-go record covers every copy of the spot ==")
gone = {"system": SYSTEM, "body": BODY, "commodity": "Monazite", "lat": "%.6f" % LAT, "lon": "%.6f" % LON}
settings = {}
OF.LetGo(settings).add(gone)


def map_row(n, dlat=0.0, dlon=0.0, commodity="Monazite", cmdr="Raxxla One", body=BODY):
    return {"id": "shared-%d" % n, "system": SYSTEM, "body": body, "location": "3",
            "commodity": commodity, "rigs": "4", "amount": "High", "density": "Medium",
            "lat": "%.6f" % (LAT + dlat), "lon": "%.6f" % (LON + dlon), "notes": "", "cmdr": cmdr,
            "status": "reported", "shared": True, "when": "2026-11-20T10:00:00+00:00",
            "created": "2026-10-03T19:41:07+00:00", "worked_out_days": None}


book = OF.LetGo(settings)
check("the very spot", book.has(map_row(1), RADIUS))
check("60 m north of it, with the body's radius known", book.has(map_row(2, dlat=60 * M), RADIUS))
check("60 m south of it, with no radius for the body", book.has(map_row(3, dlat=-60 * M), None))
check("the map's copy 90 m off to the east", book.has(map_row(4, dlon=0.0011), RADIUS))
check("another commodity on the spot is not let go", not book.has(map_row(5, commodity="Gold"), RADIUS))
check("another body is not let go", not book.has(map_row(6, body="Raxxla System 3 c"), RADIUS))
check("a deposit 400 m away is not let go", not book.has(map_row(7, dlat=400 * M), RADIUS))
back = OF.to_bring_back([map_row(1), map_row(2, dlat=60 * M), map_row(3, dlat=-60 * M)], [], "Raxxla One", RADIUS, book)
check("none of the three copies comes back", back == [], back)

print("== the kept requests ==")
folder = tempfile.mkdtemp(prefix="queue-", dir=TMP)
queue = MR.Queue(folder)
entry = MR.entry_for({"system": SYSTEM, "body": BODY, "commodity": "Monazite", "lat": LAT, "lon": LON})
check("a request is made from a deposit", entry and entry["commodity"] == "Monazite" and entry["lat"] == "%.6f" % LAT, entry)
check("a deposit with no position makes none", MR.entry_for({"system": SYSTEM, "body": BODY, "commodity": "Gold"}) is None)
check("it is new once", queue.add(entry) is True and queue.add(dict(entry, lat="%.6f" % (LAT + 60 * M))) is False and queue.count == 1)
check("kept on disk: a restart still has it", MR.Queue(folder).count == 1)
check("one at a time: out, nothing else due", queue.start(queue.next_due()) and queue.next_due() is None)
check("answered with no connection: kept", queue.finish(False, "no connection (timed out)")[1] == "later" and queue.count == 1)
queue.start(queue.next_due())
check("answered HTTP 403: dropped, the map will not", queue.finish(False, "HTTP 403")[1] == "refused" and queue.count == 0)
check("and gone from disk", MR.Queue(folder).count == 0)
# 2 Dec 2026: a refusal never arrives as bare "HTTP 403". It arrives in the
# words the app's own caller gives it, with the host first - and was read as
# "try again", every two minutes, for ever.
for said, want in (
        ("edsmt.radioraxxla.com refused it (HTTP 403): that is not yours to remove", "refused"),
        ("edsmt.radioraxxla.com would not accept the request (HTTP 401). Check the key in Settings.", "refused"),
        ("edsmt.radioraxxla.com replied HTTP 422.", "refused"),
        ("edsmt.radioraxxla.com refused it (HTTP 422): lat and lon are numbers", "refused"),
        ("edsmt.radioraxxla.com is having trouble at its end (HTTP 503) - try again in a few minutes.", "later"),
        ("edsmt.radioraxxla.com replied HTTP 404.", "later"),
        ("edsmt.radioraxxla.com replied HTTP 4030.", "later"),
        ("no connection (timed out)", "later")):
    q2 = MR.Queue(tempfile.mkdtemp(prefix="edsmt-refused-"))
    q2.add(dict(entry))
    q2.start(q2.next_due())
    got = q2.finish(False, said)[1]
    check("the map said %r: %s" % (said[22:60], want),
          got == want and q2.count == (0 if want == "refused" else 1), (got, q2.count))
check("the map answered: how many copies", MR.copies('{"ok": true, "removed": 3}') == 3 and MR.copies("junk") == 0)
check("said: two", MR.done_line(2) == "Deleted, and taken off the community map: 2 copies", MR.done_line(2))
check("said: one", MR.done_line(1) == "Deleted, and taken off the community map: 1 copy", MR.done_line(1))
check("said: none left", "Nothing of it was left" in MR.done_line(0))
check("said: not reached", MR.OFFLINE_LINE == "Deleted here. The map could not be reached; it will be taken off when it can.")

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
    can_read = True
    can_verify = False

    def __init__(self, ready=True):
        self.ready = ready
        self.calls = []

    def own_remove(self, cmdr, system, planet, commodity, lat, lon):
        if not self.ready:
            return False
        self.calls.append(("own_remove", cmdr, system, planet, commodity, float(lat), float(lon)))
        return True

    def upload(self, cmdr, rows):
        self.calls.append(("upload", cmdr, len(rows)))
        return True


def new_app(cmdr="Raxxla One", ready=True, settings=None, folder=None):
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = settings if settings is not None else dict(A.DEFAULT_SETTINGS)
    app.heard, app.lines = [], []
    app.speak = lambda line_id, **kw: app.heard.append(line_id) or True
    app.say = lambda text, *a, **kw: app.lines.append(text)
    app.trouble = lambda *a, **kw: app.lines.append("TROUBLE %s %s" % a[:2])
    app.here = lambda: (SYSTEM, BODY)
    app.game = Thing(has_position=True, in_srv=True, lat=LAT, lon=LON, radius_m=RADIUS, cmdr=cmdr)
    app.watcher = Thing(cmdr=cmdr)
    app.community = Community(ready)
    folder = folder or tempfile.mkdtemp(prefix="store-", dir=TMP)
    app.store = SV.Survey(folder)
    app.map_removals = MR.Queue(folder)
    app._map_removal_said = False
    app._map_removal_try = 0.0
    app.shared = {}
    app.selected = None
    for name in ("refresh_locations", "refresh_deposits", "redraw"):
        setattr(app, name, lambda *a, **kw: None)
    app.on_pick = lambda row: None
    app.site_marks = lambda: Thing(take_rows=lambda rows: None)
    return app


def answer(app, *rows):
    deposits = []
    for n, dlat, dlon in rows:
        deposits.append({"id": n, "system": SYSTEM, "planet": BODY, "spot": "3", "type": "Monazite",
                         "rigs": 4, "amount": "High", "density": "Medium", "lat": LAT + dlat,
                         "lon": LON + dlon, "uploader": "Raxxla One", "status": "reported",
                         "created": "2026-10-03T19:41:07+00:00", "last_seen": "2026-11-20T10:00:00+00:00"})
    app.take_shared(True, json.dumps({"system": SYSTEM, "body": BODY, "deposits": deposits}))


COPIES = ((466, 0.0, 0.0), (467, 60 * M, 0.0), (468, -60 * M, 0.0))

print("-- the case from play: deleted, and it stays deleted --")
app = new_app()
answer(app, *COPIES)
check("the map's answer brought his find back, once", len(app.store.at(SYSTEM, BODY)) == 1, app.store.at(SYSTEM, BODY))
record = app.store.at(SYSTEM, BODY)[0]
app.lines.clear()
check("Delete does it", app.delete_deposit(record["id"]) is True)
check("it is gone from the records", app.store.at(SYSTEM, BODY) == [])
asked = [c for c in app.community.calls if c[0] == "own_remove"]
check("the map is asked to take it off, under his name, with where it was",
      len(asked) == 1 and asked[0][1:5] == ("Raxxla One", SYSTEM, BODY, "Monazite")
      and abs(asked[0][5] - float(record["lat"])) < 1e-6, app.community.calls)
check("it does not say the map keeps its copy", not any("keeps its copy" in line for line in app.lines), app.lines)
check("it says it is asking", any("Asking the community map" in line for line in app.lines), app.lines)
app.own_removed(True, json.dumps({"ok": True, "removed": 2}))
check("and when the map answers, how many copies went",
      app.lines[-1] == "Deleted, and taken off the community map: 2 copies", app.lines[-1])
check("the request is no longer kept", app.map_removals.count == 0)
for n in range(5):
    answer(app, *COPIES)
check("five answers later, the three copies of that spot have not come back", app.store.at(SYSTEM, BODY) == [],
      app.store.at(SYSTEM, BODY))
answer(app, (900, 0.0, 400 * M))
check("a deposit 400 m away is another find: it does come back", len(app.store.at(SYSTEM, BODY)) == 1)

print("-- and after a restart --")
settings_path = A.SETTINGS_FILE
check("the let-go record is in the settings file on disk",
      OF.KEY in json.load(open(settings_path, encoding="utf-8")), settings_path)
fresh = new_app(settings=A.load_settings())
answer(fresh, *COPIES)
check("a new run, settings read from the file: still not brought back", fresh.store.at(SYSTEM, BODY) == [],
      fresh.store.at(SYSTEM, BODY))

print("-- the map cannot be reached --")
off = new_app(ready=False, settings=dict(A.DEFAULT_SETTINGS))
answer(off, (466, 0.0, 0.0))
rec = off.store.at(SYSTEM, BODY)[0]
off.lines.clear()
off.delete_deposit(rec["id"])
check("it says it plainly", off.lines[-1] == "Deleted here. The map could not be reached; it will be taken off when it can.",
      off.lines)
check("the request is kept", off.map_removals.count == 1)
check("kept on disk too", MR.Queue(off.store.folder).count == 1)
answer(off, *COPIES)
check("meanwhile the map's copies do not come back", off.store.at(SYSTEM, BODY) == [])
off.community.ready = True
off.map_removals_check(None, now=1000.0)
check("when it can be reached it is asked again", [c for c in off.community.calls if c[0] == "own_remove"]
      and off.map_removals.inflight is not None, off.community.calls)
off.own_removed(False, "no connection (timed out)")
check("a failed try keeps it and says the same thing once", off.map_removals.count == 1
      and off.lines[-1].startswith("Deleted here. The map could not be reached"), off.lines[-1])
said = len(off.lines)
off.map_removals_check(None, now=1010.0)
check("not asked again within the wait", len(off.community.calls) == 1)
off.map_removals_check(None, now=1000.0 + A.MAP_REMOVAL_RETRY_S + 1)
off.own_removed(False, "no connection (timed out)")
check("and a second failure is not said again", off.lines[said:] == [], off.lines[said:])
off.map_removals_check(None, now=5000.0)
off.own_removed(True, json.dumps({"ok": True, "removed": 1}))
check("at last it goes: one copy", off.lines[-1] == "Deleted, and taken off the community map: 1 copy", off.lines[-1])
check("and is no longer kept", off.map_removals.count == 0 and MR.Queue(off.store.folder).count == 0)

print("-- a kept request survives a restart, and a refusal is said --")
kept = new_app(ready=False)
answer(kept, (466, 0.0, 0.0))
kept.delete_deposit(kept.store.at(SYSTEM, BODY)[0]["id"])
again = new_app(folder=kept.store.folder)
check("the next run still has the request", again.map_removals.count == 1)
again.map_removals_check(None, now=1000.0)
check("and asks as soon as it can", [c for c in again.community.calls if c[0] == "own_remove"])
again.own_removed(False, "HTTP 403")
check("a refusal is said and not asked again", again.map_removals.count == 0 and "would not take it off" in again.lines[-1],
      again.lines[-1])

print("-- with no name from the game yet --")
nameless = new_app(cmdr="")
nameless.store.add_deposit(system=SYSTEM, body=BODY, location="3", commodity="Monazite",
                           lat="%.6f" % LAT, lon="%.6f" % LON, cmdr="Raxxla One")
nameless.delete_deposit(nameless.store.at(SYSTEM, BODY)[0]["id"])
check("it waits for the name, and says so", nameless.map_removals.count == 1
      and "once the game has said who is playing" in nameless.lines[-1], nameless.lines[-1])
check("nothing is sent without a name", not nameless.community.calls)

print("-- Tidy's request puts one copy back after the removal --")
tidy = new_app()
row = {"system": SYSTEM, "planet": BODY, "spot": "3", "type": "Monazite", "rigs": 4, "lat": LAT, "lon": LON}
tidy.take_off_map({"system": SYSTEM, "body": BODY, "commodity": "Monazite", "lat": "%.6f" % LAT, "lon": "%.6f" % LON},
                  "Monazite", reshare=row)
tidy.own_removed(True, json.dumps({"ok": True, "removed": 3}))
check("the map is taken clear, then the one find goes up", tidy.community.calls[-1] == ("upload", "Raxxla One", 1),
      tidy.community.calls)

print("== a find deleted while offline, then marked again before the map is reached ==")
# From review: the kept request named the spot, so when it was finally sent it
# took the NEW find off the map along with the old copies. Whatever the order,
# a find put on a spot with a kept removal is the one put back after it.
SPOT = {"system": SYSTEM, "body": BODY, "commodity": "Monazite", "lat": "%.6f" % LAT, "lon": "%.6f" % LON}


def share_row_at(dlat, commodity="Monazite"):
    return {"system": SYSTEM, "planet": BODY, "spot": "3", "type": commodity, "rigs": 4,
            "lat": LAT + dlat, "lon": LON}


pure = MR.Queue(tempfile.mkdtemp(prefix="kept-", dir=TMP))
pure.add(MR.entry_for(SPOT))
check("nothing new on another body or commodity or 300 m away takes it",
      pure.keep_for([dict(share_row_at(0.0), planet="Other 1"), share_row_at(0.0, "Platinum"),
                     share_row_at(300 * M)]) == 0 and "reshare" not in pure.entries[0])
new_find = share_row_at(30 * M)
check("a find 30 m away is the same spot: it becomes the one put back",
      pure.keep_for([new_find]) == 1 and pure.entries[0]["reshare"]["lat"] == new_find["lat"])
check("kept on disk, so a restart still puts it back", MR.Queue(pure.path and os.path.dirname(pure.path)).entries[0].get("reshare", {}).get("lat") == new_find["lat"])
newer = share_row_at(10 * M)
pure.keep_for([newer])
check("a later mark of the spot replaces it, still one request",
      pure.count == 1 and pure.entries[0]["reshare"]["lat"] == newer["lat"])

print("-- offline: delete, mark the spot again, then the map is reached --")
off2 = new_app(ready=False)
off2.store.add_deposit(system=SYSTEM, body=BODY, location="3", commodity="Monazite",
                       lat="%.6f" % LAT, lon="%.6f" % LON, cmdr="Raxxla One", rigs=4)
off2.delete_deposit(off2.store.at(SYSTEM, BODY)[0]["id"])
check("the removal is kept", off2.map_removals.count == 1 and "reshare" not in off2.map_removals.entries[0])
marked = off2.store.add_deposit(system=SYSTEM, body=BODY, location="3", commodity="Monazite",
                                lat="%.6f" % (LAT + 5 * M), lon="%.6f" % LON, cmdr="Raxxla One",
                                rigs=4, status="reported")
off2.share(marked)
check("marking the spot again makes that find the one to put back",
      off2.map_removals.entries[0].get("reshare", {}).get("type") == "Monazite"
      and abs(off2.map_removals.entries[0]["reshare"]["lat"] - (LAT + 5 * M)) < 1e-6,
      off2.map_removals.entries)
off2.community.ready = True
off2.map_removals_check(None, now=5000.0)
off2.own_removed(True, json.dumps({"ok": True, "removed": 2}))
check("the copies come off, then the new find goes up: last on the wire is the upload",
      [c[0] for c in off2.community.calls if c[0] in ("own_remove", "upload")][-2:] == ["own_remove", "upload"],
      off2.community.calls)
check("and nothing is left kept", off2.map_removals.count == 0)

print("-- the removal already out when the spot is marked --")
out2 = new_app()
out2.store.add_deposit(system=SYSTEM, body=BODY, location="3", commodity="Monazite",
                       lat="%.6f" % LAT, lon="%.6f" % LON, cmdr="Raxxla One", rigs=4)
out2.delete_deposit(out2.store.at(SYSTEM, BODY)[0]["id"])
check("sent, awaiting the answer", out2.map_removals.inflight is not None)
mark2 = out2.store.add_deposit(system=SYSTEM, body=BODY, location="3", commodity="Monazite",
                               lat="%.6f" % LAT, lon="%.6f" % LON, cmdr="Raxxla One", rigs=4,
                               status="reported")
out2.share(mark2)
out2.own_removed(True, json.dumps({"ok": True, "removed": 1}))
ends = [c[0] for c in out2.community.calls if c[0] in ("own_remove", "upload")]
check("whichever the map sees first, the find is put up again after the answer",
      ends[-1] == "upload" and ends.count("upload") == 2, ends)

print("-- a find elsewhere is not touched, and sharing off puts nothing back --")
other = new_app(ready=False)
other.store.add_deposit(system=SYSTEM, body=BODY, location="3", commodity="Monazite",
                        lat="%.6f" % LAT, lon="%.6f" % LON, cmdr="Raxxla One", rigs=4)
other.delete_deposit(other.store.at(SYSTEM, BODY)[0]["id"])
far = other.store.add_deposit(system=SYSTEM, body=BODY, location="4", commodity="Monazite",
                              lat="%.6f" % (LAT + 400 * M), lon="%.6f" % LON, cmdr="Raxxla One", rigs=4,
                              status="reported")
other.share(far)
check("a find 400 m away leaves the removal as it was", "reshare" not in other.map_removals.entries[0])
other.settings["community_auto_share"] = False
near_again = other.store.add_deposit(system=SYSTEM, body=BODY, location="3", commodity="Monazite",
                                     lat="%.6f" % LAT, lon="%.6f" % LON, cmdr="Raxxla One", rigs=4,
                                     status="reported")
other.share(near_again)
check("with sharing off nothing is put back", "reshare" not in other.map_removals.entries[0])

print("-- an import onto that spot --")
imp = new_app(ready=True)
imp.map_removals.add(MR.entry_for(SPOT))
imp.map_removals.inflight = None
imp.community.ready = True
imp.share_imported([{"system": SYSTEM, "body": BODY, "location": "3", "commodity": "Monazite",
                     "lat": "%.6f" % LAT, "lon": "%.6f" % LON, "rigs": 4, "cmdr": "Raxxla One"}])
check("it is the one put back too", imp.map_removals.entries[0].get("reshare", {}).get("type") == "Monazite",
      imp.map_removals.entries)

print("-- the older wording is gone from the app --")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("nothing says the map keeps its copy", "The community map keeps" not in src and "keeps its copy" not in src)
check("the worker's answer is routed", "EDO.OWN_REMOVE_TAG" in src and "own_removed(ok, message)" in src)

print("== the guard: the map takes 20 of your own deletes a day (1.202) ==")
CAP_SAYS = ("refused it (HTTP 429): The map takes 20 of your own deletes a day. "
            "Try again after 2026-12-03 00:00 UTC.")
HOUR_SAYS = "refused it (HTTP 429): That is more than the community map takes from one commander in an hour."
NOON = 1796212800.0            # 2026-12-02 12:00 UTC
MIDNIGHT = 1796256000.0        # 2026-12-03 00:00 UTC
check("the test's own clock: noon and the midnight after it", MIDNIGHT - NOON == 12 * 3600)
check("the time the map gave is read", MR.capped_until(CAP_SAYS, NOON) == MIDNIGHT, MR.capped_until(CAP_SAYS, NOON))
check("with none given, the next UTC midnight", MR.capped_until("HTTP 429", NOON) == MIDNIGHT)
check("a cap answer is told from the hour's allowance", MR.is_capped(CAP_SAYS) and not MR.is_capped(HOUR_SAYS)
      and not MR.is_capped("no connection (timed out)"))
folder = tempfile.mkdtemp(prefix="cap-", dir=TMP)
queue = MR.Queue(folder)
queue.add(MR.entry_for({"system": SYSTEM, "body": BODY, "commodity": "Monazite", "lat": LAT, "lon": LON}))
queue.add(MR.entry_for({"system": SYSTEM, "body": BODY, "commodity": "Gold", "lat": LAT, "lon": LON}))
queue.start(queue.next_due(NOON))
entry, state = queue.finish(False, CAP_SAYS, now=NOON)
check("a capped answer keeps the removal and says so", state == "capped" and queue.count == 2, state)
check("nothing is due before the time the map gave", queue.next_due(NOON + 3600) is None
      and queue.next_due(MIDNIGHT - 1) is None)
check("and it is due after it", queue.next_due(MIDNIGHT + 1) is not None)
check("held until, for the status line", queue.held_until(NOON) == MIDNIGHT and queue.held_until(MIDNIGHT + 5) == 0)
# By the test's own clock: with the real one, this check and the next passed
# until 3 Dec 2026 00:00 UTC, the midnight written above, and failed after it.
check("a request kept while held waits for the same time",
      queue.add(MR.entry_for({"system": SYSTEM, "body": BODY, "commodity": "Iron", "lat": LAT, "lon": LON}),
                now=NOON + 60)
      and queue.held_until(NOON + 60) == MIDNIGHT)
check("it survives a restart: still held, nothing lost",
      MR.Queue(folder).count == 3 and MR.Queue(folder).next_due(NOON + 60) is None
      and MR.Queue(folder).next_due(MIDNIGHT + 1) is not None)
queue2 = MR.Queue(folder)
queue2.start(queue2.next_due(MIDNIGHT + 1))
check("the hour's allowance is not a cap: kept, tried again soon",
      queue2.finish(False, HOUR_SAYS, now=MIDNIGHT + 1)[1] == "later" and queue2.next_due(MIDNIGHT + 2) is not None)

print("-- in the app: said once, not retried before its time --")
cap = new_app(settings=dict(A.DEFAULT_SETTINGS))
answer(cap, (466, 0.0, 0.0))
cap.delete_deposit(cap.store.at(SYSTEM, BODY)[0]["id"])
check("the removal went out", [c for c in cap.community.calls if c[0] == "own_remove"] and cap.map_removals.inflight is not None)
cap.lines.clear()
cap.own_removed(False, CAP_SAYS, now=NOON)
check("the status line says it in plain words",
      cap.lines == ["The map takes 20 of your own deletes a day. This one is kept and will be taken off tomorrow."],
      cap.lines)
check("it is kept", cap.map_removals.count == 1 and MR.Queue(cap.store.folder).count == 1)
calls = len([c for c in cap.community.calls if c[0] == "own_remove"])
for moment in (NOON + 301, NOON + 3600, NOON + 7200, MIDNIGHT - 5):
    cap._map_removal_try = 0.0
    cap.map_removals_check(None, now=moment)
check("the tick does not ask again before the time the map gave",
      len([c for c in cap.community.calls if c[0] == "own_remove"]) == calls and cap.map_removals.inflight is None)
cap._map_removal_try = 0.0
cap.map_removals_check(None, now=MIDNIGHT + 10)
check("after it, it is asked", len([c for c in cap.community.calls if c[0] == "own_remove"]) == calls + 1)
cap.own_removed(False, CAP_SAYS, now=MIDNIGHT + 10)
check("a second capped answer is not said again",
      len([l for l in cap.lines if l.startswith("The map takes 20")]) == 1, cap.lines)
cap.map_removals.start(cap.map_removals.next_due(MIDNIGHT + 1 + 86400))
cap.own_removed(True, json.dumps({"ok": True, "removed": 1}), now=MIDNIGHT + 86400 + 1)
check("when the map takes it, it is said and no longer kept",
      cap.lines[-1] == "Deleted, and taken off the community map: 1 copy" and cap.map_removals.count == 0, cap.lines[-1])
held = new_app(settings=dict(A.DEFAULT_SETTINGS))
answer(held, (466, 0.0, 0.0))
held.delete_deposit(held.store.at(SYSTEM, BODY)[0]["id"])
held.own_removed(False, CAP_SAYS, now=NOON)
held.lines.clear()
answer(held, (900, 0.0, 400 * M))
held.take_off_map({"system": SYSTEM, "body": BODY, "commodity": "Gold", "lat": LAT + 1.0, "lon": LON}, "that Gold", now=NOON + 5)
check("another delete while the cap holds is kept and says the cap, not that the map is unreachable",
      held.map_removals.count == 2 and held.lines and held.lines[-1].startswith("The map takes 20"), held.lines)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
