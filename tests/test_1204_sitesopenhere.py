"""1.204: My sites opens on the body you are on.

With sites of yours on the body you are at, opening My sites opens that
system and body in the systems list and scrolls both lists to them. With
none there, or with the switch in Settings off, both open as they always
did. What you fold stays folded, and nothing opens by itself.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_sitesopenhere.py
"""
import faulthandler
import json
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
import waitlib                # noqa: E402

TMP = tempfile.mkdtemp(prefix="edsmt-openhere-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as _exc:
    print("  SKIP  the window needs a display (%s)" % _exc)
    print("\nFAILURES: 0")
    sys.exit(0)

import overlay as OV          # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A             # noqa: E402

A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
               "welcome_seen_version": A.APP_VERSION, "sites_show_places": True}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.worker.submit = lambda tag, fn: None
app.geometry("1500x950+0+0")
store = app.store
for n in range(60):
    system = "Ega Sector %02d" % n
    for m in range(3):
        body = "%s A %d" % (system, m + 1)
        for number in ("1", "2"):
            store.locations.append({
                "system": system, "body": body, "location": number, "lat": 1.0, "lon": 1.0,
                "radius_m": 1e6, "commodities": "Gold",
                "recorded": "2026-11-%02dT10:00:00Z" % (n % 28 + 1)})
where = ["", ""]
app.here = lambda: tuple(where)


def shut():
    tool = app.docked_tools.get("sites")
    if tool is not None:
        tool.destroy()
    app.sites_window = None


def opened(system="", body=""):
    where[:] = [system, body]
    win = app.open_sites()
    waitlib.settled(app)
    return win


def rows(table):
    return [table.payload(i) for i in range(table.row_count())]


def at(row, system, body):
    return row.get("system") == system and row.get("body") == body


def in_view(table, wanted):
    """The rows wanted, wholly among those the table shows."""
    first, height = table._offset, table._fit_rows()
    index = next((i for i, row in enumerate(rows(table)) if wanted(row)), None)
    return index is not None and first <= index < first + height


def look(win):
    """Everything the player sees of the two lists: order, what is open,
    where each is scrolled to and which row is picked."""
    return ([tuple(sorted((k, str(v)) for k, v in row.items() if k in (
                "kind", "system", "body", "location", "ground"))) for row in rows(win.places)],
            [A.SBK.key_of(row) for row in rows(win.table)], win.places._offset, win.table._offset,
            win.places._focus, win.table._focus, sorted(win._open))


print("== the switch ==")
check("on out of the box, with a tip", A.DEFAULT_SETTINGS.get("sites_open_here") is True
      and "sites_open_here" in A.SETTING_TIPS)

print("== a body with sites of yours ==")
S, B = "Ega Sector 41", "Ega Sector 41 A 2"
app.settings["sites_open_here"] = False
plain = look(opened("Elsewhere", "Elsewhere 1"))
shut()
app.settings["sites_open_here"] = True
win = opened(S, B)
kinds = [row["kind"] for row in rows(win.places)]
check("its body is open, and no other", kinds.count("location") == 2 and all(
    at(row, S, B) for row in rows(win.places) if row["kind"] == "location"), kinds.count("location"))
check("  ... in view, with its locations", in_view(win.places, lambda r: r["kind"] == "body" and at(r, S, B))
      and in_view(win.places, lambda r: r["kind"] == "location" and at(r, S, B) and r["location"] == "2"),
      (win.places._offset, win.places._fit_rows()))
check("  ... and picked", at(win.places.focus_row() or {}, S, B))
check("the sites list has it picked and in view", at(win.table.focus_row() or {}, S, B)
      and in_view(win.table, lambda r: at(r, S, B)))
check("its deposits are the ones below", at(win._site or {}, S, B), win._site)

print("== what you fold stays folded ==")
win.open_place(next(row for row in rows(win.places) if row["kind"] == "body" and at(row, S, B)))
app.show_map()
win = opened(S, B)
check("opened again on the same body, it is still folded",
      not any(row["kind"] == "location" for row in rows(win.places)))
win = opened("Ega Sector 07", "Ega Sector 07 A 1")
check("on another body, that one is opened", any(
    row["kind"] == "location" and at(row, "Ega Sector 07", "Ega Sector 07 A 1") for row in rows(win.places)))
win = opened(S, B)
check("and back on the first, still folded, but in view", not any(
    row["kind"] == "location" and at(row, S, B) for row in rows(win.places))
    and in_view(win.places, lambda r: r["kind"] == "body" and at(r, S, B)))
before = look(win)
win.refresh()
check("a refresh opens nothing", look(win)[6] == before[6])

print("== sorted another way, or your own marks first ==")
shut()
win = opened(S, B)
win.sort_by(0)
win = opened(S, B)
check("a list sorted by you keeps its order, with the body's site picked and in view",
      [r["system"] for r in rows(win.table)] == sorted(r["system"] for r in rows(win.table))
      and at(win.table.focus_row() or {}, S, B) and in_view(win.table, lambda r: at(r, S, B)))

print("== none of yours there, no body, or the switch off: as always ==")
shut()
check("a body with no sites of yours changes nothing", look(opened("Elsewhere", "Elsewhere 1")) == plain)
shut()
check("a system with sites, but not on this body, changes nothing",
      look(opened(S, S + " B 9"))[0] == plain[0])
shut()
no_body = look(opened("", ""))
check("no body known changes nothing", no_body == plain)
shut()
app.settings["sites_open_here"] = False
win = opened(S, B)
check("the switch off: every system folded, the list at its top",
      look(win)[0] == plain[0] and not win._open and win.places._offset == 0)

print("== a list three rows tall ==")
shut()
app.settings["sites_open_here"] = True
Table = type(win.places)
tall = Table._fit_rows
Table._fit_rows = lambda self: 3
try:
    win = opened(S, B)
    check("the body and both its locations are the three rows",
          in_view(win.places, lambda r: r["kind"] == "body" and at(r, S, B))
          and in_view(win.places, lambda r: r["kind"] == "location" and at(r, S, B)
                      and r["location"] == "2"), win.places._offset)
finally:
    Table._fit_rows = tall

print("== nothing opens by itself ==")
shut()
app.settings["sites_open_here"] = True
app.show_map()
where[:] = [S, B]
app.refresh_everything()
waitlib.settled(app)
check("reaching a body opens no window", app.docked_tools.get("sites") is None and app.active_tab == "map")

print("== in Settings ==")
app.open_settings()
waitlib.settled(app)
settings = app.docked_tools.get("settings") or getattr(app, "settings_window", None)
check("the switch is there", settings is not None and "sites_open_here" in settings.toggles)
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
