"""1.204 (row 819): the ring round each rig, measured where it is drawn.

A report said the 78 m rings were not drawn when rigs were set. This draws
the real map and the real scope at several window sizes, zooms and text
sizes, and with the map turned, and measures each ring's radius in pixels
against the map's own scale. A wide view draws the rings correctly and too
small to see: then the map and the scope say to zoom in, and only then.
"""
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
TMP = tempfile.mkdtemp(prefix="edsmt-1204-")
os.environ["LOCALAPPDATA"] = TMP
os.environ["HOME"] = TMP

import tkinter as tk  # noqa: E402

import planview as PV  # noqa: E402
import rigplan as RP  # noqa: E402

FAILURES = []
NOTE = "ZOOM IN TO SEE THE RIG RINGS"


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


radar = RP.radar((0.0, 0.0), [(-60.0, 0.0), (60.0, 20.0)], 78.0, down=2)
words = getattr(RP, "rings_note", lambda *_a: None)
check("rings no bigger than the rig's square: the note", words(radar, 6.0, 6.0) == NOTE)
check("rings well outside it: nothing", words(radar, 30.0, 6.0) == "")
check("every rig down, no next rig to space: nothing",
      words(dict(radar, state="full"), 1.0, 6.0) == "")
check("no rigs: nothing", words(None, 1.0, 6.0) == "")

try:
    tk.Tk().destroy()
except tk.TclError:
    print("SKIP the drawn half: no display")
    finish()

import overlay as OV  # noqa: E402

OV.foreground_is_game = lambda: None
import customtkinter as ctk  # noqa: E402
import edsmt as A  # noqa: E402
from waitlib import settled  # noqa: E402

os.makedirs(A.DATA_DIR, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": TMP, "overlay_enabled": False,
               "overlay_show_deposit": False}, handle)
app = A.EDSMT()
app.updates.check = lambda *args, **kwargs: None
settled(app, 4)

PREFS = {"radar": True, "trail": False, "lines": False, "golden": False, "prices": {}}


def row(ident, east, north):
    away, bearing = PV.to_polar(east, north)
    return {"deposit": {"id": ident, "commodity": "Platinum", "rigs": "3", "amount": "High",
                        "location": "1", "lat": "0", "lon": "0"},
            "range_m": away, "bearing": bearing, "commodity": "Platinum"}


def rows(spread):
    return [row("a", 0, 30)] + ([row("b", spread, 0)] if spread else [])


def rigs():
    spots = [(-60.0, 0.0), (60.0, 20.0)]
    return {"rigs": [{"n": k + 1, "label": str(k + 1), "east": e, "north": n, "watched": True,
                      "commodity": "Platinum", "range_m": math.hypot(e, n),
                      "bearing": PV.to_polar(e, n)[1]} for k, (e, n) in enumerate(spots)],
            "limit_m": 3500.0, "radar": radar, "count": 2, "n": 1, "label": "1",
            "range_m": 63.0, "bearing": 0.0, "far": False, "final": False, "offset": 0.0}


def note_on(canvas):
    return [canvas.itemcget(i, "text") for i in canvas.find_withtag("ringnote")]


# -- the map ------------------------------------------------------------------
drawn, wrong, notes = 0, [], []
for scaling in (1.0, 1.5, 2.0):
    ctk.set_widget_scaling(scaling)
    settled(app, 2)
    for wide, tall in ((400, 300), (900, 700), (1600, 1000)):
        plan = A.PlanView(app)
        plan.place(x=0, y=0)
        plan.configure(width=wide, height=tall)
        settled(app, 2)
        plan.map_prefs = PREFS
        for turned in (False, True):
            plan.heading_up = turned
            for spread in (0, 1000, 3000, 8000):
                for extent in (None, 50, 100, 1000):
                    plan._extent = extent
                    plan.show(rows(spread), heading=40.0, caption="x", signal="1",
                              survey=None, rigs=rigs())
                    view = plan.last_viewport
                    where = (scaling, wide, tall, turned, spread, extent)
                    bands = plan.find_withtag("rigband")
                    if len(bands) != 6:
                        wrong.append((where, "bands", len(bands)))
                        continue
                    for k, item in enumerate(bands):
                        x0, y0, x1, y1 = plan.coords(item)
                        cx, cy = view.to_canvas(*[(-60.0, 0.0), (60.0, 20.0)][k // 3])
                        want = (76.0, 78.0, 80.0)[k % 3] * view.scale
                        drawn += 1
                        if abs((x1 - x0) / 2.0 - want) > 0.05 or abs((y1 - y0) / 2.0 - want) > 0.05 \
                                or abs((x0 + x1) / 2.0 - cx) > 0.05 or abs((y0 + y1) / 2.0 - cy) > 0.05:
                            wrong.append((where, (x1 - x0) / 2.0, want))
                    small = 78.0 * view.scale < A.grown(6) + 3.0
                    if bool(note_on(plan)) != small:
                        notes.append((where, small, note_on(plan)))
        plan.guidance = {"ship": {"text": "SHIP: 1.45 km, bearing 090", "bearing": 90.0,
                                  "range_m": 1450.0}}
        plan._extent = None
        plan.show(rows(8000), heading=40.0, caption="x", signal="1", survey=None, rigs=rigs())
        ship = [i for i in plan.find_withtag("wptext") if plan.type(i) == "text"]
        note = plan.find_withtag("ringnote")
        if not (ship and note and plan.bbox(ship[0])[1] >= plan.bbox(note[0])[3]):
            notes.append((scaling, wide, tall, "with the way to the ship", len(ship), len(note)))
        plan.destroy()
ctk.set_widget_scaling(1.0)
settled(app, 2)
check("the map: every ring is drawn, on its rig, at 76, 78 and 80 m of the map's scale (%d rings)" % drawn,
      drawn > 1000 and not wrong, wrong[:4])
check("the map says to zoom in exactly when a ring is lost under its rig's square", not notes, notes[:4])

# -- the scope ----------------------------------------------------------------
over = OV.Overlay(app, tk, {"overlay_show_radar": True, "overlay_show_strip": False,
                            "overlay_show_targets": False, "overlay_show_status": False})
over.show()
settled(app, 3)
views = []
real = over._map_marks


def spy(viewport, plan, origin):
    views.append((viewport, origin))
    return real(viewport, plan, origin)


over._map_marks = spy
over.map_prefs = PREFS
wrong, notes, drawn = [], [], 0
for spread in (0, 300, 1000, 2000, 3000, 8000):
    for zoom in (1, 2, 4):
        over.set_zoom(zoom)
        del views[:]
        over.draw(rows(spread), 10.0, body="Ega 1", location="1", survey=None, rigs=rigs())
        canvas = over.panels[OV.RADAR].canvas
        view, origin = views[-1]
        bands = canvas.find_withtag("rigband")
        if not bands:
            wrong.append((spread, zoom, "none drawn"))
        for item in bands:
            points = canvas.coords(item)
            # Which rig it is round is told by the fit: every point of it is
            # one distance from that rig, 76 to 80 m. The rim cuts chords.
            fits = []
            for east, north in ((-60.0, 0.0), (60.0, 20.0)):
                cx, cy = view.to_canvas(east - origin[0], north - origin[1])
                away = [math.hypot(x - cx, y - cy) / view.scale
                        for x, y in zip(points[0::2], points[1::2])]
                fits.append(75.5 <= min(away) and max(away) <= 80.5)
            drawn += 1
            if not any(fits):
                wrong.append((spread, zoom, points[:4]))
        small = 78.0 * view.scale < 5 + 3.0
        said = note_on(canvas)
        if bool(said) != small:
            notes.append((spread, zoom, small, said))
        for item in canvas.find_withtag("ringnote"):
            box = canvas.bbox(item)
            if box[0] < 0 or box[2] > canvas.winfo_width():
                notes.append((spread, zoom, "runs off", box))
check("the scope: the rings are drawn at 76 to 80 m of its scale at every zoom (%d lines)" % drawn,
      drawn > 60 and not wrong, wrong[:4])
check("the scope says to zoom in exactly when a ring is lost under its rig's square, and it fits",
      not notes, notes[:4])
over.set_zoom(1)
over.draw(rows(0), 10.0, body="Ega 1", location="1", survey=None,
          rigs=dict(rigs(), radar=dict(radar, state="full")))
check("every rig down: the rings stay, the note does not come",
      over.panels[OV.RADAR].canvas.find_withtag("rigband")
      and not note_on(over.panels[OV.RADAR].canvas))
over.hide()
app.destroy()
finish()
