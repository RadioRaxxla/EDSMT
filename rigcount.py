"""Rigs left to place: a count EDSMT keeps itself (1.204).

The game does not report how many mining rigs a commander carries, and it
writes nothing when a rig is put down or collected. So this is EDSMT's own
count, started and corrected by the commander: one off for each rig marked
down, one back for each marked up, and the number typed in the app whenever
it is out. Nothing is shown until a number has been given.

A synthesis of rigs is in the journal, but not how many it makes. Until the
commander has corrected the count once after a synthesis that figure is not
known, and a synthesis only asks for the count to be set. After that it is
added by itself.

When the count may be wrong - rigs synthesised with the figure unknown, a
rig put down with none left on the count, rigs that came off the list
without being marked up - the line says so, once for each such event, until
the number is set by hand.

Plain data: no window, no journal reading. One small file.
"""

import json
import os

FILE_NAME = "rigs_left.json"
MOST = 999            # more than anybody carries; a typing slip is refused
TOLD_MOST = 40        # the events already said, kept so none is said twice

SYNTH, SHORT, GONE = "synth", "short", "gone"
WORDS = {
    SYNTH: "Rigs were synthesised: set the count.",
    SHORT: "A rig went down with none left on the count: set it.",
    GONE: "Rigs came off the list without being marked up: check the count.",
}
TIP = ("EDSMT's own count of the rigs you have left to place: the game does "
       "not report it. Type the real number and press Set whenever it is out.")
HANGAR_NOTE = "First run: a Rhino needs a hangar on your ship."


def is_rig_synthesis(event):
    """True for the journal's Synthesis of mining rigs, of any grade. The
    name is the game's own symbol, never the translated text."""
    if not isinstance(event, dict) or event.get("event") != "Synthesis":
        return False
    name = " ".join(str(event.get("Name") or "").replace("_", " ").lower().split())
    return name.startswith("mining rig")


def parse(text):
    """The number typed, or None when it is not a count of rigs."""
    try:
        number = int(str(text).strip())
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= MOST else None


def _whole(value, least=0):
    try:
        return max(least, int(value))
    except (TypeError, ValueError):
        return least


class RigCount:
    def __init__(self, state=None):
        state = state if isinstance(state, dict) else {}
        left = state.get("left")
        self.left = None if left is None else min(MOST, _whole(left))
        self.down = _whole(state.get("down"))           # rigs it believes are down
        per = _whole(state.get("per_synth"))
        self.per_synth = per or None                    # learnt, never guessed
        self.pending = _whole(state.get("pending"))     # syntheses not yet added
        self.auto = _whole(state.get("auto"))           # syntheses added by itself
        self.clean = bool(state.get("clean", True))     # nothing else in doubt
        self.doubt = state.get("doubt") if state.get("doubt") in WORDS else None
        self.told = [str(k) for k in state.get("told") or []][-TOLD_MOST:]
        self.synth_seen = str(state.get("synth_seen") or "")
        self.set_at = str(state.get("set_at") or "")
        self._fresh = None
        self.changed = False

    def state(self):
        return {"left": self.left, "down": self.down, "per_synth": self.per_synth,
                "pending": self.pending, "auto": self.auto, "clean": self.clean,
                "doubt": self.doubt, "told": list(self.told),
                "synth_seen": self.synth_seen, "set_at": self.set_at}

    # -- what happens ------------------------------------------------------

    def _raise(self, kind, key):
        """The count may be wrong. Once for each event: True the first time."""
        key = "%s:%s" % (kind, key)
        if key in self.told:
            return False
        self.told = (self.told + [key])[-TOLD_MOST:]
        self.doubt = kind
        self._fresh = kind
        if kind != SYNTH:
            self.clean = False
        self.changed = True
        return True

    def put_down(self, key=""):
        """A rig marked down: one fewer to place."""
        self.down += 1
        self.changed = True
        if self.left is None:
            return None
        if self.left <= 0:
            self._raise(SHORT, key)
        else:
            self.left -= 1
        return self.left

    def taken_up(self, count=1):
        """Rigs marked up: back on the count."""
        count = _whole(count)
        self.down = max(0, self.down - count)
        self.changed = True
        if self.left is not None:
            self.left = min(MOST, self.left + count)
        return self.left

    def unmarked(self, count, key=""):
        """Rigs that came off the list without being collected by hand - the
        Rhino docked, they were left behind, a new game session. Whether the
        commander still has them is not known: the count stays, and says so."""
        count = _whole(count)
        if not count:
            return False
        self.down = max(0, self.down - count)
        self.changed = True
        return self._raise(GONE, key) if self.left is not None else False

    def seen_down(self, count, key=""):
        """How many rigs the app has down now. Fewer than were accounted for
        is rigs gone unmarked; more is taken as it is."""
        count = _whole(count)
        if count < self.down:
            return self.unmarked(self.down - count, key)
        if count > self.down:
            self.down = count
            self.changed = True
        return False

    def synthesised(self, stamp):
        """The journal's synthesis of rigs, by its timestamp. The same event
        read again - a restart reads the journal back - counts once, and one
        from before the count was last set by hand not at all."""
        stamp = str(stamp or "")
        if not stamp or stamp <= self.synth_seen or stamp <= self.set_at:
            return False
        self.synth_seen = stamp
        self.changed = True
        if self.left is None:
            return False
        if self.per_synth:
            self.left = min(MOST, self.left + self.per_synth)
            self.auto += 1
            return True
        self.pending += 1
        self._raise(SYNTH, stamp)
        return True

    def set_by_hand(self, number, stamp=""):
        """The commander's own number. It also answers whatever was in doubt,
        and teaches how many rigs one synthesis makes when synthesis is the
        only thing that happened since the count was last right."""
        number = parse(number)
        if number is None:
            return False
        made = self.pending + self.auto
        if self.left is not None and made and self.clean:
            extra = number - self.left + (self.per_synth or 0) * self.auto
            if extra > 0 and extra % made == 0:
                self.per_synth = extra // made
        self.left = number
        self.pending = self.auto = 0
        self.clean = True
        self.doubt = None
        self._fresh = None
        self.set_at = str(stamp or "")
        self.changed = True
        return True

    # -- what is shown -----------------------------------------------------

    def take_reminder(self):
        """The reminder newly due, once; None every other time."""
        kind, self._fresh = self._fresh, None
        return WORDS.get(kind)

    def line(self):
        """The one line in the app; "" until a number is known."""
        if self.left is None:
            return ""
        text = "Rigs left to place: %d (EDSMT's count)." % self.left
        if self.doubt:
            text += " " + WORDS[self.doubt]
        return text


def load(path):
    """The count as it was last saved; a new one when there is no file or
    it cannot be read."""
    try:
        with open(path, encoding="utf-8") as handle:
            return RigCount(json.load(handle))
    except (OSError, ValueError):
        return RigCount()


def save(count, path):
    """Write it when it has changed. False if it could not be written."""
    if not count.changed:
        return True
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        part = path + ".part"
        with open(part, "w", encoding="utf-8") as handle:
            json.dump(count.state(), handle, indent=1)
        os.replace(part, path)
    except OSError:
        return False
    count.changed = False
    return True
