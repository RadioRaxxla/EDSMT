"""Waiting for a journal folder that is not there yet (1.204).

The folder chosen in Settings may be on a share or a drive that comes up
after EDSMT, or goes away while it runs. EDSMT keeps to that folder, says so
once, looks again now and then, and carries on when it appears.

A look at a missing share can hang for many seconds, so each look runs on a
thread of its own and the window's thread only ever collects the answer. The
looking sits behind an object a check can replace. Nothing here touches a
widget.
"""

import os
import threading
import time

# How often the folder is looked at again: while it is there, and while not.
HERE_EVERY_S = 2.0
GONE_EVERY_S = 5.0
# The longest the first look is waited for, so a folder on this PC is read
# at once.
FIRST_WAIT_S = 0.5
# A look with no answer for this long counts as not there.
LATE_S = 3.0
# The longest Save waits on a folder newly typed in Settings.
SAVE_WAIT_S = 3.0

GONE_NOTE = ("Your journal folder cannot be reached. EDSMT keeps looking and "
             "carries on when it appears.")
# The short line where the system and body are shown.
GONE_WHERE = "Cannot reach your journal folder - still looking"
BACK_NOTE = "Your journal folder is there - reading it again."


class Look:
    """One look at one folder, on its own thread."""

    def __init__(self, folder, check):
        self._there = False
        self._done = threading.Event()
        threading.Thread(target=self._run, args=(folder, check),
                         name="EDSMT folder look", daemon=True).start()

    def _run(self, folder, check):
        try:
            self._there = bool(check(folder))
        except (OSError, ValueError):
            self._there = False
        finally:
            self._done.set()

    def answer(self, wait=0.0):
        """True or False, or None while the look is still going."""
        if not self._done.wait(wait):
            return None
        return self._there


class Checker:
    def __init__(self, check=os.path.isdir):
        self.check = check

    def ask(self, folder):
        return Look(folder, self.check)


class FolderWait:
    """Whether one folder can be reached. step() never waits."""

    def __init__(self, folder, checker=None, clock=None):
        self.folder = folder
        self.checker = checker or Checker()
        self.clock = clock or time.monotonic
        self.state = None              # True there, False not, None not known
        self._told_gone = False
        self._asked = self.clock()
        self._look = self.checker.ask(folder)
        self._next = self._asked
        self._collect(FIRST_WAIT_S)

    def _collect(self, wait=0.0):
        there = self._look.answer(wait)
        if there is None:
            if self.clock() - self._asked >= LATE_S:
                self.state = False
            return
        self.state = there
        self._look = None
        self._next = self.clock() + (HERE_EVERY_S if there else GONE_EVERY_S)

    def step(self):
        """Collect a look, or start one that is due. True while there."""
        if self._look is None and self.clock() >= self._next:
            self._asked = self.clock()
            self._look = self.checker.ask(self.folder)
        if self._look is not None:
            # While it was there, a look that has only just started does not
            # stop the reading.
            self._collect()
        return self.state is True

    def doubt(self):
        """A read just failed: read no more until a fresh look answers."""
        self.state = None
        self._next = self.clock()

    def news(self):
        """"gone" or "back", once for each change; else None."""
        if self.state is False and not self._told_gone:
            self._told_gone = True
            return "gone"
        if self.state is True and self._told_gone:
            self._told_gone = False
            return "back"
        return None


def folder_fault(exc):
    """Whether a failed read of a file says the folder itself may be gone,
    not just that the file is not written yet."""
    if isinstance(exc, PermissionError):
        return False
    if not isinstance(exc, FileNotFoundError):
        return True
    # Windows: 2 is a missing file; a share or drive gone gives other numbers.
    return getattr(exc, "winerror", None) not in (None, 2)


def refuses(typed, saved, checker=None):
    """Whether Save should turn down the folder in the box: only one newly
    typed that cannot be reached. The saved one is kept while its share is
    off, so the rest of Settings can still be saved."""
    if not typed or typed == saved:
        return False
    return (checker or Checker()).ask(typed).answer(SAVE_WAIT_S) is not True
