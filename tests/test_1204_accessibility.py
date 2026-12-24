"""1.204: the Accessibility tab, and one text size for every tab and window.

Everything that makes EDSMT easier to see, hear or follow is on one tab of
Settings and nowhere else. A text size saved there is worn at once by the
buttons, tables, strips, notes and menus; what no longer fits scrolls.

    python tests/test_1204_accessibility.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-accessibility-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as _exc:
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % _exc)
    raise SystemExit(0)

import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
import textsize as TX   # noqa: E402
import edsmt as A       # noqa: E402
A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "tour_done": True, "journal_dir": JOURNALS, "overlay_enabled": False}, _f)
app = A.EDSMT()
app.geometry("1600x1000+0+0")
app.updates.check = lambda *args, **kwargs: None


def settle_until(ready, most=8.0):
    end = time.monotonic() + most
    while time.monotonic() < end:
        app.update_idletasks()
        app.update()
        try:
            if ready():
                return True
        except Exception:
            pass
        time.sleep(0.02)
    return False


def saved():
    with open(A.SETTINGS_FILE, encoding="utf-8") as handle:
        return json.load(handle)


settle_until(lambda: app.winfo_width() == 1600)

print("\n-- the figures above the map --")
band = app.map_band
laid = [0]
turn = band._set_compact


def counted(on):
    laid[0] += 1
    turn(on)


band._set_compact = counted
settle_until(lambda: band.frame.winfo_ismapped() and band.rows)
# Every width a little apart: at none may the small and the full type take turns.
real = band.frame.winfo_width
band.frame.after_idle = lambda *_args: None      # one pass at a time
for width in range(400, 1500, 3):
    band.frame.winfo_width = lambda w=width: w
    laid[0] = 0
    for _ in range(6):
        band._pending = False
        band.relayout()
    if laid[0] > 2:
        break
check("the cards settle on one type at every width", laid[0] <= 2, (width, laid[0]))
if fails:
    sys.exit(1)     # it would never come back from the next update
band.frame.winfo_width = real
del band.frame.after_idle
band._pending = False
del band._set_compact
band.relayout()

print("\n-- one tab for all of it --")
win = app.open_settings("Accessibility")
settle_until(lambda: win.tabs.get() == "Accessibility")
check("Settings opens on it by name", win.tabs.get() == "Accessibility")
HERE_ONLY = ([TX.SETTING, "ui_spacing",
              "overlay_backdrop", "map_colour_by", "srv_marker_size"]
             + ["overlay_text_%s" % key for key in OV.PANEL_ORDER])
for key in HERE_ONLY:
    check("%s is on it" % key, key in win.choices
          and win.page_name(win.choices[key][0]) == "Accessibility")
sizes = [value for _name, value in win.choices[TX.SETTING][1]]
check("five sizes to pick from", sizes == [key for key, _n, _f in TX.SIZES], sizes)
check("Small to begin with", dict(win.choices[TX.SETTING][1])[
    win.choices[TX.SETTING][0].get()] == "small")
check("the all-boxes picker is not a setting of its own", "overlay_text_all" not in win.choices)

print("\n-- all seven boxes at once --")
label = "%d%%" % OV.TEXT_SIZES[-1]
win.all_boxes_picked(label)
check("every box takes the size", all(
    win.choices["overlay_text_%s" % key][0].get() == label for key in OV.PANEL_ORDER))
win.choices["overlay_text_%s" % OV.STRIP][0].set("%d%%" % OV.TEXT_SIZES[0])
win.show_all_boxes()
check("one set apart: the picker says they differ", win.all_boxes[0].get() == A.BOXES_DIFFER)

print("\n-- a size saved is worn at once --")
small = {"button": app.btn_help.winfo_height(), "tabs": app.tab_strip.winfo_height(),
         "strip": app.status_strip.winfo_height(),
         "words": A.measure_font(A.F_SMALL, app).measure("Bromellite 1.17 km"),
         "scale": A.text_scale()}
check("Small leaves everything at the size it was", small["scale"] == A.TEXT_SCALE["dpi"])
box, options = win.choices[TX.SETTING]
box.set(next(name for name, value in options if value == "large"))
win.save()
check("the button grows", settle_until(
    lambda: app.btn_help.winfo_height() >= small["button"] * 1.2),
    (small["button"], app.btn_help.winfo_height()))
check("the tab strip grows", settle_until(
    lambda: app.tab_strip.winfo_height() >= small["tabs"] * 1.2),
    (small["tabs"], app.tab_strip.winfo_height()))
check("the status strip grows", settle_until(
    lambda: app.status_strip.winfo_height() >= small["strip"] * 1.2),
    (small["strip"], app.status_strip.winfo_height()))
wide = A.measure_font(A.F_SMALL, app).measure("Bromellite 1.17 km")
check("the words of tables, notes and menus grow", 1.15 <= wide / small["words"] <= 1.45,
      (small["words"], wide))
check("it is kept", saved().get(TX.SETTING) == "large", saved().get(TX.SETTING))
check("the window itself stays the size it was", app.winfo_width() == 1600, app.winfo_width())

print("\n-- a window stops at the screen --")
app.apply_text_size("double")
pop = A.Popup(app)
pop.geometry("1500x1100")
settle_until(lambda: pop.winfo_width() > 200)
most = A.screen_room(pop)
check("no wider or taller than the screen has", pop.winfo_width() <= most[0]
      and pop.winfo_height() <= most[1], (pop.winfo_width(), pop.winfo_height(), most))
pop.destroy()

print("\n-- what no longer fits scrolls --")
app.pick_tab("find")
page = app.tool_area
check("Find scrolls at Double", settle_until(lambda: page.scrolls), (page.view, page.whole))
page.yview("moveto", "1.0")
check("to its foot and no further", page.top == page.whole - page.view, page.top)
page.yview("moveto", "0")
target = None
waiting = [page.tool]
while waiting:
    widget = waiting.pop()
    waiting.extend(widget.winfo_children())
    if widget.winfo_ismapped() and widget.winfo_height() < page.view:
        # Its foot, not its top: on a big screen little is out of sight.
        low = widget.winfo_rooty() - page.tool.winfo_rooty() + widget.winfo_height()
        if low > page.view and (target is None or low > target[0]):
            target = (low, widget)
check("something is out of sight", target is not None)
if target:
    class Moved:
        widget = target[1]
    page._focused(Moved)
    low = target[0]
    check("the keyboard moving to it brings it in", page.top > 0
          and page.top + page.view >= min(low, page.whole), (page.top, page.view, low))

print("\n-- Save is never out of reach --")
app.geometry("1600x700+0+0")
win = app.open_settings("Accessibility")


def foot_in_view():
    foot = [w for w in win.winfo_children() if w.winfo_manager() == "pack"
            and w.pack_info().get("side") == "bottom"]
    return foot and all(w.winfo_ismapped() and w.winfo_height() > 1
                        and w.winfo_rooty() + w.winfo_height()
                        <= app.winfo_rooty() + app.winfo_height() for w in foot)


check("Save and Close are in view at Double in a short window", settle_until(foot_in_view))
win.destroy()

print("\n-- the map's rail --")
check("short of room: the notes at its foot give way",
      settle_until(lambda: not app.rail_notes.winfo_manager()))
app.apply_text_size("small")
app.geometry("1600x1000+0+0")
check("room again: they are back", settle_until(lambda: app.rail_notes.winfo_manager() == "pack"))

print("\n-- a long message --")
LONG = "A long message about what has just been done. " * 40
app.say(LONG)
check("takes a few lines and ends in an ellipsis", settle_until(
    lambda: app.status.cget("text").endswith("\u2026")), app.status.cget("text")[-30:])
check("the whole of it is in the tip", app._status_note.text == LONG)
app.say("Saved.")
check("a short one is whole, with no tip", settle_until(
    lambda: app.status.cget("text") == "Saved." and not app._status_note.text),
    app.status.cget("text"))

print("\n-- spacing keeps step --")
app.settings["ui_spacing"] = "compact"
app.show_spacing()
check("saved in Settings, the shortcut bar's switch follows",
      app.spacing_switch.get() == A.UC.SPACING_NAMES["compact"], app.spacing_switch.get())

print("\n-- words that can be read --")


def every(widget):
    waiting = [widget]
    while waiting:
        one = waiting.pop()
        waiting.extend(one.winfo_children())
        yield one


def shade(colour):
    """#rrggbb of a colour the toolkit holds, or "" for a see-through one."""
    if isinstance(colour, (list, tuple)):
        colour = colour[1]
    if not colour or colour == "transparent":
        return ""
    return "#%02x%02x%02x" % tuple(part // 256 for part in app.winfo_rgb(colour))


def unreadable(root):
    """The filled buttons and labels whose words are under 4.5 to 1, as they
    are or with the mouse over them."""
    out = []
    for one in every(root):
        if not isinstance(one, (A.ctk.CTkButton, A.ctk.CTkLabel)) or not one.cget("text"):
            continue
        if one.cget("state") == "disabled":
            continue
        grounds = [shade(one.cget("fg_color"))]
        if isinstance(one, A.ctk.CTkButton) and one.cget("hover"):
            grounds.append(shade(one.cget("hover_color")))
        words = shade(one.cget("text_color"))
        # A quiet button's own dim words are lit by nothing: not looked at here.
        if words == shade(A.DIM):
            continue
        out += [(one.cget("text"), words, ground) for ground in grounds
                if ground and TX.contrast(words, ground) < 4.5]
    return out


added = A.ctk.CTkSegmentedButton(app, values=["one", "two"], selected_color=A.ORANGE,
                                 unselected_color=A.STEEL, text_color=A.TEXT)
added.set("two")
check("a switch added later has dark words where it is lit", added._buttons_dict[
    "two"].cget("text_color") == A.VOID and added._buttons_dict["one"].cget("text_color") == A.TEXT)
added.set("one")
check("and they follow what is lit", added._buttons_dict["one"].cget(
    "text_color") == A.VOID and added._buttons_dict["two"].cget("text_color") == A.TEXT)
added.configure(values=["one", "three"])
added.set("three")
check("also with new choices", added._buttons_dict["three"].cget("text_color") == A.VOID)
added.destroy()

seen = 0
for tab in ("map", "find", "sites", "land", "earnings", "powerplay", "leaderboard", "settings"):
    app.open_settings() if tab == "settings" else app.pick_tab(tab)
    settle_until(lambda: app.active_tab == tab)
    for one in list(every(app)):
        if isinstance(one, A.ctk.CTkSegmentedButton) and one.winfo_exists():
            was = one.get()
            for value in list(one._buttons_dict):
                seen += 1
                one.set(value)
                if one._buttons_dict[value].cget("text_color") != A.VOID:
                    fails.append("%s: %s" % (tab, value))
                    print("  FAIL  %s: %s is lit with pale words" % (tab, value))
            if was in one._buttons_dict:
                one.set(was)
    bad = unreadable(app)
    check("%s: every filled button can be read, also under the mouse" % tab, not bad, bad[:6])
check("the switches were there to look at", seen >= 25, seen)
check("a tick on a lit box is dark", all(
    shade(one.cget("checkmark_color")) == shade(A.VOID)
    for one in every(app) if isinstance(one, A.ctk.CTkCheckBox)))
for name, palette in OV.PALETTES.items():
    pairs = [("VOID", "ORANGE"), ("VOID", "AMBER"), ("VOID", "RED"), ("TEXT", "WARN"),
             ("TEXT", "DANGER"), ("TEXT", "RULE"), ("AMBER", "RULE"), ("AMBER", "STEEL")]
    low = [pair for pair in pairs if TX.contrast(palette[pair[0]], palette[pair[1]]) < 4.5]
    check("%s: the words on every kind of button" % name, not low, low)
for name, palette in OV.PALETTES.items():
    faint = A.readable_faint(palette)
    check("%s: the faintest words" % name, min(
        TX.contrast(faint, palette["PANEL"]), TX.contrast(faint, palette["VOID"])) >= 4.5)

app.destroy()
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
