"""Work the app does again only when something it depends on has changed.

1.202: the tick drew the map and every overlay box from scratch about every
700 ms, whether or not anything had moved - the commander parked at a rig
with the journal quiet cost a third of a core. This module holds the small
pure pieces that let a draw be skipped:

  signature()   one number for a set of values, equal while they are equal
  Unchanged     "I drew this already": same signature, and not stale
  stamp()       the few numbers that say a survey picture is still right
  Measured      how wide a piece of text is, asked of the toolkit once
  SlowTick      one line in the log when a tick was slow, at most once a minute

Nothing here touches Tk or the files.
"""
import time

# A box that has not changed is still drawn again this often, whatever its
# signature says: a safety net for anything the signature does not see.
MAX_AGE_S = 8.0

# A tick slower than this is worth one line in the log (1.202).
SLOW_TICK_S = 0.25
SLOW_LOG_EVERY_S = 60.0


def signature(*parts):
    """One value for `parts`, equal for equal contents. Taken from the text
    of the values, not from what they are: a dictionary changed in place
    reads as changed, which a comparison with the same dictionary would not.
    An object with no text of its own differs every time, which only costs a
    draw."""
    return hash(repr(tuple(_short(part) for part in parts)))


def _short(part):
    """A picture that carries the stamp of what it was worked out from stands
    for itself by that stamp: the survey picture holds thousands of points,
    and its text was the dearest thing in the tick."""
    if isinstance(part, dict) and "picture_stamp" in part:
        return part["picture_stamp"]
    return part


class Texts:
    """The values one draw is given, each turned into its number once however
    many boxes ask: six boxes on a screen would otherwise print the same
    thousand finds six times to tell whether they had changed."""

    def __init__(self, values):
        self.values = values
        self._numbers = {}

    def names(self):
        return tuple(self.values)

    def get(self, name):
        number = self._numbers.get(name)
        if number is None:
            number = self._numbers[name] = hash(repr(_short(self.values.get(name))))
        return number


class Unchanged:
    """Whether a thing was drawn already with exactly this."""

    def __init__(self, max_age=MAX_AGE_S):
        self.max_age = max_age
        self.sig = None
        self.at = 0.0

    def same(self, sig, now=None):
        now = time.monotonic() if now is None else now
        return self.sig is not None and sig == self.sig and now - self.at < self.max_age

    def drawn(self, sig, now=None):
        self.sig = sig
        self.at = time.monotonic() if now is None else now

    def forget(self):
        self.sig = None


class Measured:
    """How wide a piece of text is in one font, asked once for each piece
    (1.204). The tab strip and the status strip measured every word again on
    each draw - and they are drawn again on every change of the window's
    size and every move of the mouse from one tab to the next. `measure` is
    the font's own; the answers are kept for as long as this is, so one of
    these belongs to one font that does not change."""

    def __init__(self, measure, most=4000):
        self.measure = measure
        self.most = most
        self.widths = {}

    def __call__(self, text):
        width = self.widths.get(text)
        if width is None:
            if len(self.widths) >= self.most:
                self.widths.clear()
            width = self.widths[text] = self.measure(text)
        return width


def stamp(cmap, centre, radius, wing=()):
    """What a survey picture is worked out from: the coverage map's points,
    centre, border and scan, where the commander is, and the wing's ground."""
    points = cmap.points
    return (id(cmap), len(points), points[-1] if points else None,
            cmap.centre, cmap.border_m, cmap.scan_m, cmap._version,
            centre, radius, wing)


class Laps:
    """How long each named stage of one tick took."""

    def __init__(self, first, clock=time.perf_counter):
        self.clock = clock
        self.began = self.mark = clock()
        self.name = first
        self.times = {}

    def enter(self, name):
        """Close the stage under way and start `name`; returns `name`."""
        now = self.clock()
        self.times[self.name] = self.times.get(self.name, 0.0) + (now - self.mark)
        self.name, self.mark = name, now
        return name

    def done(self):
        """(seconds in all, {stage: seconds}) with the last stage closed."""
        self.enter(self.name)
        return self.clock() - self.began, self.times


class SlowTick:
    """Names the slowest stage of a tick that took too long, once a minute at
    most."""

    def __init__(self, limit=SLOW_TICK_S, every=SLOW_LOG_EVERY_S):
        self.limit = limit
        self.every = every
        self.last = None

    def line(self, total_s, stages, now=None):
        """The line to write, or None. `stages` maps a stage's name to the
        seconds it took."""
        now = time.monotonic() if now is None else now
        if total_s < self.limit:
            return None
        if self.last is not None and now - self.last < self.every:
            return None
        self.last = now
        if stages:
            name = max(stages, key=lambda key: stages[key])
            worst = "slowest stage %s, %d ms" % (name, round(stages[name] * 1000))
        else:
            worst = "no stage timed"
        return "Slow tick: %d ms; %s." % (round(total_s * 1000), worst)
