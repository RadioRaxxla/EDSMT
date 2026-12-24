"""1.204: the materials picker finds a material by name and says what each pays.

    python tests/test_1204_materialsfind.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-materialsfind-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backups")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import materials as MT   # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the price beside a name --")
check("a known price is said", MT.price_text("Platinum", {"platinum": 251300}) == "251,300 Cr/t",
      MT.price_text("Platinum", {"platinum": 251300}))
check("with no market seen it is the average, and says about",
      MT.price_text("Platinum", {}).startswith("about ")
      and MT.price_text("Platinum", None).endswith(" Cr/t"), MT.price_text("Platinum", {}))
check("no price at all says nothing", MT.price_text("Nothing Known", {}) == "")

try:
    import tkinter
    tkinter.Tk().destroy()
    DISPLAY = True
except Exception as exc:
    print("  SKIP  the window needs a display (%s). Run it under xvfb-run." % exc)
    DISPLAY = False

if DISPLAY:
    import edsmt as A       # noqa: E402
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
                   "tour_done": True, "journal_dir": TMP}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *args, **kwargs: None
    app.speak = lambda *args, **kwargs: None
    app.market_prices = lambda: {"platinum": 251300, "ruby": 98000}

    def pump(times=6):
        settled(app, times)

    print("\n-- the window --")
    win = A.MaterialsWindow(app)
    pump()
    every = set(win.ticks)
    check("every material is listed to begin with", set(win.listed()) == every, len(win.listed()))
    check("the price is beside the name", win.price_labels["Platinum"].cget("text") == "251,300 Cr/t",
          win.price_labels["Platinum"].cget("text"))
    check("one not seen at a market says about",
          win.price_labels["Iridium"].cget("text").startswith("about "))
    win.find.insert(0, "plat")
    win.narrow()
    pump()
    check("typing narrows the list", "Platinum" in win.listed() and "Ruby" not in win.listed(),
          win.listed())
    check("only those are on screen", win.rows["Platinum"].winfo_ismapped()
          and not win.rows["Ruby"].winfo_ismapped())
    win.tick_all(False)
    check("None then unticks what is listed", not win.ticks["Platinum"].get())
    check("and leaves the rest as they were", win.ticks["Ruby"].get())
    win.find.delete(0, "end")
    win.find.insert(0, "zzz")
    win.narrow()
    pump()
    check("nothing by that name is said", win.listed() == []
          and "zzz" in win.status.cget("text"), win.status.cget("text"))
    win.find.delete(0, "end")
    win.narrow()
    pump()
    tops = [win.rows[name].winfo_rooty() for name in win.ticks]
    check("cleared: all back, in the order they were", set(win.listed()) == every
          and tops == sorted(tops))
    check("the line about no match is gone", win.status.cget("text") == "", win.status.cget("text"))
    win.save()
    check("Save keeps the ticks of hidden rows too",
          app.settings[A.MT.SETTING] == ["Platinum"], app.settings[A.MT.SETTING])
    pump()
    app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
