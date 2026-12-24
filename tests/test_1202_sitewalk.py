"""1.202: A site from landing to leaving.

A tester found the workflow confusing: some things happen by themselves and
others need a press, and nothing said which. sitewalk.py lists the steps of
one site, each with what EDSMT does by itself and what is pressed; Help and
the welcome window open it, and the guide carries the same words.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_sitewalk.py
"""
import faulthandler
import io
import json
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-walk1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import sitewalk as SW        # noqa: E402
import overlay as OV         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


print("== the steps ==")
check("the title", SW.TITLE == "A site from landing to leaving", SW.TITLE)
check("six to eight steps", 6 <= len(SW.STEPS) <= 8, len(SW.STEPS))
check("every step has a heading and both parts",
      all(s.heading.strip() and s.does.strip() and s.press.strip() for s in SW.STEPS))
heads = " | ".join(s.heading.lower() for s in SW.STEPS)
for word in ("landing", "marking", "rigs down", "while the rigs work", "picking rigs up",
             "still there", "depleted", "leaving"):
    check("a step covers " + word, word in heads, heads)
by = {s.heading: s for s in SW.STEPS}
pick = next(s for s in SW.STEPS if "picking" in s.heading.lower())
check("picking up needs a press, and the game records nothing when a rig is collected",
      "AltGr" in pick.press and "records nothing" in pick.does.lower()
      and "cannot see" in pick.does.lower(), (pick.does, pick.press))
down = next(s for s in SW.STEPS if "putting" in s.heading.lower())
check("a rig is counted by its key, RIG DOWN or - only if switched on - the fire button",
      "its key" in down.does and "RIG DOWN" in down.does and "fire button" in down.does
      and "if that is switched on" in down.does, down.does)
check("circles are drawn once a rig is counted", "Once a rig is counted" in down.does
      and "circles" in down.does, down.does)
walk = next(s for s in SW.STEPS if "while" in s.heading.lower())
check("too close, too far and COLLECT RIG are all there",
      all(w in walk.does for w in ("TOO CLOSE TO RIG", "TOO FAR FROM RIG", "COLLECT RIG")), walk.does)
upd = next(s for s in SW.STEPS if "still there" in s.heading.lower())
# 1.204: arriving stamps the deposit as seen and asks nothing.
check("UPDATE and DEPOSIT DEPLETED are always a press, and arriving asks nothing",
      "UPDATE" in upd.press and "DEPOSIT DEPLETED" in upd.press and "always a press" in upd.press
      and "asks nothing" in upd.does and "Settings has a switch" in upd.does, (upd.does, upd.press))
leave = next(s for s in SW.STEPS if "leaving" in s.heading.lower())
check("leaving the body clears the rigs by itself", "Clears the rigs" in leave.does
      and "by itself" in leave.does, leave.does)

print("== the keys named are the defaults ==")
check("rig keys are Alt+4 to Alt+9", OV.WORK_KEYS["hotkey_rig1"] == "ALT+4"
      and OV.WORK_KEYS["hotkey_rig6"] == "ALT+9" and "Alt+4 to Alt+9" in down.press)
check("pick-up is AltGr (Ctrl+Alt) with the number, AltGr+0 for all",
      OV.WORK_KEYS["hotkey_rig1up"] == "CTRL+ALT+4" and OV.WORK_KEYS["hotkey_allup"] == "CTRL+ALT+0"
      and "AltGr+4 to AltGr+9" in pick.press and "AltGr+0" in pick.press)
check("mark is Alt+3, update AltGr+3, signal Alt+1, border Alt+2",
      OV.WORK_KEYS["hotkey_deposit"] == "ALT+3" and OV.WORK_KEYS["hotkey_update"] == "CTRL+ALT+3"
      and OV.WORK_KEYS["hotkey_location"] == "ALT+1" and OV.WORK_KEYS["hotkey_border"] == "ALT+2")
check("every key says by default", all("by default" in s.press for s in SW.STEPS
                                       if "Alt" in s.press or "AltGr" in s.press))
text = SW.text()
check("the helper gives every step, with both labels, as plain lines",
      len(SW.lines()) == len(SW.STEPS) * 4 - 1 and text.count(SW.DOES + ":") == len(SW.STEPS)
      and text.count(SW.PRESS + ":") == len(SW.STEPS))

print("== the guide, the specs, the runner ==")
guide = read("docs", "GUIDE.md")
check("the guide has the section, after First steps and before Using EDSMT",
      "## A site from landing to leaving" in guide
      and guide.index("## First steps") < guide.index("## A site from landing to leaving")
      < guide.index("## Using EDSMT"))
section = guide[guide.index("## A site from landing to leaving"):guide.index("## Using EDSMT")]
check("it carries every step's words",
      all(s.heading in section and s.does in section and s.press in section for s in SW.STEPS))
check("both spec files list the module",
      all('"sitewalk"' in read("build", n) for n in ("EDSMT.spec", "EDSMT-onefile.spec")))
check("run_all.py lists this check", "test_1202_sitewalk.py" in read("tests", "run_all.py"))
log = read("CHANGELOG.md")
head = log[log.index("## 1.202"):]
check("the changelog's 1.202 New list has it",
      "**A site from landing to leaving.**" in head[:head.index("\n## 1.", 5)] if "\n## 1." in head[5:]
      else "**A site from landing to leaving.**" in head)

print("== the wiring in edsmt.py ==")
src = read("edsmt.py")
check("Help has an entry with the title", "(SW.TITLE, lambda: self.open_site_walk())" in src)
check("the welcome window has a button with the title", "text=SW.TITLE" in src
      and "command=self.open_site_walk" in src)

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as _exc:
    HAVE_DISPLAY = False
    print("  SKIP  the windows need a display (%s). Run it under xvfb-run." % _exc)

if HAVE_DISPLAY:
    print("== the windows, on the real toolkit ==")
    OV.foreground_is_game = lambda: None
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    JOURNALS = os.path.join(TMP, "journals")
    os.makedirs(JOURNALS, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as fh:
        json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
                   "voice_asked": True, "welcome_seen_version": A.SHOWN_VERSION}, fh)
    app = A.EDSMT()
    app.geometry("1400x900+0+0")
    app.updates.check = lambda *args, **kwargs: None

    def settle_until(cond, seconds=8.0):
        end = time.time() + seconds
        while time.time() < end:
            try:
                app.update_idletasks()
                app.update()
                if cond():
                    return True
            except Exception:
                pass
            time.sleep(0.02)
        return bool(cond())

    def walk_widgets(widget):
        for child in widget.winfo_children():
            yield child
            yield from walk_widgets(child)

    def shown(widget):
        out = []
        for w in walk_widgets(widget):
            try:
                out.append(str(w.cget("text")))
            except Exception:
                pass
        return out

    try:
        labels = [app.help_menu.entrycget(i, "label") for i in range(app.help_menu.index("end") + 1)
                  if app.help_menu.type(i) == "command"]
        check("Help carries the title", SW.TITLE in labels, labels)
        app.help_menu.invoke(labels.index(SW.TITLE))
        check("choosing it opens the window", settle_until(
            lambda: getattr(app, "site_walk_window", None) is not None
            and app.site_walk_window.winfo_exists()))
        win = app.site_walk_window
        said = shown(win)
        check("the window shows every step's heading and both parts",
              all(any(s.heading in t for t in said) and s.does in said and s.press in said
                  for s in SW.STEPS), [t[:30] for t in said][:8])
        lines = win.text_shown().split("\n")
        check("each step labels its two parts", lines.count(SW.DOES) == len(SW.STEPS)
              and lines.count(SW.PRESS) == len(SW.STEPS), (lines.count(SW.DOES), lines.count(SW.PRESS)))
        check("asking again brings the same window forward", app.open_site_walk() is win)
        win.destroy()
        settle_until(lambda: not win.winfo_exists())
        welcome = app.show_welcome(force=True)
        check("the welcome window opens", settle_until(lambda: welcome is not None and welcome.winfo_exists()))
        button = next((w for w in walk_widgets(welcome) if isinstance(w, A.ctk.CTkButton)
                       and str(w.cget("text")) == SW.TITLE), None)
        check("it has a button with the title, in First steps", button is not None)
        if button is not None:
            button.invoke()
            check("the button opens the walk-through", settle_until(
                lambda: getattr(app, "site_walk_window", None) is not None
                and app.site_walk_window.winfo_exists()))
        check("the first steps are still four", len(welcome.first_steps) == 4, len(welcome.first_steps))
    finally:
        try:
            app.destroy()
        except Exception:
            pass

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
