"""1.204: two commanders in one journal folder get one book each.

The finds, the sessions and the swept ground are kept per commander, picked
by the CMDR name the journal gives. The books written before stay where they
are and belong to the commander they name, and a backup is taken first.

    python tests/test_1204_cmdrbooks.py
"""
import json
import os
import shutil
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-cmdrbooks-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import cmdrbooks as CB     # noqa: E402
import journal as JN       # noqa: E402
import survey as SV        # noqa: E402
import coverage as CV      # noqa: E402
import startbackup as STB  # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def write_csv(path, fields, rows):
    import csv
    with open(path, "w", encoding="utf-8", newline="") as handle:
        out = csv.DictWriter(handle, fieldnames=fields)
        out.writeheader()
        for row in rows:
            out.writerow(row)


def ev(ts, name, **fields):
    fields.update({"timestamp": ts, "event": name})
    return json.dumps(fields)


def journal(folder, stamp, cmdr, day):
    lines = [
        ev(day + "T10:00:00Z", "Fileheader", part=1, language="English/UK", gameversion="4.1.0.0"),
        ev(day + "T10:00:01Z", "Commander", FID="F1" + cmdr, Name=cmdr),
        ev(day + "T10:00:02Z", "LoadGame", FID="F1" + cmdr, Commander=cmdr, Ship="Python",
           ShipID=3, GameMode="Open", Credits=1000),
        ev(day + "T10:00:03Z", "Location", StarSystem="Col 285 Sector AB-C d1", SystemAddress=1,
           Body="Col 285 Sector AB-C d1 2 a", BodyType="Planet", Docked=False, StarPos=[1, 2, 3]),
        ev(day + "T10:01:00Z", "LaunchSRV", SRVType="mev_rhino", SRVType_Localised="SRV Rhino",
           Loadout="default", ID=53, PlayerControlled=True),
        ev(day + "T10:02:00Z", "MiningRefined", Type="$platinum_name;", Type_Localised="Platinum"),
        ev(day + "T10:02:30Z", "MiningRefined", Type="$platinum_name;", Type_Localised="Platinum"),
        ev(day + "T10:05:00Z", "DockSRV", SRVType="mev_rhino", SRVType_Localised="SRV Rhino", ID=53),
    ]
    path = os.path.join(folder, "Journal.%s.01.log" % stamp)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return path


def raw(folder, name):
    with open(os.path.join(folder, name), "rb") as handle:
        return handle.read()


print("\n-- the first book: whose it is, a backup, and an alt's rows moved to the alt --")
data = os.path.join(TMP, "d1")
os.makedirs(data)
write_csv(os.path.join(data, "sessions.csv"), SV.SESSION_FIELDS,
          [{"id": "s%d" % i, "started": "2026-12-0%dT10:00:00Z" % i, "ended": "2026-12-0%dT11:00:00Z" % i,
            "closed": "1", "cmdr": who, "notes": "kept, \u00e9 \u2028 too"}
           for i, who in ((1, "Jameson"), (2, "Kirk"), (3, "Jameson"))])
write_csv(os.path.join(data, "deposits.csv"), SV.DEPOSIT_FIELDS,
          [{"id": "d1", "system": "Sol", "body": "Mars", "location": "1", "cmdr": "Jameson"},
           {"id": "d2", "system": "Sol", "body": "Mars", "location": "1", "cmdr": "Kirk"},
           {"id": "d3", "system": "Sol", "body": "Moon", "location": "2", "cmdr": "Kirk"},
           {"id": "d4", "system": "Sol", "body": "Moon", "location": "3", "cmdr": ""},
           {"id": "d5", "system": "Sol", "body": "Moon", "location": "3", "cmdr": "Somebody"},
           {"id": "d6", "system": "Sol", "body": "Moon", "location": "3", "cmdr": "Somebody"},
           {"id": "d7", "system": "Sol", "body": "Moon", "location": "3", "cmdr": "Somebody"}])
write_csv(os.path.join(data, "locations.csv"), SV.LOCATION_FIELDS,
          [{"id": "l1", "system": "Sol", "body": "Mars", "location": "1", "cmdr": "Jameson"},
           {"id": "l2", "system": "Sol", "body": "Moon", "location": "2", "cmdr": "Kirk"},
           {"id": "l3", "system": "Sol", "body": "Moon", "location": "3", "cmdr": "Kirk"}])
with open(os.path.join(data, "sessions-seen.json"), "w", encoding="utf-8") as handle:
    handle.write('{"at": 1764600000, "keys": []}')
swept = CV.CoverageBook(data)
os.makedirs(swept.folder)
with open(swept.path_for("Sol", "Mars"), "w", encoding="utf-8") as handle:
    handle.write("{}")
names = ("sessions.csv", "deposits.csv", "locations.csv")
before = {n: raw(data, n) for n in names}


def ids(folder, name, fields):
    return [r["id"] for r in SV._read(os.path.join(folder, name), fields)]


# The alt is seen first; the sessions name Jameson most, so the book is his.
alt = CB.folder_for(data, "Kirk")
check("an alt gets a folder of its own", os.path.dirname(alt) == os.path.join(data, CB.SUB), alt)
check("the first book belongs to whoever the sessions name most, not who was imported", CB.owner(data) == "Jameson")
check("and that commander keeps it", CB.folder_for(data, "JAMESON ") == data)
check("Kirk's session moved", (ids(data, "sessions.csv", SV.SESSION_FIELDS),
                               ids(alt, "sessions.csv", SV.SESSION_FIELDS)) == (["s1", "s3"], ["s2"]))
check("Kirk's finds moved, everybody else's stayed",
      (ids(data, "deposits.csv", SV.DEPOSIT_FIELDS), ids(alt, "deposits.csv", SV.DEPOSIT_FIELDS))
      == (["d1", "d4", "d5", "d6", "d7"], ["d2", "d3"]))
check("a signal both have finds in is in both",
      (ids(data, "locations.csv", SV.LOCATION_FIELDS), ids(alt, "locations.csv", SV.LOCATION_FIELDS))
      == (["l1", "l3"], ["l1", "l2", "l3"]))
check("a row keeps every word", SV.Earnings(alt).sessions[0]["notes"] == "kept, \u00e9 \u2028 too")
check("the swept ground of a shared body is in both",
      os.path.isfile(CV.CoverageBook(alt).path_for("Sol", "Mars")) and os.path.isfile(swept.path_for("Sol", "Mars")))
check("what is already booked stays booked", SV.Earnings(alt)._seen_at == 1764600000)
zips = sorted(os.listdir(os.path.join(data, CB.BACKUP_SUB)))
same = []
for name in zips:
    with zipfile.ZipFile(os.path.join(data, CB.BACKUP_SUB, name)) as bundle:
        same.append(all(bundle.read(n) == before[n] for n in names))
check("backups hold the first book as it was", same and all(same), (zips, same))
CB.folder_for(data, "kirk")
check("asked again: nothing more is made", sorted(os.listdir(os.path.join(data, CB.BACKUP_SUB))) == zips)
check("two commanders are listed", CB.commanders(data) == ["Jameson", "Kirk"], CB.commanders(data))
check("before anybody is named: the first book", CB.folder_for(data, "") == data)

print("\n-- one commander: nothing moves --")
one = os.path.join(TMP, "d1b")
os.makedirs(one)
write_csv(os.path.join(one, "sessions.csv"), SV.SESSION_FIELDS, [{"id": "s1", "cmdr": "Jameson"}])
was = raw(one, "sessions.csv")
check("the same folder, byte for byte", CB.folder_for(one, "Jameson") == one and raw(one, "sessions.csv") == was)
check("with a backup", len(os.listdir(os.path.join(one, CB.BACKUP_SUB))) == 1)

print("\n-- a full disk --")
full = os.path.join(TMP, "d1c")
os.makedirs(full)
write_csv(os.path.join(full, "sessions.csv"), SV.SESSION_FIELDS,
          [{"id": "s1", "cmdr": "A"}, {"id": "s2", "cmdr": "A"}, {"id": "s3", "cmdr": "B"}])
CB.folder_for(full, "A")
real, SV._write = SV._write, lambda path, fields, rows: False
try:
    CB.folder_for(full, "B")
    check("a book that cannot be written is an error", False)
except OSError:
    check("a book that cannot be written is an error", True)
SV._write = real
check("and nothing left the first one", ids(full, "sessions.csv", SV.SESSION_FIELDS) == ["s1", "s2", "s3"])
later = CB.folder_for(full, "B")
check("the next time makes it", ids(later, "sessions.csv", SV.SESSION_FIELDS) == ["s3"])

print("\n-- a book that names nobody goes to the first commander seen --")
blank = os.path.join(TMP, "d2")
os.makedirs(blank)
write_csv(os.path.join(blank, "sessions.csv"), SV.SESSION_FIELDS, [{"id": "s1"}])
check("first seen keeps it", CB.folder_for(blank, "Spock") == blank and CB.owner(blank) == "Spock")
fresh = os.path.join(TMP, "d3")
check("a new install: the first commander has the first book", CB.folder_for(fresh, "Uhura") == fresh)
check("with nothing to back up, no backup", not os.path.isdir(os.path.join(fresh, CB.BACKUP_SUB)))

print("\n-- the real reader, two commanders, the app's own loop --")
jfolder = os.path.join(TMP, "journals")
os.makedirs(jfolder)
appdata = os.path.join(TMP, "d4")
os.makedirs(appdata)
keep, APP.DATA_DIR = APP.DATA_DIR, appdata
reader = JN.JournalWatcher(jfolder)
reader.no_log = True


class App:
    book_for_cmdr = APP.EDSMT.book_for_cmdr
    save_refined = APP.EDSMT.save_refined
    _survey_map = APP.EDSMT._survey_map
    book_recovered = APP.EDSMT.book_recovered

    def __init__(self):
        self.store = SV.Survey(appdata)
        self.earnings = SV.Earnings(appdata)
        self.earnings.on_closed = len
        self.survey_book = CV.CoverageBook(appdata)
        self.said, self.cmap = [], "a map"

    def say(self, text, colour=None):
        self.said.append(text)

    def trouble(self, what, exc):
        self.said.append("TROUBLE %s %r" % (what, exc))

    def play(self):
        """What tick() does with the reader's notes."""
        for _ in range(4):
            reader.poll()
            for note in reader.drain_runs():
                self.book_for_cmdr(note.get("cmdr"))
                self.earnings.observe(note)
            self.book_for_cmdr(reader.cmdr)


app = App()
journal(jfolder, "2026-12-20T100000", "Jameson", "2026-12-20")
app.play()
check("the first commander's book is the first book", app.store.folder == appdata and app.said == [], app.said)
app.earnings.multi = True
journal(jfolder, "2026-12-21T100000", "Kirk", "2026-12-21")
app.play()
kirk = CB.folder_for(appdata, "Kirk")


def tonnes(folder):
    return [(r["cmdr"], sum(SV.unpack_counts(r["mined"]).values())) for r in SV.Earnings(folder).sessions]


check("Jameson's session is in the first book", tonnes(appdata) == [("Jameson", 2)], tonnes(appdata))
check("Kirk's is in Kirk's", tonnes(kirk) == [("Kirk", 2)], tonnes(kirk))
check("the finds and the swept ground follow", app.store.folder == kirk
      and app.survey_book.folder == os.path.join(kirk, "coverage") and app.cmap is None)
check("the window's choices carry over", app.earnings.on_closed is len and app.earnings.multi)
check("it says whose book it is", len(app.said) == 1 and "Kirk" in app.said[0], app.said)
now = app.earnings
check("the same commander again changes nothing", not app.book_for_cmdr("kirk") and app.earnings is now)
app.book_for_cmdr("Jameson")
check("back again: the first book", app.store.folder == appdata
      and [r["cmdr"] for r in app.earnings.sessions] == ["Jameson"])

print("\n-- sessions found in older journals go to their own commander --")
app._recovered_rows = [
    {"id": "a", "started": "2026-11-01T10:00:00Z", "ended": "2026-11-01T11:00:00Z",
     "closed": "1", "cmdr": "Jameson", "kind": SV.RHINO},
    {"id": "b", "started": "2026-11-02T10:00:00Z", "ended": "2026-11-02T11:00:00Z",
     "closed": "1", "cmdr": "Kirk", "kind": SV.RHINO}]
check("one is this commander's", app.book_recovered() == 1)
check("each is in its own book", [r["cmdr"] for r in SV.Earnings(appdata).sessions] == ["Jameson"] * 2
      and [r["cmdr"] for r in SV.Earnings(kirk).sessions] == ["Kirk"] * 2)
APP.DATA_DIR = keep

print("\n-- a backup carries every book --")
path, _count = SV.Survey(kirk, root=appdata).backup_to(os.path.join(TMP, "out"))
other = os.path.join(TMP, "d6")
SV.Survey(other).restore_from(path)
check("taken from either book, put back whole", tonnes(other)[0][0] == "Jameson"
      and [r["cmdr"] for r in SV.Earnings(CB.folder_for(other, "Kirk")).sessions] == ["Kirk"] * 2)
path, _count = STB.make(appdata, {}, os.path.join(TMP, "start"))
with zipfile.ZipFile(path) as bundle:
    check("the start backup too", any(n.startswith("commanders/kirk") and n.endswith("/sessions.csv")
                                      for n in bundle.namelist()), bundle.namelist())
for bad in ("commanders/x.csv", "commanders/../x.csv", "commanders/a/b/x.csv", "commanders/a/coverage/b/x"):
    check("refused: %s" % bad, not SV.backup_member_ok(bad))

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
loop = source[source.index("for note in self.watcher.drain_runs():"):][:400]
check("tick() opens the note's own book before anything is booked",
      "self.book_for_cmdr(note.get(" in loop and loop.index("book_for_cmdr") < loop.index("extras_seen"))

shutil.rmtree(TMP, ignore_errors=True)
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
