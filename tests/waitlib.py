"""Shared wait helper for GUI tests (not a test itself).

A GUI check waits for its result up to a deadline, never for a count of
event-loop turns: a busy PC needs more turns than a quiet one.

settled() is for the steps between checks: the event loop is turned until what
was already on its way has arrived - the short timers that were running and the
work a thread was still doing - and not for a fixed number of turns.
wait_until() is for one named result. turns() is the plain count, for a check
that looks at the moment before something arrives.
"""
import threading
import time
import tkinter


def wait_until(cond, step, seconds=5.0, what="the result"):
    """Run step() (one turn of the event loop) until cond() is true or the
    deadline passes. Returns True as soon as cond() holds; on timeout prints
    a TIMEOUT line naming what was waited for and returns False, so the
    check that follows fails with a clear message."""
    end = time.time() + seconds
    while True:
        try:
            if cond():
                return True
        except Exception:
            pass
        if time.time() >= end:
            break
        step()
        time.sleep(0.01)
    try:
        ok = bool(cond())
    except Exception:
        ok = False
    if not ok:
        print("TIMEOUT after %.1fs waiting for %s" % (seconds, what))
    return ok


SHORT = 0.45      # a timer longer than this is a feature's own wait, not a step
_due = {}         # timer id -> when it is due, for the short ones
_slow = set()     # threads that outlast a step: the app's own long runners
_after, _cancel = tkinter.Misc.after, tkinter.Misc.after_cancel


def _noted_after(self, ms, func=None, *args):
    if func is None:
        return _after(self, ms)
    box = []

    def run(*got):
        _due.pop(box[0] if box else None, None)
        return func(*got)

    run.__name__ = getattr(func, "__name__", type(func).__name__)
    name = _after(self, ms, run, *args)
    box.append(name)
    try:
        if float(ms) / 1000.0 <= SHORT:
            _due[name] = time.time() + float(ms) / 1000.0
    except (TypeError, ValueError):
        pass        # "idle": every turn runs those
    return name


def _noted_cancel(self, name):
    _due.pop(name, None)
    return _cancel(self, name)


tkinter.Misc.after, tkinter.Misc.after_cancel = _noted_after, _noted_cancel


def turns(app, times=4):
    """Exactly this many turns of the event loop."""
    for _ in range(times):
        app.update_idletasks()
        app.update()


def settled(app, times=4, seconds=5.0):
    """At least this many turns, then on until the short timers running now have
    fired, the threads working now have ended, and what they left has landed."""
    end = time.time() + seconds
    turns(app, times)
    me = threading.current_thread()
    busy = [t for t in threading.enumerate() if t is not me and t.ident not in _slow]
    if busy:
        # A thread that talks to nobody for this long is one of the app's own.
        stop = min(end, time.time() + 1.0)
        while time.time() < stop and any(t.is_alive() for t in busy):
            turns(app, 1)
            time.sleep(0.005)
        _slow.update(t.ident for t in busy if t.is_alive())
    now = time.time()
    waiting = [name for name, due in _due.items() if due < now + SHORT]
    while waiting and time.time() < end:
        # One whose window has gone never fires: Tk no longer knows it.
        known = set(app.tk.splitlist(app.tk.call("after", "info")))
        for name in waiting:
            if name not in known:
                _due.pop(name, None)
        waiting = [name for name in waiting if name in _due]
        if waiting:
            turns(app, 1)
            time.sleep(0.005)
    turns(app, 2)
