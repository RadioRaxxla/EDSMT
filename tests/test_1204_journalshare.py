"""1.204: a journal folder that is not there yet is waited for.

The folder set in Settings may be on a share or drive that comes up after
EDSMT, or goes away while it runs. EDSMT keeps to it, keeps the setting, says
so once, looks again now and then off the window's thread, and carries on
reading when it appears.

    python tests/test_1204_journalshare.py
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-journalshare-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["USERPROFILE"] = TMP

import journal as JN    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def done():
    print("\nFAILURES: %d" % len(fails))
    sys.exit(1 if fails else 0)


try:
    import folderwait as FW
except ImportError as exc:
    check("the folder is waited for", False, exc)
    done()

# A PC with a journal folder of its own, which must never be used instead.
own = os.path.join(TMP, "Saved Games", JN.ED_SUBPATH)
os.makedirs(own)
JN._known_saved_games = lambda: None      # not the real one of a PC that plays
share = os.path.join(TMP, "gamepc", "journals")
name = "Journal.2026-12-22T100000.01.log"


def line(system):
    return json.dumps({"timestamp": "2026-12-22T10:00:00Z", "event": "Location",
                       "StarSystem": system, "Docked": False}) + "\n"


def write(system, mode="a"):
    os.makedirs(share, exist_ok=True)
    with open(os.path.join(share, name), mode, encoding="utf-8") as handle:
        handle.write(line(system))


now = [100.0]


class Fake:
    """A share that is off, on, or hanging."""

    def __init__(self):
        self.asked, self.there, self.hang = 0, False, False

    def ask(self, folder):
        self.asked += 1
        fake = self

        class Look:
            def answer(self, wait=0.0):
                return None if fake.hang else fake.there
        return Look()


print("\n-- the wait --")
fake = Fake()
wait = FW.FolderWait(share, fake, lambda: now[0])
check("not there at the start is said", wait.news() == "gone" and not wait.step())
check("and only once", all(wait.news() is None and not wait.step() for _ in range(50)))
check("it is not looked at again at once", fake.asked == 1, fake.asked)
now[0] += FW.GONE_EVERY_S
fake.there = True
check("it is looked at again, and found", wait.step() and fake.asked == 2, fake.asked)
check("that is said once", wait.news() == "back" and wait.news() is None)
now[0] += FW.HERE_EVERY_S
fake.hang = True
wait.step()
now[0] += FW.LATE_S
for _ in range(20):
    wait.step()
check("a look that hangs counts as gone", not wait.step() and wait.news() == "gone")
check("and no second look is piled on it", fake.asked == 3, fake.asked)
fake.hang = False
check("when it answers, it is back", wait.step() and wait.news() == "back")

print("\n-- a real look never holds up the caller --")
held = threading.Event()
started = time.monotonic()
slow = FW.FolderWait(share, FW.Checker(lambda folder: held.wait(30)))
first = time.monotonic() - started
started = time.monotonic()
for _ in range(100):
    slow.step()
check("the first look is waited for only briefly", first < FW.FIRST_WAIT_S + 1.0, first)
check("later steps do not wait", time.monotonic() - started < 0.5)
held.set()

print("\n-- which errors mean the folder may be gone --")
check("a file not written yet does not", not FW.folder_fault(FileNotFoundError()))
check("nor does being refused", not FW.folder_fault(PermissionError()))
check("another failure does", FW.folder_fault(OSError("network name no longer available")))

print("\n-- Save in Settings --")
fake = Fake()
check("the saved folder is kept while its share is off", not FW.refuses(share, share, fake))
check("a new one that is not there is turned down", FW.refuses(share, "", fake))
fake.there = True
check("a new one that is there is taken", not FW.refuses(share, "", fake))

print("\n-- the reader --")
fake = Fake()
reader = JN.JournalWatcher(share, hold_folder=True, checker=fake, clock=lambda: now[0])
check("it keeps to the folder set, not this PC's", reader.directory == share, reader.directory)
reader.poll()
check("gone is said", reader.folder_news() == "gone" and reader.where == FW.GONE_WHERE, reader.where)
write("Alpha", "w")
fake.there = True
now[0] += FW.GONE_EVERY_S
reader.poll()
check("it goes to the share and reads", reader.system == "Alpha", reader.system)
check("back is said", reader.folder_news() == "back")
# The share goes while it runs.
away = share + ".away"
# Windows will not rename a folder with an open file in it, so the handle is
# broken first, as a share that drops breaks it: the next read then fails.
reader._handle.close()
os.rename(share, away)
reader.poll()
fake.there = False
now[0] += FW.HERE_EVERY_S
reader.poll()
check("going while it runs is said once", reader.folder_news() == "gone" and reader.folder_news() is None
      and not reader.running)
reader.set_directory(share)
check("saving the same folder again does not say it twice", reader.folder_news() is None
      and reader.directory == share)
reader.poll()
os.rename(away, share)
fake.there = True
now[0] += FW.GONE_EVERY_S
reader.poll()
check("back again, it reads", reader.system == "Alpha" and reader.folder_news() == "back", reader.system)
write("Beta")
reader.poll()
check("and carries on", reader.system == "Beta", reader.system)
# Gone and back without a save in between: the place in the journal is kept.
place = reader._pos
fake.there = False
now[0] += FW.HERE_EVERY_S
reader.poll()
write("Gamma")
fake.there = True
now[0] += FW.GONE_EVERY_S
reader.poll()
check("it goes on from where it was", reader.system == "Gamma" and reader._pos > place > 0, (place, reader._pos))
reader.close()

# Gone part way through a first read on a thread: what is adopted can go on.
fake = Fake()
fake.there = True
app_reader = JN.JournalWatcher(share, hold_folder=True, checker=fake, clock=lambda: now[0])
other = JN.JournalWatcher(share, hold_folder=True, checker=fake, clock=lambda: now[0])
other.catch_up_step(40)
other.close()
other._reopen = True
app_reader.adopt(other)
app_reader.poll()
check("a first read cut short goes on", app_reader.system == "Gamma", app_reader.system)
app_reader.close()

plain = JN.JournalWatcher(os.path.join(TMP, "nowhere"))
check("a reader not asked to keep a folder is as before", plain.directory == own, plain.directory)
blank = JN.JournalWatcher(None, hold_folder=True)
check("nothing set still finds this PC's folder", blank.directory == own and blank.folder_wait is None, blank.directory)

print("\n-- the app --")
try:
    import tkinter as tk
    tk.Tk().destroy()
except Exception as exc:
    print("  SKIP  no display to run the real toolkit on (%s)" % exc.__class__.__name__)
    done()

import socket    # noqa: E402


def no_network(*args, **kwargs):
    raise OSError("no network in this check")


socket.socket.connect = no_network
import edsmt as APP    # noqa: E402

shutil.rmtree(share)
os.makedirs(APP.DATA_DIR, exist_ok=True)
with open(APP.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"journal_dir": share, "asked_to_share": True, "tour_done": True}, handle)
said = []
real_say = APP.EDSMT.say


def saying(self, text, colour=None):
    said.append(text)
    return real_say(self, text, colour)


APP.EDSMT.say = saying


def until(cond, seconds=30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.update()
        if cond():
            return True
        time.sleep(0.02)
    return False


app = APP.EDSMT()
try:
    check("said at the start", until(lambda: FW.GONE_NOTE in said), said[-5:])
    seen = app._tick_no
    until(lambda: app._tick_no >= seen + 4)
    check("said once over several looks", said.count(FW.GONE_NOTE) == 1, said.count(FW.GONE_NOTE))
    check("the reader keeps to it", app.watcher.directory == share, app.watcher.directory)
    write("Delta", "w")
    check("it appears and is read", until(lambda: app.watcher.system == "Delta"), app.watcher.system)
    check("that is said once", until(lambda: FW.BACK_NOTE in said) and said.count(FW.BACK_NOTE) == 1)
    APP.save_settings(app.settings)
    with open(APP.SETTINGS_FILE, encoding="utf-8") as handle:
        kept = json.load(handle)
    check("the saved setting is untouched", kept.get("journal_dir") == share, kept.get("journal_dir"))
finally:
    app.destroy()
done()
