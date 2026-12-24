"""1.204: the Leaderboard says it is waiting once, in the headline.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_boardonce.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-boardonce-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as _exc:
    HAVE_DISPLAY = False
    print("  SKIP  the window needs a display (%s)" % _exc)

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
    reach = [True]
    app.community.leaderboard = lambda **kw: reach[0]

    def waiting(win):
        return [t for t in (win.headline.cget("text"), win.you.cget("text"), win.status.cget("text"))
                if "Asking the community map" in t]

    print("== the waiting line ==")
    win = A.LeaderboardWindow(app)
    app.update()
    check("said once on opening", len(waiting(win)) == 1, waiting(win))
    check("in the headline", win.headline.cget("text") == "Asking the community map...", win.headline.cget("text"))
    win.results(True, json.dumps({"season": "week", "rows": []}))
    answered = win.headline.cget("text")
    check("the answer takes its place", not waiting(win) and answered, answered)
    win.ask()
    check("asked again, said once", len(waiting(win)) == 1 and waiting(win)[0] == win.headline.cget("text"),
          waiting(win))
    win.results(False, "no route")
    check("no answer: the waiting line goes and the last board's words come back",
          not waiting(win) and win.headline.cget("text") == answered and "did not come" in win.status.cget("text"),
          (win.headline.cget("text"), win.status.cget("text")))
    buttons = {}

    def walk(widget):
        for child in widget.winfo_children():
            if child.winfo_class() == "Frame" and hasattr(child, "cget"):
                try:
                    buttons[child.cget("text")] = child
                except Exception:
                    pass
            walk(child)

    app.geometry("1600x900+0+0")
    for _ in range(12):
        app.update()
    walk(win)
    web, copy = buttons.get("On the web"), buttons.get("Copy all")
    check("On the web and Copy all have a gap between them",
          web is not None and copy is not None
          and copy.winfo_rootx() - (web.winfo_rootx() + web.winfo_width()) >= 8,
          (sorted(buttons), web and web.winfo_rootx() + web.winfo_width(), copy and copy.winfo_rootx()))
    win.destroy()
    reach[0] = False
    win = A.LeaderboardWindow(app)
    app.update()
    check("cannot be asked: nothing claims to be asking",
          not waiting(win) and "cannot be reached" in win.status.cget("text"),
          (win.headline.cget("text"), win.status.cget("text")))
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
