"""1.204: the deposits list is kept when only the pick has changed, and built
again for anything else it shows.

After each change - a figure edited, a find added or removed, another order,
another signal, a mark, a key, a theme - the rows on screen are compared with
the rows a list built from nothing shows. Any difference is a list left
showing something old.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_depositlist.py
"""
import faulthandler
import json
import os
import socket
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
TMP = tempfile.mkdtemp(prefix="edsmt-list-")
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
    root = tkinter.Tk()
    root.destroy()
except Exception as exc:
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % exc)
    print("FAILURES: 0")
    sys.exit(0)

import urllib.error     # noqa: E402
import urllib.request   # noqa: E402


def no_network(*args, **kwargs):
    raise urllib.error.URLError("no network in this check")


urllib.request.urlopen = no_network


def no_socket(*args, **kwargs):
    raise OSError("no network in this check")


socket.create_connection = no_socket
socket.getaddrinfo = no_socket

import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A       # noqa: E402

DATA = os.path.join(TMP, "data")
GAME = os.path.join(TMP, "game")
os.makedirs(DATA)
os.makedirs(GAME)
A.DATA_DIR = DATA
A.SETTINGS_FILE = os.path.join(DATA, "settings.json")
settings = {"asked_to_share": True, "tour_done": True, "journal_dir": GAME,
            "welcome_seen_version": A.APP_VERSION}
for name in ("community_enabled", "community_auto_share", "share_market_prices", "eddn_upload", "leaderboard_optin",
             "verify_my_finds", "auto_download_updates", "squadron_share", "discord_presence", "stream_enabled"):
    settings[name] = False
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump(settings, handle)

SYSTEM, BODY = "Raxxla Test 1", "Raxxla Test 1 A 1"
LAT, LON = 14.2745, -80.1302
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.speak = lambda *a, **k: None
app.after = lambda *a, **k: "list"
app.after_cancel = lambda *a, **k: None


def pump():
    app.update_idletasks()
    app.update()


spot = {"signal": "1"}
app.here = lambda: (SYSTEM, BODY)
app.signal = lambda: spot["signal"]
app.store.set_location(SYSTEM, BODY, "1", lat=LAT, lon=LON)


def add(n, **more):
    row = dict(system=SYSTEM, body=BODY, location="1", commodity="Iridium", rigs="2",
               lat="%.6f" % (LAT + 0.001 * n), lon="%.6f" % LON, cmdr="Raxxla One")
    row.update(more)
    return app.store.add_deposit(**row)


finds = [add(n) for n in range(4)]
app.selected = None


def shown():
    """Every word and colour in the list and its heading, top to bottom."""
    out = []

    def walk(widget):
        for option in ("text", "fg_color", "text_color", "fg", "bg"):
            try:
                out.append((option, str(widget.cget(option))))
            except Exception:
                pass
        for child in widget.winfo_children():
            if str(child.winfo_class()) in ("CTkFrame", "CTkButton", "CTkLabel", "Frame", "Label") \
                    or hasattr(child, "cget"):
                walk(child)

    for child in app.deposit_list.winfo_children():
        walk(child)
    out.append(("header", app.deposit_header.cget("text")))
    return out


def rows_up():
    return list(app.deposit_list.winfo_children())


def refresh():
    app.refresh_deposits()
    pump()


def as_fresh(label, rebuilt=True):
    """Refresh after a change, then build from nothing: the two must agree."""
    before = rows_up()
    refresh()
    kept_view, after = shown(), rows_up()
    app._deposit_rows = None
    refresh()
    fresh = shown()
    check("%s: shows what a new list shows" % label, kept_view == fresh,
          [pair for pair in zip(kept_view, fresh) if pair[0] != pair[1]][:3]
          or (len(kept_view), len(fresh)))
    if rebuilt is not None:
        check("%s: %s" % (label, "built again" if rebuilt else "the rows are kept"),
              (after != before) is rebuilt, (len(before), len(after)))


def words():
    return " | ".join(text for option, text in shown() if option in ("text", "header"))


refresh()
def edit_buttons():
    """How many rows of your own are up: one edit button each."""
    return sum(1 for line in rows_up() for child in line.winfo_children()
               if isinstance(child, A.ctk.CTkButton) and child.cget("text") == "edit")


check("the four finds are listed", edit_buttons() == 4, edit_buttons())
ids = [row["id"] for row in app.store.at(SYSTEM, BODY, "1")]

print("== only the pick, or the times no row shows ==")
app.selected = app.store.at(SYSTEM, BODY, "1")[1]
as_fresh("another row picked", rebuilt=False)
app.selected = None
as_fresh("nothing picked", rebuilt=False)
app.store.update_deposit(ids[0], checked_at="2026-12-22T10:00:00Z")
as_fresh("checked just now", rebuilt=False)

print("== anything a row shows ==")
for label, change, expect in (
        ("rigs edited", {"rigs": "5"}, "5R"),
        ("commodity edited", {"commodity": "Painite"}, "Painite"),
        ("a new amount", {"amount": "High"}, "High"),
        ("marked depleted", {"amount": "Depleted", "depleted_at": "2026-11-05T10:00:00Z"}, "depleted 5 Nov"),
        ("the day it was depleted", {"depleted_at": "2026-11-09T10:00:00Z"}, "depleted 9 Nov"),
        ("tonnes mined", {"mined": "Painite:12"}, "12t mined"),
        ("a note written", {"notes": "behind the ridge"}, "note")):
    app.store.update_deposit(ids[0], **change)
    as_fresh(label)
    check("%s: %r is on screen" % (label, expect), expect in words(), words())

print("== finds added, removed, moved in the order, another signal ==")
extra = add(5, commodity="Monazite")
as_fresh("a find added")
check("it is listed", "Monazite" in words(), words())
app.store.remove_deposit(extra["id"])
as_fresh("a find removed")
check("it has gone", "Monazite" not in words(), words())
real_order = app.in_patch_order
app.in_patch_order = lambda rows, *a: list(reversed(rows))
as_fresh("another order")
app.in_patch_order = real_order
refresh()
spot["signal"] = "2"
as_fresh("another signal")
check("the other signal's heading", "SIGNAL 2" in words(), words())

print("== the empty list, and a find filed under another number ==")
app.settings["keys"] = dict(app.settings.get("keys") or {})
real_key = app.key
app.key = lambda action, button="": "Ctrl+9" if action == "deposit" else real_key(action, button)
as_fresh("the key moved", rebuilt=None)
check("the empty list names the key bound now", "Ctrl+9" in words(), words())
app.key = real_key
spot["signal"] = "1"
refresh()
stray = add(1, location="7", commodity="Bromellite")
as_fresh("a find filed under another number")
check("it is listed under this one", "(signal 7)" in words(), words())
app.store.update_deposit(stray["id"], location="8")
as_fresh("its number changed")
check("with the new number", "(signal 8)" in words(), words())

print("== other commanders' finds, and the site's marks ==")
key = (SYSTEM.lower(), BODY.lower())


def theirs(rigs):
    return [{"id": "shared-1", "system": SYSTEM, "body": BODY, "location": "1", "commodity": "Alexandrite",
             "rigs": rigs, "amount": "", "lat": "%.6f" % (LAT - 0.02), "lon": "%.6f" % LON,
             "cmdr": "Raxxla Two", "shared": True}]


app.settings["show_shared_finds"] = True
app.shared = {key: {"rows": theirs("2"), "at": 0}}
as_fresh("a shared find arrived")
check("it is listed", "Raxxla Two" in words(), words())
app.shared[key]["rows"][0]["rigs"] = "4"
as_fresh("the shared find changed")
check("with the new figure", "4R" in words(), words())
app.mark_site(SYSTEM, BODY, "1", "good")
pump()
kept = shown()
app._deposit_rows = None
refresh()
check("a mark: shows what a new list shows", kept == shown(), "")
app.settings["show_shared_finds"] = False
as_fresh("shared finds switched off")
check("gone", "Raxxla Two" not in words(), words())

print("== the colours ==")
A.apply_app_theme(next(name for name in A.OV.THEME_ORDER if name != "cockpit"
                       and A.OV.theme_palette(name) != A.OV.theme_palette("cockpit")))
as_fresh("another theme")
A.apply_app_theme("cockpit")
refresh()

print("== a list that failed part of the way ==")
real_done = app._deposit_row_built
calls = []


def fail_second(row, button):
    calls.append(1)
    if len(calls) == 2:
        raise RuntimeError("made to fail")
    real_done(row, button)


app.store.update_deposit(ids[1], rigs="3")
app._deposit_row_built = fail_second
try:
    app.refresh_deposits()
except RuntimeError:
    pass
pump()
app._deposit_row_built = real_done
refresh()
check("is built again, whole, next time", edit_buttons() == len(app.store.at(SYSTEM, BODY, "1")) == 4,
      (edit_buttons(), len(app.store.at(SYSTEM, BODY, "1"))))

print("== the status strip and a word it has not measured ==")
strip = app.status_strip
cells = [(label, "A much longer name than before 123" if label == "SYSTEM" else value)
         for label, value in strip.cells]
strip.show(cells)
kept = [(cell.value, cell.x0) for cell in strip.shown]
strip._measure = A.TC.Measured(strip._value_font.measure)
strip.redraw()
check("new words are laid out as if measured afresh", kept == [(c.value, c.x0) for c in strip.shown], kept)

print("FAILURES: %d" % len(fails))
try:
    app.destroy()
except Exception:
    pass
sys.exit(1 if fails else 0)
