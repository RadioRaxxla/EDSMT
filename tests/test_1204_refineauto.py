"""1.204 (row 453): "Mark the refine spot without asking". Off as standard;
on, a tonne refined with nothing marked there marks the deposit by the same
rules as the prompt's button.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_refineauto.py
"""
import faulthandler
import json
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-refineauto-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


import socket  # noqa: E402


def _offline(*a, **k):
    raise OSError("offline")


# Nothing here may reach the network.
socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = _offline
import edsmt as A  # noqa: E402
import sitebook as SBK  # noqa: E402

J = os.path.join(TMP, "journals")
os.makedirs(J, exist_ok=True)
os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "tour_done": True, "journal_dir": J}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.speak = lambda *a, **k: True

check("off as standard", A.DEFAULT_SETTINGS.get("refine_auto_mark") is False)
check("it has a tip", "refine_auto_mark" in A.SETTING_TIPS)

R = 1200000.0


def game(**over):
    """The app's own journal reader, given a Rhino on a made-up body."""
    w = app.watcher
    values = {"system": "Made Up 1", "body": "Made Up 1 a", "lat": 10.0, "lon": 20.0,
              "heading": 0.0, "radius_m": R, "in_srv": True, "in_ship": False,
              "on_foot": False, "vehicle_id": 7, "detected_type": ""}
    values.update(over)
    for name, value in values.items():
        setattr(w, name, value)
    w.vehicle_kinds[7] = "rhino"
    return w


lines, shared = [], []
real_say = app.say
app.say = lambda text, *a, **k: lines.append(text) or real_say(text, *a, **k)
app.here = lambda: (app.game.system, app.game.body)
app.share = lambda record, *a, **k: shared.append(record)
app.post_discord_find = app.twitch_find = lambda *a, **k: None


def refine(commodity, lat=10.0, lon=20.0, stand=None):
    app.game = game(lat=(stand or (lat, lon))[0], lon=(stand or (lat, lon))[1])
    app._refine_spots = []
    app.clear_refine_prompt()
    lines[:] = []
    return app.refine_check({"event": "Refined", "commodity": commodity, "lat": lat,
                             "lon": lon, "radius_m": R, "in_srv": True,
                             "system": "Made Up 1", "body": "Made Up 1 a"})


def fill():
    for name, value in (("rigs", "3"), ("amount", "High"), ("density", "6")):
        app.fields[name].set(value)


def held():
    return app.store.at("Made Up 1", "Made Up 1 a")


def button_up():
    return app.refine_button.winfo_manager() == "pack"


fill()
refine("Painite")
check("switched off: it asks, and marks nothing", not held() and button_up()
      and "mark it?" in " ".join(lines), lines)

app.settings["refine_auto_mark"] = True
fill()
refine("Painite")
check("switched on: marked by itself", len(held()) == 1 and held()[0]["commodity"] == "Painite",
      (held(), lines))
check("the status line says so", "by itself" in (lines[-1] if lines else ""), lines)
check("no button left to press", not button_up() and app._refine_prompt is None)
check("shared as a find marked by hand is", len(shared) == 1, shared)

lines[:] = []
fill()
refine("Painite")
check("already marked there: nothing added", len(held()) == 1, held())

app.clear_deposit_boxes()
refine("Monazite", lat=11.0)
check("boxes empty: the usual refusal, nothing marked",
      len(held()) == 1 and "fill in" in " ".join(lines), lines)
check("and the button stays for when they are filled", button_up() and app._refine_prompt)
fill()
app.mark_refined_here()
check("the button then marks it", len(held()) == 2, (held(), lines))

fill()
refine("Gold", lat=12.0, stand=(12.01, 20.0))       # driven off before it was seen
check("moved on since the tonne: asked, not marked", len(held()) == 2 and button_up(), lines)

# Another commander's find of it on this spot: the usual second-press check.
app.shared_finds_on = lambda system, body: [
    {"id": "shared-1", "system": system, "body": body, "commodity": "Osmium", "cmdr": "Made Up Two",
     "lat": 13.0, "lon": 20.0}]
fill()
refine("Osmium", lat=13.0)
check("on the map from another commander: not marked by itself", len(held()) == 2
      and "community map" in " ".join(lines), lines)

try:
    app.destroy()
except Exception:
    pass
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
