"""1.204: your personal records in a small box on Earnings > Sessions, and
your star, note and "only where I have mined" on bodies in Where to land.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_records.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="edsmt-records-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import bodymarks as BMK    # noqa: E402
import records as REC      # noqa: E402
import sitebook as SBK     # noqa: E402
import survey as SV        # noqa: E402
from waitlib import settled   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def session(started, ended, credits=0, tonnes=0, body="Ega 1", **more):
    return dict({"id": started, "system": "Ega", "body": body, "started": started,
                 "ended": ended, "kind": SV.RHINO, "closed": "1", "credits": str(credits), "cost": "0",
                 "mined": "Gold:%d" % tonnes if tonnes else ""}, **more)


LONG = session("2026-12-01T10:00:00Z", "2026-12-01T14:00:00Z", 80000000, 100)
FAST = session("2026-12-02T10:00:00Z", "2026-12-02T11:00:00Z", 60000000, 60, body="Ega 2")
FULL = session("2026-12-03T10:00:00Z", "2026-12-03T13:00:00Z", 30000000, 250, body="Ega 3")
FLASH = session("2026-12-04T10:00:00Z", "2026-12-04T10:09:00Z", 900000000, 900)

print("== the records ==")
got = REC.best([FULL, FLASH, FAST, LONG])
check("the best session is the most credits kept",
      got["Best session"] == {"value": 80000000, "where": "Ega 1, 2026-12-01"}, got)
check("the most tonnes", got["Most tonnes"] == {"value": 250, "where": "Ega 3, 2026-12-03"}, got)
check("the best rate is the fast one",
      got["Best Cr/hr"] == {"value": 60000000, "where": "Ega 2, 2026-12-02"}, got)
check("nine minutes counts for nothing", REC.best([FLASH]) == {}, REC.best([FLASH]))
ten = dict(FLASH, ended="2026-12-04T10:10:00Z")
check("ten minutes counts", REC.best([ten])["Most tonnes"]["value"] == 900)
check("time paused does not make up the ten",
      REC.best([dict(ten, paused="120")]) == {}, REC.best([dict(ten, paused="120")]))
again = dict(LONG, started="2026-12-05T10:00:00Z", ended="2026-12-05T14:00:00Z")
check("the first to reach a figure keeps it",
      REC.best([again, LONG])["Best session"]["where"].endswith("2026-12-01"))
check("nothing sold is no best session", list(REC.best([session(
    "2026-12-06T10:00:00Z", "2026-12-06T11:00:00Z", 0, 5)])) == ["Most tonnes"])
check("nothing, and rubbish, are no records", REC.best([]) == {} == REC.best([None, {}]))

print("== stars and notes ==")
check("Ega 11 and Ega 1 1 are two bodies", BMK.key("Ega", "Ega 11") != BMK.key("Ega", "Ega 1 1"))
check("the short name and case are the same body", BMK.key("Ega", "Ega A 1") == BMK.key("EGA", "a 1"))
book = SBK.SiteBook(TMP)
book.set_favourite("ega|ega1|2", True)
one = BMK.key("Ega", "Ega 1")
check("a star is kept", book.mark_body(one, star=True) and SBK.SiteBook(TMP).bodies() == {
    one: {"star": True, "note": ""}}, book.bodies())
book.mark_body(one, note="  steep   to the north ")
check("a note goes beside it, tidied",
      book.bodies()[one] == {"star": True, "note": "steep to the north"}, book.bodies())
book.set_favourite("ega|ega2|1", True)
check("starring a site keeps them, and they keep the starred sites",
      book.bodies()[one]["star"] and len(book.favourites()) == 2)
book.mark_body(one, star=False)
book.mark_body(one, note="")
check("a body with neither is not kept", book.bodies() == {}, book.bodies())
check("a long note is cut", len(BMK.tidy("x" * 900)) == BMK.NOTE_MAX)
check("rubbish in the file is left out", BMK.clean({"a": 1, "b": {"star": "yes"}}) == {} == BMK.clean([]))

print("== where you have mined ==")
where = BMK.mined([{"system": "Ega", "body": "Ega 1", "mined": "Gold:3"},
                   {"system": "Ega", "body": "Ega 2", "mined": ""},
                   {"system": "Ega", "body": "Ega 4", "mined": "", "cycles": "12"}],
                  [FULL, session("2026-12-06T10:00:00Z", "2026-12-06T11:00:00Z", body="Ega 5")])
check("a deposit with tonnes, one worked out before, and a session's body; a find alone is not",
      where == {BMK.key("Ega", "Ega %d" % n) for n in (1, 3, 4)}, where)

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as _exc:
    HAVE_DISPLAY = False
    print("  SKIP  the windows need a display (%s)" % _exc)

if HAVE_DISPLAY:
    import overlay as OV
    OV.foreground_is_game = lambda: None
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    JOURNALS = os.path.join(TMP, "journals")
    os.makedirs(JOURNALS, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
                   "welcome_seen_version": A.APP_VERSION}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None
    app.worker.submit = lambda tag, fn: None
    app.watcher.system = "Ega"

    def pump(times=4):
        settled(app, times)

    print("== the box in Earnings ==")
    app.earnings.sessions = [dict(row) for row in (LONG, FAST, FULL)]
    app.earnings.load = lambda: None
    win = A.EarningsWindow(app)
    win.show_page("Sessions", keep=False)
    pump(8)
    said = {name: (figure.cget("text"), place.cget("text"))
            for name, (figure, place) in win.records.items()}
    check("each record with its figure, place and day",
          said["Most tonnes"] == ("250 t", "Ega 3, 2026-12-03")
          and said["Best session"][0].endswith(" Cr") and "2026-12-01" in said["Best session"][1]
          and said["Best Cr/hr"][0].endswith(" Cr/hr"), said)
    check("it is on show under the sessions", win.records_box.winfo_ismapped()
          and win.records_box.winfo_rooty() > win.scroller.winfo_rooty()
          and win.records_box.winfo_rooty() < win.summary.winfo_rooty())
    win.show_page("System prices", keep=False)
    pump()
    check("and not on the other pages", not win.records_box.winfo_ismapped())
    win._rows = []
    win._show_records()
    check("with no session there is none yet",
          win.records["Best session"][1].cget("text") == "none yet")
    win.destroy()

    print("== Where to land ==")
    rows = SV.rank_bodies("Ega", [{"body": "Ega %d" % n, "landable": True,
                                   "planet_class": SV.ROCKY} for n in (1, 2, 3)])
    app.land_rows = lambda system, landable_only=True: [dict(r) for r in rows]
    app.store.deposits = []
    app._site_book = SBK.SiteBook(os.path.join(TMP, "books"))
    win = A.LandWindow(app)
    pump()

    def row_of(body):
        return next(r for r in win._rows if r["body"] == body)

    def buttons(body):
        return {b[0]: b for b in win._buttons(row_of(body))}

    check("every body has a star and a note to press",
          all({"\u2606", "note"} <= set(buttons("Ega %d" % n)) for n in (1, 2, 3)), buttons("Ega 1"))
    before = win.as_text()
    buttons("Ega 2")["\u2606"][1]()
    check("the star shows on the body", win._land_row(row_of("Ega 2"))[0][0] == "\u2605 2",
          win._land_row(row_of("Ega 2"))[0])
    win.write_note(row_of("Ega 2"), "flat, good for six rigs")
    check("the note shows under Yours", "flat, good for six rigs" in win._land_row(row_of("Ega 2"))[
        A.LAND_HEADERS.index("Yours")][0])
    check("neither is in Copy all or the copied row", win.as_text() == before
          and "flat" not in str([t for _l, _w, t in win._copies(row_of("Ega 2"))]))
    win.star_only.set(True)
    win._paint()
    check("Starred only", [r["body"] for r in win._rows] == ["Ega 2"], win._rows)
    win.star_only.set(False)
    win.mined_only.set(True)
    win._paint()
    check("Only where I have mined", sorted(r["body"] for r in win._rows) == ["Ega 1", "Ega 2", "Ega 3"])
    app.earnings.sessions = [dict(FULL)]
    win._paint()
    check("which is by your sessions", [r["body"] for r in win._rows] == ["Ega 3"], win._rows)
    win.star_only.set(True)
    win._paint()
    check("both at once can be none, and it says why", not win._rows
          and "one you have starred or mined" in win._advice("Ega"), win._advice("Ega"))
    win.star_only.set(False)
    win.mined_only.set(False)
    win._paint()
    asked = []
    A.EDSMT._ask_words = staticmethod(lambda title, text: asked.append(text) or None)
    win.write_note(row_of("Ega 2"))
    check("the box says what the note is now, and Cancel keeps it",
          "flat, good for six rigs" in asked[0] and row_of("Ega 2")["own_note"], asked)
    A.EDSMT._ask_words = staticmethod(lambda title, text: "")
    win.write_note(row_of("Ega 2"))
    check("OK with nothing typed takes it off", not row_of("Ega 2")["own_note"])
    far = [{"system": "Ega", "body": "Ega 2", "short": "2"}, {"system": "Oth", "body": "Oth 2", "short": "2"}]
    marked = win._own(far)
    check("the longer list has the star on the right system's body",
          [bool(r.get("starred")) for r in marked] == [True, False]
          and A.land_far_cells(marked[0])[0][0] == "\u2605 2", marked)
    win.destroy()
    try:
        app.destroy()
    except Exception:
        pass

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
