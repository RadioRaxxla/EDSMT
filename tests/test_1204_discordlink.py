"""1.204: linking a Discord to EDSMT, from the box in Settings to the answer.

The box is there when the community map says it answers in Discord, comes by
itself when that changes while EDSMT is open, and goes when it no longer does.
A code stays in the box until it has linked, so "try again" can be done, and
the answer is shown in Settings, where the code was typed.

    python tests/test_1204_discordlink.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-discordlink-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ.setdefault("EDSMT_BACKUP_DIR", os.path.join(TMP, "backups"))
os.environ.setdefault("EDSMT_DOCUMENTS_DIR", os.path.join(TMP, "documents"))

sys.path.insert(0, HERE)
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

import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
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
settled(app, 4)

asked, codes = [], []
app.community.ask_health = lambda: asked.append(1) or True
app.community.link_discord = lambda cmdr, code: codes.append((cmdr, code)) or True
app.board_cmdr = lambda: "Jay"
CODE = "PWP4-ZQMA"


def health(*features):
    app.take_health(True, json.dumps({"ok": True, "features": list(features)}))
    settled(app, 2)


def boxed(window):
    return getattr(window, "discord_code", None) is not None and window.discord_code.winfo_exists() \
        and bool(window.link_box.winfo_children())


def shown(window):
    return str(window.status.cget("text"))


print("-- the box --")
app.map_features, app._features_asked_at = None, None
settings = app.open_settings()
settled(app, 6)
check("opening Settings asks the map what it offers, once", len(asked) == 1, asked)
check("no box before it has answered", not boxed(settings))
health("badges")
check("none on a map that does not answer in Discord", not boxed(settings))
app.open_settings()
check("Settings again soon after does not ask again", len(asked) == 1, asked)
app._features_asked_at -= 601
app.open_settings()
check("ten minutes on it does, though the map has answered before", len(asked) == 2, asked)
health("badges", "discord_link")
check("the box comes by itself when the map now answers in Discord", boxed(settings))
health("badges", "discord_link")
check("and stays one, however often the map says so", len(settings.link_box.winfo_children()) == 2,
      settings.link_box.winfo_children())
health("badges")
check("and goes when the map no longer does", not boxed(settings))
health("discord_link")
check("and comes back", boxed(settings))

print("-- a code --")
settings.discord_code.insert(0, "PWP4")
settings.link_discord_now()
check("one that cannot be right is not sent, and stays to be put right",
      not codes and settings.discord_code.get() == "PWP4", (codes, settings.discord_code.get()))
settings.discord_code.delete(0, "end")
settings.discord_code.insert(0, CODE)
settings.link_discord_now()
settings.link_discord_now()
check("one that can is sent once, though Link is pressed twice", codes == [("Jay", "PWP4ZQMA")], codes)
app.take_discord_link(False, "could not reach the map")
settled(app, 2)
check("no connection: Settings says so", "try again" in shown(settings), shown(settings))
check("and the code is still there to try again with", settings.discord_code.get() == CODE,
      settings.discord_code.get())
settings.link_discord_now()
check("which sends it again", len(codes) == 2, codes)
app.take_discord_link(False, "the map refused it (HTTP 429): Too many.")
check("too many tries is told as that", "in an hour" in shown(settings), shown(settings))
settings.link_discord_now()
app.take_discord_link(False, "the map refused it (HTTP 404): That code is wrong or has run out.")
check("a wrong code is told as that, and can be put right",
      "wrong or has run out" in shown(settings) and settings.discord_code.get() == CODE, shown(settings))
settings.link_discord_now()
app.take_discord_link(True, '{"ok": true}')
check("linked: Settings says so and the box is empty",
      "count as yours" in shown(settings) and settings.discord_code.get() == "",
      (shown(settings), settings.discord_code.get()))

print("-- nothing sent --")
app.board_cmdr = lambda: ""
settings.discord_code.insert(0, CODE)
before = len(codes)
settings.link_discord_now()
check("no commander name yet: Settings says why and the code stays",
      len(codes) == before and "commander name" in shown(settings) and settings.discord_code.get() == CODE,
      shown(settings))
app.board_cmdr = lambda: "Jay"
app.community.link_discord = lambda cmdr, code: False
settings.link_discord_now()
check("the map off: the same", "map is off" in shown(settings) and settings.discord_code.get() == CODE,
      shown(settings))
app.community.link_discord = lambda cmdr, code: codes.append((cmdr, code)) or True
settings.link_discord_now()
check("and neither stops the next try", len(codes) == before + 1, codes)
settings.destroy()
settled(app, 3)
app.take_discord_link(True, "{}")
check("an answer after Settings has closed is no trouble", "count as yours" in str(app._last_said[0]))

try:
    app.destroy()
except Exception:
    pass
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
