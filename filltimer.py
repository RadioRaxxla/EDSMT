"""How long the Rhino and the ship take to fill (1.10042).

Each Rhino load is timed from its first tonne to a full Rhino (72 t, the
most a Rhino has been seen to hold: shiphold.RHINO_HOLD_T). From the rate of
the load under way, or of the session, the STATUS box says when the Rhino
will be full and when the ship will be, by the ship's own cargo capacity
less what is in it and what the Rhino is carrying to it.

FillClock is told what the Rhino holds whenever the journal says, with the
time; it keeps the loads it has timed. The *_text functions are the words.
Pure: no window, no journal of its own.
"""

import time as _time

import shiphold as SH
import survey as SV

RHINO_FULL_T = SH.RHINO_HOLD_T
# The average is of every load timed this session (1.202): the number shown
# beside it is how many that is.
# A rate needs this much to go on, or the first few tonnes say nonsense.
RATE_MIN_T = 3
RATE_MIN_S = 60.0


class FillClock:
    """The Rhino's loads, timed. A load starts at its first tonne after the
    Rhino was empty and is timed when the Rhino is full; one unloaded before
    it was full, or joined part-way, is not a full load and is not timed."""

    def __init__(self, full=RHINO_FULL_T):
        self.full = int(full)
        self.loads = []          # seconds each full load took, oldest first
        self._last_t = None      # the Rhino's tonnes when last told
        self._start = None       # when the load under way had its first tonne
        self._first_t = 0        # the Rhino's tonnes then
        self._whole = False      # it began from an empty Rhino
        self._timed = False      # this load has been timed already
        self.session = ""        # the session these loads belong to

    def note(self, rhino_t, when):
        """What the Rhino holds now, and the time (seconds). None - the
        journal has not said - is ignored."""
        if rhino_t is None:
            return
        try:
            tonnes = max(0, int(rhino_t))
            when = float(when)
        except (TypeError, ValueError):
            return
        before = self._last_t
        self._last_t = tonnes
        if before is None:
            return
        if tonnes < before:
            # Unloaded, or lost: whatever was under way is over.
            self._start, self._timed = None, False
            return
        if tonnes > before and self._start is None:
            self._start, self._first_t = when, tonnes
            self._whole, self._timed = before == 0, False
        if (tonnes >= self.full and self._start is not None and self._whole
                and not self._timed):
            self.loads.append(max(0.0, when - self._start))
            self._timed = True

    def loads_timed(self):
        return len(self.loads)

    def last_load(self):
        """Seconds the newest full load took, or None."""
        return self.loads[-1] if self.loads else None

    def average(self):
        """Seconds a full load takes, over every load timed this session,
        or None."""
        return sum(self.loads) / len(self.loads) if self.loads else None

    def this_load(self, now):
        """(seconds since its first tonne, tonnes in the Rhino) for the load
        under way, or None."""
        if self._start is None or self._last_t is None:
            return None
        return max(0.0, float(now) - self._start), self._last_t

    def rate(self, now):
        """Tonnes an hour of the load under way, or None with too little to
        go on."""
        under = self.this_load(now)
        if under is None:
            return None
        elapsed, tonnes = under
        added = tonnes - self._first_t
        if added < RATE_MIN_T or elapsed < RATE_MIN_S:
            return None
        return added / elapsed * 3600.0


def to_now(run, now=None):
    """The session's row with its clock run on to `now`: the drive between
    deposits is still the session. Every figure that counts the session's
    hours - the cards, the timers, the overlay's lines - counts them off this
    one row, so none can be a few minutes older than another (1.202)."""
    if not run:
        return run
    now = _time.time() if now is None else float(now)
    stamp = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(now))
    if SV._epoch(stamp) > SV._epoch(run.get("ended")):
        run = dict(run, ended=stamp)
    return run


def too_early(run):
    """True while the session has run for under RATE_MIN_S: a rate an hour
    over a few seconds is not a figure to show. `run` is the session as
    to_now() gives it."""
    return not run or SV.session_hours(run) * 3600.0 < RATE_MIN_S


def t_hr_now(run, now=None):
    """The overlay's tonnes an hour: the t/hr card's figure, over the same
    hours (the session's clock run on to now), and None in the first minute
    (1.202). None for no session."""
    if not run:
        return None
    run = to_now(run, now)
    return None if too_early(run) else SV.tonnes_per_hour(run)


def session_rate(run, now=None):
    """Tonnes an hour over the whole session so far: tonnes refined divided
    by the time the session has been running (pauses left out), to `now` -
    the t/hr card's own figure, so the cards agree and do not swing with the
    last few minutes (1.202). None with too little to go on: under RATE_MIN_T
    tonnes or RATE_MIN_S seconds."""
    if not run:
        return None
    run = to_now(run, now)
    tonnes = sum(SV.unpack_counts(run.get("mined")).values())
    seconds = SV.session_hours(run) * 3600.0
    if tonnes < RATE_MIN_T or seconds < RATE_MIN_S:
        return None
    return SV.tonnes_per_hour(run) or None


EARLY = "  (too early for a time)"

# 1.204: at a rig, with room in it and in the Rhino, three minutes with no
# tonne is the refinery stopped, not a rate of nought: the rate holds at
# what it was at the last tonne and says paused.
STALL_S = 180.0
AT_RIG_M = 30.0
PAUSED = "  (paused)"


class RateHold:
    """Holds the rate through a stop in the refining. Told, with each look,
    the tonnes refined so far, the rate now, the distance to the nearest rig
    (None when not known) and whether there is room: it answers
    (rate to show, paused). Away from a rig a quiet spell is only a drive
    between deposits, and the live rate is shown as it always was."""

    def __init__(self):
        self.reset()

    def reset(self):
        self._tonnes = None
        self._at = None
        self._rate = None

    def step(self, now, tonnes, rate, rig_m, room):
        try:
            now, tonnes = float(now), float(tonnes)
        except (TypeError, ValueError):
            return rate, False
        if self._tonnes is None or tonnes != self._tonnes:
            self._tonnes, self._at = tonnes, now
            self._rate = rate if rate is not None else self._rate
            return rate, False
        if (rate is not None and self._rate is not None and now - self._at >= STALL_S
                and room and rig_m is not None and rig_m <= AT_RIG_M):
            return self._rate, True
        return rate, False


def clock_for(clock, session):
    """The load clock for this session (its start time, "" for none running):
    the one handed in while it is still that session's, a new one once
    another session has begun. A clock made before any session belongs to
    the first that starts; between sessions it is kept."""
    session = str(session or "")
    if clock is None or (session and clock.session and clock.session != session):
        clock = FillClock()
    if session and not clock.session:
        clock.session = session
    return clock


def span_text(seconds):
    """"24m", "3h 10m", "<1m"; "" for nothing."""
    try:
        seconds = float(seconds)
    except (TypeError, ValueError):
        return ""
    if seconds != seconds or seconds < 0:
        return ""
    if seconds < 30:
        return "<1m"
    # Half-up, and never "0m": Python's round() takes 30 s to nought and
    # 150 s to two minutes but 210 s to four (1.202).
    minutes = max(1, int(seconds / 60.0 + 0.5))
    if minutes < 60:
        return "%dm" % minutes
    return "%dh %02dm" % divmod(minutes, 60)


def _hours_to(tonnes, rate):
    try:
        rate = float(rate)
    except (TypeError, ValueError):
        return None
    return tonnes / rate * 3600.0 if rate > 0 else None


def rhino_text(rhino_t, rate, full=RHINO_FULL_T):
    """"in 11m  40/72 t", "FULL  72/72 t", "10/72 t" with no rate yet, or
    None when the journal has not said what the Rhino holds."""
    if rhino_t is None:
        return None
    held = max(0, int(rhino_t))
    if held >= full:
        return "FULL  %d/%d t" % (held, full)
    seconds = _hours_to(full - held, rate)
    if seconds is None:
        return "%d/%d t" % (held, full)
    return "in %s  %d/%d t" % (span_text(seconds), held, full)


def ship_text(card, rhino_t, rate):
    """When the ship will be full, from its hold card (shiphold.hold_card):
    "in 5h 00m  300/1227 t", "FULL with this load", "FULL", "FULL, 3 t will
    not fit" when the Rhino carries more than the ship has free (1.204), or
    what it holds with no rate yet. None when the hold or its capacity is not known."""
    if not card or not card.get("known") or not card.get("capacity"):
        return None
    tonnes, capacity = int(card.get("tonnes") or 0), int(card["capacity"])
    to_fill = capacity - tonnes - max(0, int(rhino_t or 0))
    over = max(0, int(rhino_t or 0)) - max(0, capacity - tonnes)
    if over > 0:
        return "FULL, %d t will not fit" % over
    if tonnes >= capacity:
        return "FULL"
    if to_fill <= 0:
        return "FULL with this load"
    seconds = _hours_to(to_fill, rate)
    if seconds is None:
        return "%d/%d t" % (tonnes, capacity)
    return "in %s  %d/%d t" % (span_text(seconds), tonnes, capacity)


def load_text(last, average, count):
    """The timed loads: "24m  avg 26m (3)", "24m" for one, None for none."""
    if last is None:
        return None
    if count <= 1 or average is None:
        return span_text(last)
    return "%s  avg %s (%d)" % (span_text(last), span_text(average), count)
