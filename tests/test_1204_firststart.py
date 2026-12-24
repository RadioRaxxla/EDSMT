"""1.204: a first start on a clean computer - no data folder, no settings and
no game journal - opens the window, asks its questions and raises nothing.

    python tests/test_1204_firststart.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-firststart-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["USERPROFILE"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import tkinter as tk
    tk.Tk().destroy()
except Exception as exc:
    print("  SKIP  no display to run the real toolkit on (%s)" % exc.__class__.__name__)
    sys.exit(0)

import edsmt as APP  # noqa: E402

errors = []
troubles = []
APP.EDSMT._callback_failed = lambda self, kind, value, trace: errors.append(repr(value))
real_trouble = APP.EDSMT.trouble


def noted(self, stage, exc):
    troubles.append("%s: %r" % (stage, exc))
    return real_trouble(self, stage, exc)


APP.EDSMT.trouble = noted
check("nothing is there before the start", not os.path.exists(APP.SETTINGS_FILE), APP.SETTINGS_FILE)

import socket  # noqa: E402


def no_network(*args, **kwargs):
    raise OSError("no network in this check")


socket.socket.connect = no_network

app = None
try:
    app = APP.EDSMT()
    end = app.tk.call("clock", "milliseconds") + 6000
    while app.tk.call("clock", "milliseconds") < end:
        app.update()
        app.after(50)
    check("the window opens", bool(app.winfo_exists()))
    check("no window callback failed", not errors, errors[:3])
    check("nothing inside the regular check failed", not troubles, troubles[:3])
except Exception as exc:
    check("the start raises nothing", False, repr(exc))
finally:
    if app is not None:
        try:
            app.destroy()
        except Exception:
            pass

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
