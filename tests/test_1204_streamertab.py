"""1.204: one Streamer tab in Settings holds every streaming setting -
streamer mode, the Twitch sign-in and its switches, the stream title, the
OBS pages with their addresses and the cards - and no other tab holds one.
A Streamer button in the top bar opens Settings on it. Moving a control
changed nothing about what it does: every key keeps its default and saves
as before.

    python tests/test_1204_streamertab.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-streamertab-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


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

import overlay as OV       # noqa: E402
OV.foreground_is_game = lambda: None
import streamout as SO     # noqa: E402
import twitchlink as TW    # noqa: E402
import edsmt as A          # noqa: E402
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


def pump(times=4):
    settled(app, times)


pump()

print("== the rule: what counts as a streamer setting ==")
for key in ("streamer_mode", "streamer_delay_min", "streamer_big_text", "twitch_status",
            "twitch_markers", "twitch_title", "twitch_title_pattern", "stream_enabled",
            "stream_port", "overlay_text_shadow", SO.card_key("Est. value")):
    check("%s is a streamer setting" % key, A.is_streamer_setting(key))
for key in ("overlay_enabled", "voice", "inara_key", "chat_tags", "chat_prefix",
            "hologram_when", "community_token", "", None):
    check("%r is not" % (key,), not A.is_streamer_setting(key))
check("every Twitch feature's switch counts",
      all(A.is_streamer_setting(f["setting"]) for f in TW.FEATURES.values()))

print("== the tab ==")
check("Streamer is one of Settings' tabs", "Streamer" in A.SETTINGS_TABS)
check("it sits after Sharing",
      A.SETTINGS_TABS.index("Streamer") == A.SETTINGS_TABS.index("Sharing") + 1, A.SETTINGS_TABS)
win = app.open_settings("Streamer")
pump(6)
check("Settings has a page for it", "Streamer" in win.pages)
check("a page per tab, none lost", list(win.pages) == list(A.SETTINGS_TABS))
check("asking for it by name turns to it", win.tabs.get() == "Streamer", win.tabs.get())

print("== every streamer control is on it, and on no other tab ==")
where = dict(win.where)
keys = list(win.toggles) + list(win.fields) + list(win.choices)
check("every control knows its tab", all(where.get(k) in A.SETTINGS_TABS for k in keys),
      [k for k in keys if where.get(k) not in A.SETTINGS_TABS])
strays = sorted(k for k in keys if A.is_streamer_setting(k) and where.get(k) != "Streamer")
check("no streamer setting is on another tab", not strays, strays)
guests = sorted(k for k in keys if where.get(k) == "Streamer" and not A.is_streamer_setting(k))
check("nothing else is on the Streamer tab", not guests, guests)
expected = (["streamer_mode", "streamer_delay_min", "streamer_big_text", "twitch_status",
             "twitch_title_pattern", "stream_enabled", "stream_port", "overlay_text_shadow"]
            + [f["setting"] for f in TW.FEATURES.values()]
            + [SO.card_key(name) for name in A.MAP_CARDS])
missing = sorted(k for k in expected if where.get(k) != "Streamer")
check("streamer mode, Twitch, the title, the OBS page and the cards are all there",
      not missing, missing)
check("the OBS addresses are there: overlay, viewer, cards, hologram and each layout",
      set(win.stream_copy) >= {"/overlay", "/viewer", "/cards", "/hologram"}
      | {row[0] for row in SO.LAYOUTS}
      and all(win.page_name(b) == "Streamer" for b in win.stream_copy.values()),
      {p: win.page_name(b) for p, b in win.stream_copy.items()})
check("the in-game chat commands stay with the keys", where.get("chat_tags") == "Keys",
      where.get("chat_tags"))


def labels(widget):
    out = []
    for child in widget.winfo_children():
        try:
            out.append(str(child.cget("text")))
        except Exception:
            pass
        out.extend(labels(child))
    return out


said = labels(win.pages["Streamer"])
for title in ("STREAMER MODE", "TWITCH · BETA", "STREAMING · BETA"):
    check("the %s section is on it" % title, any(t.upper() == title for t in said))
for button in ("Sign in to Twitch", "Sign out", "Set stream title now"):
    check("the %s button is on it" % button, button in said)
for name in ("Sharing", "Overlay"):
    there = [t.upper() for t in labels(win.pages[name])]
    check("%s no longer has those sections" % name,
          not {"STREAMER MODE", "TWITCH", "STREAMING", "TWITCH · BETA", "STREAMING · BETA"} & set(there))

print("== no line of words runs off the edge ==")


def clipped(window, page):
    """The words on a page that are wider than the room they are shown in."""
    out = []
    edge = page.winfo_rootx() + page.winfo_width()

    def look(widget):
        for child in widget.winfo_children():
            if isinstance(child, A.ctk.CTkLabel) and str(child.cget("text")).strip() \
                    and child.winfo_ismapped():
                inner = child._label
                if (inner.winfo_reqwidth() > inner.winfo_width() + 1
                        or child.winfo_rootx() + child.winfo_width() > edge + 1):
                    out.append(str(child.cget("text"))[:50])
            look(child)
    look(page)
    return out


def resize(narrow):
    """Settings at its narrowest and at a roomy width, whether it is a tab
    of the main window or a window of its own."""
    if getattr(win, "docked", False):
        app.geometry("%dx900+0+0" % (A.RAIL_WIDTH + A.SCROLLBAR_W + 420 if narrow else 1600))
    else:
        win.geometry("640x700" if narrow else "1100x800")
    pump(12)


for narrow in (True, False):
    size = "its narrowest" if narrow else "a roomy width"
    resize(narrow)
    win.tabs.set("Streamer")
    pump(12)
    cut = clipped(win, win.pages["Streamer"])
    check("at %s every line on the Streamer tab is shown whole" % size, not cut, cut)
note = next(c for c in win.stream_preview["/strip"].master.winfo_children()
            if isinstance(c, A.ctk.CTkLabel))
# A font narrow enough for the whole note to fit on one line cuts nothing.
resize(True)
check("a layout's note takes more than one line in a narrow Settings rather than be cut",
      note.winfo_reqheight() > 30 or note._label.winfo_reqwidth() <= note._label.winfo_width(),
      (note.winfo_reqheight(), note._label.winfo_reqwidth(), note._label.winfo_width()))
probe = A.ctk.CTkLabel(win.pages["Streamer"], text="a line far too long for the tab " * 40)
probe.pack(fill="x", padx=14)
pump(8)
check("the check itself catches a cut line", bool(clipped(win, win.pages["Streamer"])))
probe.destroy()
pump(8)
check("and none is left once it has gone", not clipped(win, win.pages["Streamer"]))

print("== nothing about a setting changed ==")
defaults = A.DEFAULT_SETTINGS
check("streamer mode is still off until switched on", defaults["streamer_mode"] is False)
check("the OBS page is still off until switched on", defaults["stream_enabled"] is False)
check("every Twitch feature is still off until switched on",
      all(defaults[f["setting"]] is False for f in TW.FEATURES.values()))
check("the switches show what is saved", win.toggles["streamer_mode"].get() is False
      and win.toggles["stream_enabled"].get() is False)
win.toggles["streamer_mode"].set(True)
win.fields["stream_port"].delete(0, "end")
win.fields["stream_port"].insert(0, "8799")
win.save()
pump(4)
check("Save keeps a switch made on the Streamer tab", app.settings.get("streamer_mode") is True)
check("and a box typed on it", SO.parse_port(app.settings.get("stream_port")) == 8799,
      app.settings.get("stream_port"))

print("== the Streamer button ==")
button = app.btn_streamer
check("the top bar has a Streamer button", button.winfo_exists() and button.cget("text") == "Streamer")
check("beside Settings", button.master is app.tour_settings.master)
try:
    win.destroy()
except Exception:
    pass
pump(3)
button.invoke()
pump(6)
opened = app.settings_window
check("pressing it opens Settings", opened is not None and opened.winfo_exists())
check("on the Streamer tab", opened.tabs.get() == "Streamer", opened.tabs.get())
opened.tabs.set("Audio")
button.invoke()
pump(4)
check("pressing it again turns back to it, in the same Settings",
      app.settings_window is opened and opened.tabs.get() == "Streamer")
check("it says what it is for", "stream" in str(A.TIPS.get("streamer", "")).lower())

print("== said where it should be ==")
with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as handle:
    log = handle.read()
check("the changelog tells streamers where to look", "Streamer tab" in log)

try:
    app.destroy()
except Exception:
    pass
print("\nFAILURES: %d" % len(fails))
raise SystemExit(1 if fails else 0)
