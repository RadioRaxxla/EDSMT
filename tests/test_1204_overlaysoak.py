"""1.204: the overlay's boxes stay up through round after round of rigs.

A long session is the same few steps over and over: drive to a spot with the
scanner running, put the rigs down, wait, pick them up, drive on. Every box
of the overlay is drawn again at each step. This runs many such rounds
through the real window and the real overlay, fed by a made-up journal, and
after every round it checks that each box is still there, still on the
screen and still drawn, that nothing of the rigs is left on it once they are
up, and that nothing piles up from one round to the next: shapes on a box,
windows, timers, pictures or fonts. The centre line is run too, and then one
failed draw, a failed follow-up and a screen that changes size are forced.

The swept ground is a record of where the Rhino has been, so it grows with
the distance driven: the map draws one disc for each recorded point, and the
rest of the map must stay as it was.

It needs a display (xvfb will do).

    python tests/test_1204_overlaysoak.py
"""
import faulthandler
import json
import os
import sys
import tempfile

faulthandler.dump_traceback_later(900, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-soak-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import survey as SV      # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


ROUNDS = 40
RIGS = 6
R = 2_100_000.0
HOME = (12.5, -45.5)
SYS, BODY = "Ega", "Ega 1"
IN_RHINO = (1 << 21) | (1 << 26)

try:
    import tkinter
    tkinter.Tk().destroy()
    DISPLAY = True
except Exception as _exc:                               # no display here
    print("  SKIP  the overlay needs a display (%s). Run it under xvfb-run." % _exc)
    DISPLAY = False


def soak():
    import tkinter.font as tkfont
    import urllib.request
    import edonline as ON

    def no_network(*args, **kwargs):
        raise OSError("no network in this test")
    ON.get_json = ON.post_json = no_network
    urllib.request.urlopen = no_network
    import overlay as OV

    class CanClickThrough(type(OV.PLATFORM)):           # so the centre line draws
        click_through = property(lambda self: True)
    OV.PLATFORM = CanClickThrough(windows=False)
    OV.foreground_is_game = lambda: None                # "cannot tell": the boxes stay up
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    journals = os.path.join(TMP, "journals")
    os.makedirs(journals, exist_ok=True)
    boxes = {"overlay_show_%s" % key: True for key in OV.PANEL_ORDER}
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump(dict(boxes, asked_to_share=True, welcome_seen_version=A.APP_VERSION,
                       tour_done=True, journal_dir=journals, overlay_enabled=False,
                       map_trail=True, rig_warn_sound=False, overlay_centre_line=True,
                       # The guide retires itself after a first full run; a
                       # commander who has done one and turned it back on keeps it.
                       guide_done=True), handle)
    app = A.EDSMT()
    app.geometry("1400x900+0+0")
    app.updates.check = lambda *args, **kwargs: None
    app.speak = lambda *args, **kwargs: None
    app.sound_alarm = lambda *args, **kwargs: None
    app.market_prices = lambda: {"Platinum": 250000, "Osmium": 180000}

    def pump(times=3):
        settled(app, times)

    journal = os.path.join(journals, "Journal.2026-09-09T100000.01.log")

    def emit(*events):
        with open(journal, "a", encoding="utf-8") as handle:
            for event in events:
                handle.write(json.dumps(event) + "\n")

    def status(lat, lon, heading=90):
        with open(os.path.join(journals, "Status.json"), "w", encoding="utf-8") as handle:
            json.dump({"timestamp": "2026-09-09T10:00:00Z", "event": "Status",
                       "Flags": IN_RHINO, "Latitude": lat, "Longitude": lon,
                       "Heading": heading, "BodyName": BODY, "PlanetRadius": R}, handle)

    def go(lat, lon, heading=90):
        """Stand at a place; the app reads it back and sweeps the ground."""
        status(lat, lon, heading)
        app.game = app.watcher.poll()
        app.track_survey(app.game)

    def drive(bearing, metres, step=25.0):
        """Drive there in steps, the scanner running all the way."""
        done = 0.0
        while done < metres:
            leg = min(step, metres - done)
            here = app.game
            go(*SV.destination(here.lat, here.lon, bearing, leg, R), heading=bearing)
            done += leg

    emit({"timestamp": "2026-09-09T09:59:00Z", "event": "Fileheader", "gameversion": "4.4.1.1",
          "part": 1},
         {"timestamp": "2026-09-09T09:59:01Z", "event": "Commander", "Name": "Jameson", "FID": "F1"},
         {"timestamp": "2026-09-09T09:59:30Z", "event": "ApproachBody", "StarSystem": SYS,
          "Body": BODY},
         {"timestamp": "2026-09-09T09:59:31Z", "event": "Scan", "BodyName": BODY, "Radius": R,
          "SurfaceTemperature": 214.5})
    status(*HOME)
    app.settings["rig_offset_m"] = 0
    app.game = app.watcher.poll()
    check("the made-up session is read: on the body, in the Rhino, with a position",
          app.game.body == BODY and app.game.has_position and app.game.in_srv)
    for bearing, metres, commodity, rigs in ((0, 300, "Platinum", "3"), (40, 420, "Platinum", "2"),
                                             (270, 500, "Osmium", "4"), (150, 650, "Aluminium", "6")):
        lat, lon = SV.destination(HOME[0], HOME[1], bearing, metres, R)
        app.store.add_deposit(system=SYS, body=BODY, location="1", commodity=commodity,
                              rigs=rigs, amount="High", lat=lat, lon=lon)
    app.settings.update(boxes, overlay_enabled=True, overlay_rhino_only=True)
    app.overlay.show()
    app.overlay.refresh_settings(app.settings)
    app.redraw()
    pump()
    overlay = app.overlay
    check("every box is up to begin with", sorted(overlay.panels) == sorted(OV.PANEL_ORDER),
          sorted(overlay.panels))

    def shapes():
        return {key: len(panel.canvas.find_all()) for key, panel in overlay.panels.items()}

    def tagged(canvas, *tags):
        return sum(len(canvas.find_withtag(tag)) for tag in tags)

    def box_fault():
        """What is wrong with the boxes right now, or ""."""
        if not overlay.showing:
            return "the overlay is not showing"
        for key in OV.PANEL_ORDER:
            panel = overlay.panels.get(key)
            if panel is None or panel.window is None or panel.canvas is None:
                return "%s has no window" % key
            if not panel.window.winfo_exists() or not panel.canvas.winfo_exists():
                return "%s is gone" % key
            if not panel.window.winfo_ismapped():
                return "%s is not on the screen" % key
            if panel.window.winfo_width() < 20 or panel.window.winfo_height() < 20:
                return "%s has no size" % key
            if key not in (OV.GUIDE, OV.CARD) and not panel.canvas.find_all():
                return "%s is empty" % key
        return ""

    def windows():
        return len([w for w in app.winfo_children() if w.winfo_class() == "Toplevel"])

    def timers():
        return len(app.tk.splitlist(app.tk.call("after", "info")))

    def pictures():
        return len(app.tk.splitlist(app.tk.call("image", "names")))

    def fonts():
        return len(tkfont.names(app))

    faults, left, counts, raised = [], [], [], []
    report = app.report_callback_exception

    def caught(*args):
        raised.append(args)
    app.report_callback_exception = caught
    down_seen = 0
    for round_no in range(1, ROUNDS + 1):
        try:
            # Out to the patch with the scanner running, a rig every 60 m.
            go(*HOME)
            drive(60, 200.0)
            for n in range(1, RIGS + 1):
                app.drop_rigs(n)
                app.redraw()
                app.overlay_fast()      # the app's own fast loop is already running
                drive(90, 60.0)
            app.tick()
            pump(1)
            scope = overlay.panels[OV.RADAR].canvas
            if len((app.rigs_at or {}).get("rigs") or []) == RIGS \
                    and tagged(scope, "rig", "rigring", "rigmark") > 0:
                down_seen += 1
            wrong = box_fault()
            if wrong:
                faults.append("round %d, rigs down: %s" % (round_no, wrong))
            # A lap of the patch while they fill, then back along the row.
            drive(180, 150.0)
            drive(270, 60.0 * RIGS)
            drive(0, 150.0)
            app.redraw(tick=True)
            for n in range(RIGS, 0, -1):
                app.rig_up(n)
                app.redraw()
                app.overlay_fast()
            go(*HOME)
            app.tick()
            app.redraw()
            pump(1)
        except Exception as exc:                        # a fault in a round is the finding
            faults.append("round %d raised %s: %s" % (round_no, type(exc).__name__, exc))
            break
        wrong = box_fault()
        if wrong:
            faults.append("round %d, rigs up: %s" % (round_no, wrong))
        if (app.rigs_at or {}).get("rigs"):
            left.append("round %d: the app still holds %d rigs"
                        % (round_no, len(app.rigs_at["rigs"])))
        for key, panel in overlay.panels.items():
            if tagged(panel.canvas, "rig", "rigring", "rigmark", "radar"):
                left.append("round %d: %s still draws a rig" % (round_no, key))
        if tagged(app.plan, "rig", "rigring", "rigmark", "radar"):
            left.append("round %d: the map still draws a rig" % round_no)
        swept = len(app.plan.find_withtag("swept"))
        if swept > len(app.cmap.points):
            left.append("round %d: %d swept discs for %d points"
                        % (round_no, swept, len(app.cmap.points)))
        if not overlay._line_up:
            faults.append("round %d: the centre line is down" % round_no)
        counts.append({"shapes": shapes(), "map": len(app.plan.find_all()) - swept,
                       "windows": windows(),
                       "timers": timers(), "pictures": pictures(), "fonts": fonts()})
    app.report_callback_exception = report

    check("%d rounds of %d rigs down, a lap, %d rigs up were run" % (ROUNDS, RIGS, RIGS),
          len(counts) == ROUNDS, (len(counts), faults[:3]))
    check("the rigs were on the scope every round they were down", down_seen == ROUNDS, down_seen)
    check("every box was there, on the screen and drawn after every step", not faults, faults[:5])
    check("nothing the app drew raised an error", not raised, raised[:2])
    check("with the rigs up nothing of them is left on a box or the map", not left, left[:5])
    if len(counts) >= 6:
        early, late = counts[2], counts[-1]
        grown = {key: (early["shapes"][key], late["shapes"].get(key))
                 for key in early["shapes"] if late["shapes"].get(key, 0) > early["shapes"][key] + 4}
        check("no box holds more shapes at the end than after round three", not grown, grown)
        check("nor does the map, apart from the swept ground",
              late["map"] <= early["map"] + 6, (early["map"], late["map"]))
        for what in ("windows", "timers", "pictures", "fonts"):
            check("no more %s at the end than after round three" % what,
                  late[what] <= early[what] + 2, (early[what], late[what]))
    same = [panel.window for panel in overlay.panels.values()]
    check("the boxes are the same seven windows", len(set(same)) == len(OV.PANEL_ORDER))

    # Out of the Rhino the boxes stand down; back in it they come back whole.
    for _ in range(5):
        overlay.hide()
        pump(1)
        overlay.show()
        overlay.refresh_settings(app.settings)
        app.redraw()
        pump(1)
    check("taken down and put up five times, every box is back", box_fault() == "", box_fault())

    # One box's draw fails once: the others are still drawn, and the next
    # draw puts the failed one back.
    real_draw_strip = overlay.draw_strip

    def broken(*args, **kwargs):
        overlay.draw_strip = real_draw_strip
        raise ValueError("a forced fault")
    for panel in overlay.panels.values():
        panel.canvas.delete("all")
    overlay.draw_strip = broken
    raised_here = ""
    try:
        app.redraw()
    except ValueError as exc:
        raised_here = str(exc)
    drawn = shapes()
    check("a failed draw is still reported", raised_here == "a forced fault", raised_here)
    check("and the boxes after it are still drawn",
          all(drawn[key] for key in (OV.RADAR, OV.TARGETS, OV.STATUS, OV.CARD)), drawn)
    app.redraw(tick=True)
    pump(1)
    check("the next draw puts the failed box back", shapes()[OV.STRIP] > 0 and box_fault() == "",
          (shapes(), box_fault()))

    # A follow-up in the tick raises: the tick must still come round.
    def ticks():
        found = 0
        for job in app.tk.splitlist(app.tk.call("after", "info")):
            script = str(app.tk.splitlist(app.tk.call("after", "info", job))[0])
            if script.endswith("tick") and not script.endswith("fast_tick"):
                found += 1
        return found

    def falls_over():
        raise ValueError("a forced follow-up fault")
    real_follow = app.follow_ledger
    app.follow_ledger = falls_over
    try:
        app.tick()
    except ValueError:
        pass
    app.follow_ledger = real_follow
    check("a tick that failed part way is still booked to come round", ticks() == 1, ticks())
    app.tick()
    check("and a good tick books just the one", ticks() == 1, ticks())

    # The screen shrinks under the boxes: they are put back on it.
    real_screen = overlay.screen
    overlay.follow_screen()
    overlay.screen = lambda win: (1280, 720)
    app.redraw()
    pump(2)
    off = [key for key, panel in overlay.panels.items()
           if panel.window.winfo_x() > 1280 - 100 or panel.window.winfo_y() > 720 - 30]
    check("on a smaller screen every box is moved back onto it", not off and box_fault() == "",
          (off, box_fault()))
    overlay.screen = real_screen
    app.redraw()
    try:
        app.overlay.hide()
        app.destroy()
    except Exception:
        pass


if DISPLAY:
    try:
        soak()
    except Exception as exc:
        import traceback
        traceback.print_exc(limit=8)
        check("the soak ran to the end", False, "%s: %s" % (type(exc).__name__, exc))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
