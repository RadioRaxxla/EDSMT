"""What EDSMT prompted, why, and whether it was acted on (1.204).

A prompt is a spoken line that warns or asks for something. No line is said
more than LIMIT times for one event; an event is over once nothing has asked
for the line for QUIET_S. Each prompt goes in the app log with its reason,
and once an hour the log gets a count: how many were said, how many asked
for something the app can see being done, and how many of those were done.
All of it stays on this computer. Pure logic: no window, no sound.
"""
import time

LIMIT = 3
QUIET_S = 600.0       # this long without being asked, and it is a new event
FOLLOW_S = 180.0      # this long to do what a prompt asked
HOUR_S = 3600.0

# line id -> (why it is said, whether the app can see it being done).
PROMPTS = {
    "still_there": ("you are on a deposit that has not been checked lately", True),
    "rig_limit_warning": ("a rig is past the warning distance", True),
    "rig_recharge": ("a rig has been down long enough to have filled", False),
    "rigs_full": ("the last rig has gone down", False),
    "hint_deploy_srv": ("your ship has landed", True),
    "hint_dismiss_ship": ("the Rhino is out and the ship is still down", True),
    "hint_recall_ship": ("every rig is up and the ship is away", True),
    "hint_transfer_cargo": ("the Rhino is full beside the ship", True),
    "hint_board_ship": ("every rig is up beside the ship", True),
    "hint_handbrake": ("you are on a rig pin", True),
    "high_gravity": ("you are coming down on a high gravity body", False),
    "deploy_clear": ("you are low enough to deploy", False),
    "guide_far": ("the deposit picked is on another body", False),
    "wing_clash": ("a rig is close to a wingmate's", False),
    "update_ready": ("an update has been downloaded", False),
}

# Journal events that show a reminder was done; a Liftoff or Touchdown only
# counts when it was the ship moving without you.
_BY_EVENT = {"LaunchSRV": "hint_deploy_srv", "DockSRV": "hint_board_ship",
             "Liftoff": "hint_dismiss_ship", "Touchdown": "hint_recall_ship",
             "CargoTransfer": "hint_transfer_cargo"}
FLAG_HANDBRAKE = 1 << 12


class Prompts:
    def __init__(self, write=None):
        self.write = write            # one line into the app log, or None
        self._asks = {}               # (line, about) -> [times said, last asked]
        self._why = {}                # line -> a reason for this saying
        self._open = {}               # line -> when it was said, waiting to be done
        self._since = None
        self.said = self.askable = self.done_count = 0

    def _log(self, text):
        if self.write is not None:
            try:
                self.write(text)
            except Exception:
                pass

    def allow(self, line_id, about, now=None, why=None):
        """True while `line_id` has been said fewer than LIMIT times for
        this event."""
        now = time.time() if now is None else now
        row = self._asks.get((line_id, about))
        if row is None or now - row[1] >= QUIET_S:
            row = self._asks[(line_id, about)] = [0, now]
        row[1] = now
        if row[0] >= LIMIT:
            return False
        row[0] += 1
        if why:
            self._why[line_id] = why
        return True

    def note_said(self, line_id, now=None):
        """A line went to the speaker, or its alarm sounded."""
        why, can_see = PROMPTS.get(line_id, (None, False))
        why = self._why.pop(line_id, None) or why
        if why is None:
            return False
        now = time.time() if now is None else now
        self.tick(now)
        if self._since is None:
            self._since = now
        self.said += 1
        # Said again before it was done, it is still one thing asked for.
        if can_see and line_id not in self._open:
            self.askable += 1
            self._open[line_id] = now
        elif can_see:
            self._open[line_id] = now
        self._log("prompt %s: said because %s." % (line_id, why))
        return True

    def done(self, line_id, now=None):
        """What `line_id` asked for has been done."""
        at = self._open.pop(line_id, None)
        now = time.time() if now is None else now
        if at is None or now - at > FOLLOW_S:
            return False
        self.done_count += 1
        return True

    def saw_event(self, event, now=None):
        """A journal event: does it show that a reminder was done?"""
        if not isinstance(event, dict):
            return False
        name = event.get("event")
        line = _BY_EVENT.get(name)
        if line is None or (name in ("Liftoff", "Touchdown")
                            and event.get("PlayerControlled", True) is not False):
            return False
        return self.done(line, now)

    def saw_flags(self, flags, now=None):
        try:
            if int(flags or 0) & FLAG_HANDBRAKE:
                return self.done("hint_handbrake", now)
        except (TypeError, ValueError):
            pass
        return False

    def tick(self, now=None, closing=False):
        """Write the count once an hour has passed, or as the app closes.
        The line written, or ""."""
        now = time.time() if now is None else now
        if self._since is None or not (closing or now - self._since >= HOUR_S):
            return ""
        line = ("prompts in %d min: %d said, %d asked for something the app can see, "
                "%d done." % (max(1, round((now - self._since) / 60.0)), self.said,
                              self.askable, self.done_count))
        self._since = None
        self.said = self.askable = self.done_count = 0
        self._log(line)
        return line


def _of(app):
    return getattr(app, "__dict__", {}).get("prompts")


def may(app, line_id, about, why=None):
    """allow() on the app's book; True where there is none."""
    book = _of(app)
    return True if book is None else book.allow(line_id, about, why=why)


def sounded(app, line_id):
    """A warning played as a sound rather than as a line of the voice."""
    book = _of(app)
    if book is not None:
        book.note_said(line_id)


def did(app, line_id):
    book = _of(app)
    if book is not None:
        book.done(line_id)
