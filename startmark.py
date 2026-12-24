"""What a start, or a run, that ended without a word leaves behind.

An error in the program is caught and written to crash.log. A stop from
underneath it is not: a fault in a library, a file held back by another
program, the process ended by Windows. The window closes, or never opens,
and nothing anywhere says why.

So each run keeps one small file in the temporary folder while it is
running, begun before the rest of the program is loaded, with how far it
has got, and takes it away as it closes. The same file is
where Python writes what it was doing when a library faults. A file still
there at the next start is a run that never closed: how far it got is
moved to crash.log and the file goes.

A run that got as far as its window and left no fault was ended from
outside - the PC switched off, Task Manager - and is not reported.
Nothing here ever raises: a start is never lost to its own record.
"""
import faulthandler
import os
import tempfile
import time

PREFIX = "EDSMT-running-"
SUFFIX = ".txt"
# Another copy started by a double click has a file of its own for a moment,
# until it finds the first one running and closes.
YOUNG_S = 10
FAULT_MAX = 20000
OPEN = "window open"
FAULT_WORDS = ("Fatal Python error", "Windows fatal exception")


def folder_of(folder=None):
    return tempfile.gettempdir() if folder is None else folder


class StartMark:
    """The file of this run."""

    def __init__(self, about="", folder=None, pid=None, clock=time.time):
        folder = folder_of(folder)
        self.path = os.path.join(folder, "%s%d%s" % (
            PREFIX, os.getpid() if pid is None else pid, SUFFIX))
        self.clock = clock
        self.began = clock()
        self.handle = None
        self.watching = False
        try:
            # A leftover of this number first, then a new file of our own:
            # never written through something already there under the name.
            if os.path.lexists(self.path):
                os.remove(self.path)
            made = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                           | getattr(os, "O_BINARY", 0), 0o600)
            # Unbuffered: whatever is said is on the disk before the next step.
            self.handle = os.fdopen(made, "wb", buffering=0)
        except OSError:
            return
        self._write("EDSMT %s" % about)

    def _write(self, words):
        try:
            if self.handle is not None:
                self.handle.write((words.strip() + "\n").encode("utf-8", "replace"))
        except (OSError, ValueError):
            pass

    def stage(self, words):
        """How far this run has got."""
        self._write("%.1f s: %s" % (max(0.0, self.clock() - self.began), words))

    def watch_faults(self):
        """Have Python write where it was here if a library faults."""
        try:
            if self.handle is not None:
                faulthandler.enable(self.handle, all_threads=True)
                self.watching = True
        except (OSError, ValueError, RuntimeError):
            pass
        return self.watching

    def close(self):
        """This run ended the way it should: nothing to report."""
        if self.watching:
            faulthandler.disable()
            self.watching = False
        try:
            if self.handle is not None:
                self.handle.close()
                self.handle = None
                os.remove(self.path)
        except OSError:
            pass


def read(text):
    """What a leftover file says: {"about", "stage", "opened", "fault"}."""
    lines = [line.rstrip() for line in str(text or "").splitlines() if line.strip()]
    at = next((i for i, line in enumerate(lines)
               if line.startswith(FAULT_WORDS)), len(lines))
    steps = [line for line in lines[1:at] if " s: " in line]
    return {"about": lines[0] if lines else "",
            "steps": steps,
            "opened": any(line.endswith(": " + OPEN) for line in steps),
            "fault": "\n".join(lines[at:])[:FAULT_MAX]}


def report(found):
    """The lines for crash.log about one leftover file, or "" for a run that
    was ended from outside."""
    if found["opened"] and not found["fault"]:
        return ""
    what = ("stopped on a fault while it was running" if found["opened"]
            else "stopped before its window opened")
    out = ["%s %s" % (found["about"] or "EDSMT", what),
           "How far it got, seconds from the start:",
           "\n".join("  " + step for step in found["steps"]) or "  no step was written"]
    if found["fault"]:
        out.append(found["fault"])
    return "\n".join(out) + "\n"


def leftovers(folder=None, now=None, own=""):
    """Reports of the runs that never closed, and their files taken away.
    Asked only by the one copy that is running."""
    folder = folder_of(folder)
    now = time.time() if now is None else now
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for name in names:
        path = os.path.join(folder, name)
        if (not (name.startswith(PREFIX) and name.endswith(SUFFIX))
                or not name[len(PREFIX):-len(SUFFIX)].isdigit()
                or os.path.normcase(path) == os.path.normcase(own or "")):
            continue
        try:
            if 0 <= now - os.path.getmtime(path) < YOUNG_S:
                continue
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                words = report(read(handle.read(FAULT_MAX * 2)))
            os.remove(path)
        except OSError:
            continue
        if words:
            out.append(words)
    return out


def line(reports):
    """The one line said in the app after a start that found any."""
    if not reports:
        return ""
    if any("before its window opened" in words for words in reports):
        return ("The last start of EDSMT stopped before its window opened. How far it "
                "got is in crash.log: Help > Report a problem sends it.")
    return ("EDSMT stopped on a fault last time. Where it was is in crash.log: "
            "Help > Report a problem sends it.")
