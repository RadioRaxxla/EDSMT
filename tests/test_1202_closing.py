"""1.202: closing the window does not leave a timer to crash on.

From a crash log: a Tk "after" callback ran show_welcome after the window had
been closed; its except branch called say(), and CTkLabel.configure raised
TclError "invalid command name" / "application has been destroyed". Now every
waiting timer is cancelled as the app closes, and say() and show_welcome()
do nothing once the window has gone instead of raising.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_closing.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-closing1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as exc:   # noqa: BLE001
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % exc)
    sys.exit(0)

import overlay as OV  # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A     # noqa: E402
import tkguard as TKG  # noqa: E402

A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as fh:
    json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
               "voice_asked": True, "welcome_seen_version": A.SHOWN_VERSION}, fh)
CRASH = os.path.join(A.DATA_DIR, "crash.log")


def crashes():
    try:
        with open(CRASH, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


app = A.EDSMT()
app.geometry("1200x800+0+0")
app.updates.check = lambda *args, **kwargs: None
failed_callbacks = []
real_failed = app._callback_failed
app.report_callback_exception = lambda *a: failed_callbacks.append(a) or real_failed(*a)


def settle(seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        app.update_idletasks()
        app.update()
        time.sleep(0.01)


settle(0.5)
before = crashes()

print("== the timers go when the window closes ==")
fired = []
for n in range(3):
    app.after(150, lambda n=n: fired.append(n))
app.after(150, app.show_welcome)
cancelled = TKG.cancel_all(app)
check("cancel_all takes every timer the app and its widgets had waiting", cancelled >= 4, cancelled)
settle(0.4)
check("and none of the ones just made fires", not fired, fired)

seen = []
real_cancel = TKG.cancel_all
A.TKG.cancel_all = lambda widget: seen.append(widget) or real_cancel(widget)
late = []
app.after(100, lambda: late.append("show_welcome ran"))
real_welcome = app.show_welcome
saved_after = app.after

print("== closing, then the timer's callback ==")
app.on_close()
A.TKG.cancel_all = real_cancel
check("closing cancels the timers (twice - once on the way in, once before destroy)",
      len(seen) == 2 and all(w is app for w in seen), seen)
check("the window is reported gone", app.window_gone() is True)

# The callbacks the log showed, fired by hand after the window has gone.
try:
    got = real_welcome()
    check("show_welcome does nothing once the window has gone", got is None, got)
except Exception as exc:   # noqa: BLE001
    check("show_welcome does nothing once the window has gone", False, repr(exc))
try:
    got = real_welcome(force=True)
    check("not even when it is forced", got is None, got)
except Exception as exc:   # noqa: BLE001
    check("not even when it is forced", False, repr(exc))
try:
    app.say("Could not open the welcome window: invalid command name", A.AMBER)
    check("say() does nothing once the window has gone", True)
except Exception as exc:   # noqa: BLE001
    check("say() does nothing once the window has gone", False, repr(exc))
try:
    app.say("")
    app.say(None)
    check("a blank say is as quiet", True)
except Exception as exc:   # noqa: BLE001
    check("a blank say is as quiet", False, repr(exc))
check("nothing went to the callback handler", not failed_callbacks, failed_callbacks)
check("and nothing was written to crash.log", crashes() == before, crashes()[len(before):][:300])

print("== say() while the window is alive is unchanged ==")
app2_ok = True
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("it still writes the status line first", "self.status.configure(text=shown, text_color=colour)" in src)
check("and catches TclError only, not everything",
      "        except tk.TclError:\n            return\n" in src.split("    def say(self, text, colour=None):")[1][:900])
check("show_welcome asks first", "if self.window_gone():\n            return None\n        open_now = attr(self, \"welcome\", None)" in src)
check("run_all.py lists this check", "test_1202_closing.py" in open(
    os.path.join(HERE, "run_all.py"), encoding="utf-8").read())

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
