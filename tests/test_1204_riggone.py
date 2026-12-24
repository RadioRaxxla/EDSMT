"""1.204 (row 820): a destroyed rig is cleared with one press, for good.

The game writes nothing when a rig is destroyed, so EDSMT cannot know. The
real window is driven through a synthetic journal: rigs go down, the Rhino
drives past the warning distance, and the Rig gone button beside the status
line takes the rig off. After that nothing warns about it again - not on
the next tick, not on the next trip out, not after a restart. The last
warning over the game names the key that does the same, and for the second
Rhino's rigs that is the second Rhino's key.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
TMP = tempfile.mkdtemp(prefix="edsmt-1204-")
os.environ["LOCALAPPDATA"] = TMP
os.environ["HOME"] = TMP

import tkinter as tk  # noqa: E402

import survey as SV  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


def finish():
    print("FAILURES: %d" % len(FAILURES))
    if FAILURES:
        sys.exit(1)
    print("Everything passed.")
    sys.exit(0)


try:
    tk.Tk().destroy()
except tk.TclError:
    print("SKIP: no display")
    finish()

import overlay as OV  # noqa: E402

OV.foreground_is_game = lambda: None
import edsmt as A  # noqa: E402
from waitlib import settled  # noqa: E402

R = 2_100_000.0
HOME = (12.5, -45.5)
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS)
os.makedirs(A.DATA_DIR, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": JOURNALS, "tour_done": True, "overlay_enabled": False, "rig_offset_m": 0,
               "overlay_show_deposit": False}, handle)


def emit(*events):
    with open(os.path.join(JOURNALS, "Journal.2026-12-06T100000.01.log"), "a", encoding="utf-8") as out:
        for event in events:
            out.write(json.dumps(event) + "\n")


def at(metres, bearing=90.0):
    """The Rhino this far from where the rigs went down, and one tick."""
    lat, lon = SV.destination(HOME[0], HOME[1], bearing, metres, R) if metres else HOME
    with open(os.path.join(JOURNALS, "Status.json"), "w", encoding="utf-8") as out:
        json.dump({"timestamp": "2026-12-06T10:00:00Z", "event": "Status",
                   "Flags": (1 << 21) | (1 << 26), "Latitude": lat, "Longitude": lon,
                   "Heading": 90, "BodyName": "Ega 1", "PlanetRadius": R}, out)
    app.game = app.watcher.poll()
    app.redraw(tick=True)


def launch(ident, second):
    return {"timestamp": "2026-12-06T09:59:%02dZ" % second, "event": "LaunchSRV",
            "SRVType": "mev_rhino", "ID": ident, "PlayerControlled": True}


emit({"timestamp": "2026-12-06T09:59:00Z", "event": "Fileheader", "gameversion": "4.4.1.1", "part": 1},
     {"timestamp": "2026-12-06T09:59:01Z", "event": "Commander", "Name": "Jameson", "FID": "F1"},
     {"timestamp": "2026-12-06T09:59:30Z", "event": "ApproachBody", "StarSystem": "Ega", "Body": "Ega 1"},
     launch(11, 40))
app = A.EDSMT()
app.updates.check = lambda *args, **kwargs: None
settled(app, 4)
said, sounds, alarms = [], [], []
real_say = app.say
app.say = lambda text, colour=None: (said.append(text), real_say(text, colour))[1]
app.sound_alarm = lambda: sounds.append(1)
app.speak = lambda line, *args, **kwargs: sounds.append(line)
real_alarm = app.overlay.alarm
app.overlay.alarm = lambda *args, **kwargs: (alarms.append(args), True)[1]


def warned():
    return [t for t in said if t.startswith(("TOO FAR", "LAST WARNING"))]


def button():
    settled(app, 2)
    b = getattr(app, "rig_gone_button", None)
    return b.cget("text") if b is not None and b.winfo_manager() else ""


def quiet():
    del said[:], sounds[:], alarms[:]


at(0)
check("the Rhino is read from the synthetic journal", app.game.in_rhino and app._rhino_now() == "11")
app.drop_rigs(1)
at(200)
app.drop_rigs(2)
check("two rigs down, near them: no button", len(app._rigs_here()) == 2 and button() == "", button())

windows = len([w for w in app.winfo_children() if w.winfo_class() == "Toplevel"])
quiet()
at(3600)
check("the report: past the distance the rig warns, destroyed or not",
      len(warned()) == 1 and "RIG 1" in warned()[0], warned())
check("one button beside the warning names that rig", button() == "Rig 1 gone", button())
check("no window opened for it",
      len([w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]) == windows)

quiet()
if hasattr(app, "rig_gone_button"):
    app.rig_gone_button.invoke()
check("one press: rig 1 is off the map, rig 2 is not",
      [app.rig_label(r) for r in app._rigs_here()] == ["2"], app._rigs_here())
check("it says so, and never says to board",
      any("Rig 1 taken off the map" in t for t in said) and not any("oard" in t for t in said), said)
check("it is on disk at once", [r["n"] for r in (A.load_rigs() or {}).get("rigs", [])] == [2], A.load_rigs())
check("it is not counted as picked up: no load kept", not getattr(app, "_rig_loads", None))

quiet()
for _ in range(3):
    at(3600)
check("the next ticks at the same place: rig 2 is inside its distance, nothing warns",
      not warned() and not sounds and button() == "", (said, sounds))
for metres in (100, 3650, 100, 3650):
    at(metres)
check("driving out again: nothing about rig 1", not warned() and not sounds, (said, sounds))
at(4300)
check("rig 2 past the limit is a warning of its own", len(warned()) == 1 and "RIG 2" in warned()[0]
      and button() == "Rig 2 gone", (warned(), button()))
at(100)
check("back beside it the button goes", button() == "", button())

quiet()
at(5050)
check("at the last warning the words over the game name the key that clears it",
      alarms and len(alarms[-1]) == 3 and app.key("rig2up") in alarms[-1][2], alarms)
app.rig_up(2)
quiet()
for metres in (5050, 100, 5050):
    at(metres)
check("cleared with that key: nothing warns again", not warned() and not alarms and not sounds,
      (said, alarms, sounds))
check("nothing marked down any more, and the button is safe to press",
      not app._rigs_here() and (not hasattr(app, "rig_gone") or app.rig_gone("2") is False))

# The second Rhino's rigs are on the second Rhino's keys.
emit(launch(22, 55))
at(0)
app.drop_rigs(3, "B")
check("Rhino B's rig 3 is down", app._rhino_now() == "22" and [r["n"] for r in app._rigs_here()] == [3],
      (app._rhino_now(), app._rigs_here()))
quiet()
at(3600)
second, first = app.key("rigB3up"), app.key("rig3up")
check("its warning names Rhino B's key, not Rhino A's",
      warned() and second in warned()[0] and (first in second or first not in warned()[0]),
      (warned(), first, second))
app.rig_up(3, "B")
check("and that key clears it", not app._rigs_here())
at(0)
app.drop_rigs(4, "B")
at(3600)
if hasattr(app, "rig_gone_button"):
    app.rig_gone_button.invoke()
quiet()
at(3600)
check("the last rig cleared with the button: no rigs, no warning, nothing left on disk",
      not app._rigs_here() and not warned() and button() == "" and not (A.load_rigs() or {}).get("rigs"),
      (app._rigs_here(), warned(), A.load_rigs()))

# The triangle itself: three lines that keep clear of each other and the box.
app.overlay.alarm = real_alarm
try:
    up = app.overlay.alarm("RIG B6  4.90 km", "LOST AT 5.00 km - TURN BACK > 270",
                           "Already destroyed? Shift+Ctrl+Alt+9 clears it")
except TypeError:
    up = False
settled(app, 2)
canvas = app.overlay._alarm_canvas
boxes = sorted((canvas.bbox(i) for i in canvas.find_all() if canvas.type(i) == "text"),
               key=lambda b: b[1])[1:] if canvas is not None else []
check("the last warning's three lines fit in its box, none on another",
      up and len(boxes) == 3 and all(a[3] <= b[1] for a, b in zip(boxes, boxes[1:]))
      and all(b[0] > 10 and b[2] < 550 and b[3] <= 421 for b in boxes), boxes)
app.overlay.end_alarm()
app.destroy()
finish()
