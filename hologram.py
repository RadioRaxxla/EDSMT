"""The hologram (1.202): a face that speaks when its voice does, and for a
voice that has no face a sign drawn after the game's own.

A voice's pack may carry a folder `hologram` of films, one for a recording:
`hologram/chatty/online-2.avif` is the face saying `chatty/online-2.wav`. A
film runs exactly as long as its recording, so the frame to show is found
from how far through the recording the player is - nothing else has to be
known about a film. A line joined from several recordings shows each one's
film in its turn. A line with no film - another voice, that voice without
its pack, a recording that has no film yet, or a joined line with a part
that has none - is shown as a sign: a short loop of line drawings after the
game's target hologram, its scanner or a comms portrait (sign_frames).
Never half a face.

Over either one the app draws a hologram's light: rows dimmed or left
see-through, a bright line sweeping over it now and then, a shimmer with
the odd dip, and a picture that is drawn in from the top when it comes up
and sinks away when it goes. A film may be shown in one colour (tint), as
the game shows a hologram. Which colours those are is the window's affair:
nothing here names one.

Plain logic, no window and no clock: every call is handed the time, so a
check can run a whole speech in no time at all. Pillow is imported only
where a picture is made ready, so this loads anywhere and the app runs
without it (the sign is then all that is shown).

The overlay is see-through by a colour key, not by true transparency: a
pixel is either the picture or exactly the key colour, nothing between.
keyed() makes that picture - scaled first, then keyed - so there is no
fringe of half-keyed colours. A stream page has real transparency and plays
the films as they are.
"""

import array
import collections
import functools
import io
import math
import os
import sys
import threading
import wave

# Inside a voice's own folder (voice/<name>/): the folder of its films, and
# what a film's name ends with. A sealed one has the seal after that.
FOLDER = "hologram"
FILM = ".avif"
SEALED = ".rrv"
RECORDING = ".wav"

# How often the picture is looked at again while a voice speaks. Nothing at
# all is done while no voice speaks.
FRAME_MS = 33
FADE_IN_S = 0.3
HOLD_S = 0.45
FADE_OUT_S = 0.5
# Sound is heard this long after the player says it has started.
LATENCY_MS = 60
# 1.204: that figure is a setting, judged by eye on the PC it runs on. Below
# nought shows the face ahead of the player's mark, for a screen that is
# itself slow to show it.
LATENCY_MIN_MS = -200
LATENCY_MAX_MS = 500
# The loudness of a recording is kept as one figure for each of these.
LEVEL_STEP_MS = 40
# A line the player never says it started, or never says it finished, is
# let go after this long: nothing holds the hologram up for ever.
START_WAIT_S = 8.0
END_GRACE_S = 1.5
UNKNOWN_LENGTH_S = 20.0
# A voice with no loudness to follow (Windows' own speech is not a
# recording) beats steadily: this many times a second, between these levels.
STEADY_HZ = 2.4
STEADY_LOW, STEADY_HIGH = 0.25, 0.7
# The light of the picture or the sign: this dim when silent, full at the
# loudest.
PULSE_LOW = 0.72

# A pixel with less alpha than this (0..255) is keyed out.
ALPHA_KEY = 96

# The hologram's own light. Rows of the picture are dimmed to this, one band
# in every period, and the bands move down a row every few frames.
SCAN_GAIN = 0.62
SCAN_EVERY = 2
SCAN_ROWS = 90          # about this many bands down a picture, whatever its size
# A bright line crosses the picture from top to bottom in SWEEP_S, once
# every SWEEP_EVERY_S.
SWEEP_EVERY_S = 4.0
SWEEP_S = 1.1
# The light is never quite steady, and now and then dips for a moment.
FLICKER_LOW = 0.8

# When the hologram shows (the setting "hologram_when"): whenever a voice
# speaks - in the ship and on foot too - or only while the overlay is up.
WHEN_VOICE, WHEN_OVERLAY = "voice", "overlay"
WHEN = (("Whenever a voice speaks", WHEN_VOICE), ("Only while the overlay is up", WHEN_OVERLAY))

# What stands for a voice that has no film (the setting "hologram_sign"),
# each after something of the game's own: a turning wireframe as the target
# panel shows one, the scanner's disc, a pilot's portrait as the comms panel
# shows one - or nothing, so only a voice with films is ever shown.
SIGN_TARGET, SIGN_SCANNER, SIGN_PORTRAIT, SIGN_NONE = "target", "scanner", "portrait", "none"
SIGNS = (("A target hologram", SIGN_TARGET), ("The scanner's disc", SIGN_SCANNER),
         ("A comms portrait", SIGN_PORTRAIT), ("Nothing: only a voice with films is shown", SIGN_NONE))
# The box round it (the setting "hologram_frame"): a panel like the game's
# comms panel with the voice's name in a bar across the top, the overlay's
# own card with the name under the picture, or no box and no name.
FRAME_CARD, FRAME_COMMS, FRAME_NONE = "card", "comms", "none"
FRAMES = (("Like the comms panel", FRAME_COMMS), ("A card with the voice's name", FRAME_CARD), ("No box", FRAME_NONE))
# A sign is a short loop of line drawings: this many a second.
SIGN_FPS = 12
# Which voices' target hologram is a station's solid and not a body's
# globe, and whose portrait wears a headset and not a helmet.
STATION_VOICES = ("flight_controller",)
HEADSET_VOICES = ("flight_controller", "on_air")
# A voice's name over the game is its own, in capitals; Windows' own speech
# is no one's voice.
CAPTIONS = {"windows": "COMMS"}

# Projector.frame's answer while a film's picture is not ready yet.
WAIT = "wait"
# How many frames past the one wanted are made ready.
AHEAD = 3


# -- loudness --------------------------------------------------------------------

def levels(sound, step_ms=LEVEL_STEP_MS):
    """(the loudness of a recording as one byte, 0..255, for each step,
    its length in ms) from a 16-bit wave file's bytes; (b"", 0) for anything
    else. Against the recording's own loudest moment, so a quiet voice
    moves as much as a loud one."""
    try:
        with wave.open(io.BytesIO(bytes(sound or b"")), "rb") as handle:
            rate, channels, width = handle.getframerate(), handle.getnchannels(), handle.getsampwidth()
            frames = handle.getnframes()
            raw = handle.readframes(frames)
    except (wave.Error, EOFError, OSError, ValueError, TypeError):
        return b"", 0
    if width != 2 or rate <= 0 or channels < 1 or not raw:
        return b"", 0
    view = array.array("h")
    view.frombytes(raw[:len(raw) - len(raw) % 2])
    if sys.byteorder == "big":
        view.byteswap()
    # Every few samples is plenty to see how loud a moment is.
    skip = channels * max(1, rate // 4000)
    per = max(1, int(rate * channels * step_ms / 1000.0))
    peaks = []
    for start in range(0, len(view), per):
        chunk = view[start:start + per:skip]
        peaks.append(max(max(chunk), -min(chunk)) if len(chunk) else 0)
    top = float(max(peaks) or 1) if peaks else 1.0
    out = bytes(min(255, int(round(255.0 * (peak / top) ** 0.6))) for peak in peaks)
    return out, int(round(1000.0 * frames / float(rate)))


def level_at(levels_, ms, step_ms=LEVEL_STEP_MS):
    """The loudness, 0..1, at `ms` into a recording: between two steps it
    moves smoothly from one to the other."""
    if not levels_ or ms < 0:
        return 0.0
    where_ = ms / float(step_ms)
    index = int(where_)
    if index >= len(levels_):
        return 0.0
    here = levels_[index]
    there = levels_[index + 1] if index + 1 < len(levels_) else 0
    return (here + (there - here) * (where_ - index)) / 255.0


def steady(seconds):
    """The level of a voice with no loudness to follow, `seconds` in."""
    wave_ = 0.5 - 0.5 * math.cos(2.0 * math.pi * STEADY_HZ * max(0.0, seconds))
    return STEADY_LOW + (STEADY_HIGH - STEADY_LOW) * wave_


def pulse(level):
    """How bright the picture or the sign is, PULSE_LOW..1, at a loudness."""
    return PULSE_LOW + (1.0 - PULSE_LOW) * min(1.0, max(0.0, float(level or 0.0)))


# -- the hologram's own light ------------------------------------------------------

def scan_period(height):
    """How many rows from one dimmed band to the next, in a picture this
    high: three at the least, more on a large screen so the bands are seen
    as bands."""
    return max(3, int(round(max(1, int(height)) / float(SCAN_ROWS))))


def scan_phase(index, height):
    """How far down its period the dimmed band sits for a film's frame
    `index`: it moves on a row every SCAN_EVERY frames."""
    return (max(0, int(index)) // SCAN_EVERY) % scan_period(height)


def scan_rows(height, phase):
    """Which rows of a picture this high are dimmed, the bands starting
    `phase` rows down."""
    height = max(1, int(height))
    period = scan_period(height)
    thick = max(1, period // 3)
    return [y for y in range(height) if (y - int(phase)) % period < thick]


def sweep(seconds):
    """Where the bright line is, 0 (top) to 1 (bottom), `seconds` after the
    picture came up; None while there is none."""
    at = max(0.0, float(seconds or 0.0)) % SWEEP_EVERY_S
    return at / SWEEP_S if at < SWEEP_S else None


def flicker(seconds):
    """How steady the light is, FLICKER_LOW..1, `seconds` after the picture
    came up: a slight shimmer all the time, and a dip for a moment every few
    seconds."""
    at = max(0.0, float(seconds or 0.0))
    shimmer = 0.985 + 0.015 * math.sin(2.0 * math.pi * 13.0 * at) * math.sin(2.0 * math.pi * 1.7 * at)
    dipped = (at % 3.1) > 3.04 or 1.30 < (at % 5.3) < 1.36
    return max(FLICKER_LOW, min(1.0, shimmer * (FLICKER_LOW if dipped else 1.0)))


def clean_when(value):
    """The setting for when the hologram shows, as one of the two it can
    be: anything else is "whenever a voice speaks"."""
    return value if value in (WHEN_VOICE, WHEN_OVERLAY) else WHEN_VOICE


def clean_sign(value):
    """The setting for what stands for a voice with no film, as one of the
    four it can be: anything else is the target hologram."""
    return value if value in (SIGN_TARGET, SIGN_SCANNER, SIGN_PORTRAIT, SIGN_NONE) else SIGN_TARGET


def clean_frame(value):
    """The setting for the box round the hologram, as one of the three it
    can be: anything else is the panel like the game's comms panel."""
    return value if value in (FRAME_CARD, FRAME_COMMS, FRAME_NONE) else FRAME_COMMS


def caption(theme):
    """The name shown with a voice: "SHIP COMPUTER" for "ship_computer"."""
    key = str(theme or "").strip().lower()
    return CAPTIONS.get(key) or key.replace("_", " ").upper()


def shine(alpha):
    """How bright the window is, 0..1, while the picture comes and goes: at
    full light by the time it is half drawn in, so the drawing-in is seen."""
    return min(1.0, 2.0 * max(0.0, float(alpha or 0.0)))


def reveal(alpha, rising):
    """(top, bottom) of the part of the picture that shows, each 0..1 of its
    height: coming up it is drawn in from the top down, going it sinks away
    from the top, and fully up it is all there."""
    solid = min(1.0, max(0.0, float(alpha or 0.0)))
    if solid >= 1.0:
        return 0.0, 1.0
    return (0.0, solid) if rising else (1.0 - solid, 1.0)


# -- which film goes with which recording ------------------------------------------

def recording_name(path, theme):
    """A recording's name as its film is filed under: its path inside the
    voice's own folder, with forward slashes, lower case and no seal -
    "chatty/online-2.wav". The file's own name when the folder is not in
    the path."""
    text = str(path or "").replace("\\", "/")
    if text.lower().endswith(SEALED):
        text = text[:-len(SEALED)]
    mark = "/voice/%s/" % str(theme or "").lower()
    at = text.lower().rfind(mark)
    return (text[at + len(mark):] if at >= 0 else text.rsplit("/", 1)[-1]).lower()


def films(folders, theme):
    """{recording name: its film's path} for a voice, from the first folder
    that holds any film of that voice: voice/<name>/hologram/a/b.avif (or
    that sealed) is the film of the recording "a/b.wav". {} when no folder
    has one."""
    for folder in folders or ():
        if not folder:
            continue
        base = os.path.join(folder, "voice", str(theme or ""), FOLDER)
        if not os.path.isdir(base):
            continue
        found = {}
        for root, _folders, names in os.walk(base):
            for name in sorted(names):
                inside = os.path.relpath(os.path.join(root, name), base).replace("\\", "/").lower()
                if inside.endswith(SEALED):
                    inside = inside[:-len(SEALED)]
                if inside.endswith(FILM):
                    found.setdefault(inside[:-len(FILM)] + RECORDING, os.path.join(root, name))
        if found:
            return found
    return {}


def film_for(book, path, theme):
    """(recording name, film's path) for a recording, or None. A recording
    made for a place (voice/<name>/srv/x.wav) has the film of x.wav when it
    has none of its own."""
    if not book:
        return None
    name = recording_name(path, theme)
    for known in (name, name.rsplit("/", 1)[-1]):
        if known in book:
            return known, book[known]
    return None


# One recording's turn in a line: from `start` to `end` ms of the line's
# words its film `path` is shown, beginning `offset` ms into a film that is
# `length` ms long. `name` is the recording's name, for a stream page.
Part = collections.namedtuple("Part", "start end name path offset length")


def plan(found, spans, gap_ms=None):
    """The Parts of a line, or None when it cannot be shown as films.

    `found` is film_for's answer for each recording of the line, `spans`
    (ms before its sound, ms of sound, ms in all) for each. `gap_ms` None
    is one recording played whole; a number is recordings joined, the
    silence at each one's ends taken off and that long between them."""
    found, spans = list(found or ()), list(spans or ())
    if not found or len(found) != len(spans) or any(item is None for item in found):
        return None
    if gap_ms is None and len(found) != 1:
        return None
    out, at = [], 0
    for (name, path), span in zip(found, spans):
        try:
            head, body, length = (int(value) for value in span)
        except (TypeError, ValueError):
            return None
        if gap_ms is None:
            head, body = 0, length
        if length <= 0 or body <= 0 or head < 0:
            return None
        out.append(Part(at, at + body, name, path, head, length))
        at += body + max(0, int(gap_ms or 0))
    return out


def where(parts, ms):
    """(film's path, how far through that film, 0..1) `ms` into a line's
    words: before the words its first film stands at its start, between two
    recordings the one just said stands at its end, and after the last it
    stays there. None for a line with no films."""
    if not parts:
        return None
    chosen = parts[0]
    for part in parts:
        if ms < part.start:
            break
        chosen = part
    into = min(max(0.0, ms - chosen.start), float(chosen.end - chosen.start))
    return chosen.path, min(1.0, (chosen.offset + into) / float(chosen.length))


# -- what is being said, and when ------------------------------------------------

class Line:
    """One line handed to the player: whose voice, how long, its loudness,
    its films (plan's answer, or None), and how far into the sound the words
    begin (`lead_ms`: a comm sound puts a moment of its own before the
    voice). `theme` None is a sound that is not a voice: it takes its turn
    and shows nothing."""

    __slots__ = ("theme", "ms", "lead_ms", "film", "levels", "sent", "started", "n")

    def __init__(self, theme=None, ms=0, lead_ms=0, film=None, levels_=b""):
        self.theme = theme
        self.ms = max(0, int(ms or 0))
        self.lead_ms = max(0, int(lead_ms or 0))
        self.film = film or None
        self.levels = levels_ or b""
        self.sent = None
        self.started = None
        self.n = 0


# What to show at a moment: whose voice; how solid the picture is (0..1);
# the film and how far through it (where's answer), or None for the sign;
# the loudness (0..1); whether sound is coming out; whether the picture is
# coming up or staying (False: going); seconds since it came up.
View = collections.namedtuple("View", "theme alpha film level speaking rising age")
NOTHING = View(None, 0.0, None, 0.0, False, False, 0.0)


def clean_latency(value):
    """The sound lag as whole milliseconds between LATENCY_MIN_MS and
    LATENCY_MAX_MS; LATENCY_MS for anything that is not a number."""
    try:
        ms = int(round(float(str(value).strip().lower().replace("ms", "").strip())))
    except (TypeError, ValueError, OverflowError):
        return LATENCY_MS
    return max(LATENCY_MIN_MS, min(LATENCY_MAX_MS, ms))


class Timeline:
    """What the hologram shows at a moment, from what the player is told to
    play and what it says back.

    The speaker calls sent(line, now) as it hands a line to the player, and
    started(now) and ended(now) as the player says each begins and ends -
    the player takes its lines one at a time, in order. view(now) is what to
    show. All of it may be called from any thread.

    The picture comes up as soon as a line is handed over (a face appears,
    then speaks), stays HOLD_S after the last line ends, then goes. A line
    the player never answers for is let go, so a player that says nothing -
    or has died - cannot hold the picture up."""

    def __init__(self):
        self._lock = threading.Lock()
        # 1.204: how long after the player's mark the sound is heard here.
        self.latency_ms = LATENCY_MS
        self._lines = collections.deque()
        self._alpha = 0.0
        self._seen = None
        self._up_since = None
        self._quiet_since = None
        self._theme = None
        self._rest = None
        self._count = 0
        # {voice name: {recording name: film's path}}, set by whoever loads
        # packs (films()).
        self.films = {}

    # -- told by the speaker ------------------------------------------------
    def films_for(self, theme, sources):
        """film_for's answer for each recording of a line, or None when the
        voice has no film for any one of them: the speaker measures the
        recordings (their spans) only when this is not None."""
        book = self.films.get(str(theme or "").lower()) if theme is not None else None
        sources = list(sources or ())
        if not book or not sources:
            return None
        found = [film_for(book, path, theme) for path in sources]
        return None if any(item is None for item in found) else found

    def line(self, theme, sound=None, sources=(), lead_ms=0, gap_ms=None, spans=None):
        """The Line for what is about to be played: `sound` is the wave
        file's bytes as played (None for words read out by Windows' own
        speech), `sources` the recordings it was made from and `spans` each
        one's (ms before its sound, ms of sound, ms in all) - without spans
        the line is shown as the sign. `gap_ms` None is one recording played
        as it is; a number is recordings joined, the silence at their ends
        taken off and that long between them."""
        if theme is None:
            return Line()
        found, length = levels(sound) if sound else (b"", 0)
        film = plan(self.films_for(theme, sources), spans, gap_ms) if spans else None
        return Line(theme, length, lead_ms, film, found)

    def sent(self, line, now):
        with self._lock:
            line.sent = now
            line.started = None
            if line.theme is not None:
                self._count += 1
                line.n = self._count
            self._lines.append(line)
            self._quiet_since = None

    def started(self, now):
        with self._lock:
            for line in self._lines:
                if line.started is None:
                    line.started = now + clean_latency(self.latency_ms) / 1000.0
                    break

    def ended(self, now):
        with self._lock:
            if self._lines:
                self._drop(now)

    def clear(self, now=None):
        """The player has gone: nothing is being said."""
        with self._lock:
            self._lines.clear()
            self._quiet_since = now

    # -- asked by the window ------------------------------------------------
    def _drop(self, now):
        line = self._lines.popleft()
        if line.theme is not None:
            self._theme = line.theme
            # What stays on show once it has been said: its last film, at
            # its end - or the sign.
            self._rest = where(line.film, float("inf"))
        if not self._lines:
            self._quiet_since = now

    def _expire(self, now):
        while self._lines:
            head = self._lines[0]
            if head.started is None:
                if now - (head.sent if head.sent is not None else now) <= START_WAIT_S:
                    return
            else:
                length = head.ms / 1000.0 if head.ms else UNKNOWN_LENGTH_S
                if now - head.started <= length + END_GRACE_S:
                    return
            self._drop(now)

    def busy(self, now):
        """True while there is anything to show or about to be: the window
        looks again only while this is true."""
        with self._lock:
            self._expire(now)
            return bool(self._lines) and any(line.theme is not None for line in self._lines) \
                or self._alpha > 0.0

    def view(self, now):
        """A View for this moment."""
        with self._lock:
            self._expire(now)
            # A first look, or a look after nothing was showing, counts as
            # one frame: the picture always comes up from nothing, however
            # long ago the last look was.
            if self._seen is None or self._alpha <= 0.0:
                step = FRAME_MS / 1000.0
                self._up_since = now
            else:
                step = min(1.0, max(0.0, now - self._seen))
            self._seen = now
            shown = [line for line in self._lines if line.theme is not None]
            head = self._lines[0] if self._lines else None
            rising = bool(shown)
            if shown:
                self._alpha = min(1.0, self._alpha + step / FADE_IN_S)
            elif self._alpha > 0.0:
                since = self._quiet_since if self._quiet_since is not None else now
                if now - since > HOLD_S:
                    self._alpha = max(0.0, self._alpha - step / FADE_OUT_S)
                else:
                    rising = True                 # held: still all there
            if self._alpha <= 0.0:
                return NOTHING
            age = max(0.0, now - (self._up_since if self._up_since is not None else now))
            if head is None or head.theme is None or head.started is None or now < head.started:
                if shown:
                    # Handed over and not heard yet: the face at the start
                    # of what it is about to say.
                    return View(shown[0].theme, self._alpha, where(shown[0].film, -1.0),
                                0.0, False, rising, age)
                return View(self._theme, self._alpha, self._rest, 0.0, False, rising, age)
            played_ms = (now - head.started) * 1000.0
            if head.levels:
                level = level_at(head.levels, played_ms)
            elif head.ms == 0:
                level = steady(played_ms / 1000.0)
            else:
                level = 0.0
            return View(head.theme, self._alpha, where(head.film, played_ms - head.lead_ms),
                        level, True, rising, age)

    def playing(self, now):
        """For something with a clock of its own (a stream page) to show the
        same thing: None when no voice has a line with the player, else the
        line at the front as plain values - "n" counts the lines up, so a
        new one can be told from the last; "since" is how many seconds ago
        its sound was first heard (negative: about to be; None: handed over,
        not started); "ms", "lead_ms", "film" (a list of [start, end,
        recording name, offset, length] in ms, [] for the sign), "levels"
        (bytes, one for each "step_ms")."""
        with self._lock:
            self._expire(now)
            if not any(line.theme is not None for line in self._lines):
                return None
            head = self._lines[0]
            if head.theme is None:
                # A sound that is not a voice is in front: the voice after
                # it is waiting its turn.
                head = next(line for line in self._lines if line.theme is not None)
                since = None
            else:
                since = None if head.started is None else now - head.started
            film = [[part.start, part.end, part.name, part.offset, part.length]
                    for part in head.film or ()]
            return {"n": head.n, "theme": head.theme, "since": since, "ms": head.ms,
                    "lead_ms": head.lead_ms, "film": film, "levels": bytes(head.levels),
                    "step_ms": LEVEL_STEP_MS}


# -- the pictures ----------------------------------------------------------------

def read_file(path, vault=None):
    """A hologram file's bytes - opened with `vault` when it is sealed - or
    None."""
    try:
        if str(path).lower().endswith(SEALED):
            return vault.read(path) if vault is not None else None
        with open(path, "rb") as handle:
            return handle.read()
    except (OSError, ValueError):
        return None


def fit(box_w, box_h, pic_w, pic_h):
    """(width, height, x, y): the picture as large as the box allows, its
    shape kept, in the middle of the box and standing on its bottom edge."""
    box_w, box_h = max(1, int(box_w)), max(1, int(box_h))
    pic_w, pic_h = max(1, int(pic_w)), max(1, int(pic_h))
    # In whole numbers: the side that fills the box is the box's, exactly.
    if box_w * pic_h <= box_h * pic_w:
        width, height = box_w, max(1, box_w * pic_h // pic_w)
    else:
        width, height = max(1, box_h * pic_w // pic_h), box_h
    return width, height, (box_w - width) // 2, box_h - height


def key_rgb(colour):
    """(r, g, b) of "#rrggbb"."""
    text = str(colour or "").lstrip("#")
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def scan_gain(size, phase):
    """A picture (RGB) to multiply a film's frame by: white, and SCAN_GAIN
    grey along the rows scan_rows names."""
    from PIL import Image
    width, height = max(1, int(size[0])), max(1, int(size[1]))
    dim = set(scan_rows(height, phase))
    low = int(round(255 * SCAN_GAIN))
    column = Image.frombytes("L", (1, height), bytes(low if y in dim else 255 for y in range(height)))
    band = column.resize((width, height), Image.NEAREST)
    return Image.merge("RGB", (band, band, band))


def keyed(picture, key, size, gain=None):
    """`picture` (RGBA) at `size`, for a window that is see-through by a
    colour key: an RGB picture in which every pixel is the picture's own
    colour or exactly `key`. Scaled first and keyed after, so no pixel is a
    mix of the two. A pixel that is nearly clear is shown darker, as light
    over the dark, never lighter. `gain` (scan_gain) dims the picture's own
    pixels and never touches the key."""
    from PIL import Image, ImageChops
    scaled = picture.resize(size, Image.LANCZOS) if picture.size != tuple(size) else picture
    red, green, blue, alpha = scaled.split()
    flat = Image.new("RGB", scaled.size, (0, 0, 0))
    flat.paste(Image.merge("RGB", (red, green, blue)), (0, 0), alpha)
    if gain is not None:
        flat = ImageChops.multiply(flat, gain)
    solid = alpha.point(lambda value: 255 if value >= ALPHA_KEY else 0)
    out = Image.new("RGB", scaled.size, tuple(key))
    out.paste(flat, (0, 0), solid)
    return out


# -- the signs: line drawings, in a square one unit across ---------------------------

def _spin(x, y, z, turn, tilt):
    """A point turned about the upright axis, then tipped towards the eye."""
    cos_t, sin_t = math.cos(turn), math.sin(turn)
    x, z = x * cos_t + z * sin_t, -x * sin_t + z * cos_t
    cos_i, sin_i = math.cos(tilt), math.sin(tilt)
    return x, y * cos_i - z * sin_i, y * sin_i + z * cos_i


def _flat(point):
    return round(0.5 + 0.46 * point[0], 4), round(0.5 - 0.46 * point[1], 4)


def _runs(points):
    """[(weight, line)] from points in space, in order: each stretch on the
    near side (weight 1, drawn bright) and on the far side (0, dim)."""
    out, run, side = [], [], None
    for point in points:
        near = 1 if point[2] >= 0 else 0
        run.append(_flat(point))
        if side is not None and near != side:
            out.append((side, tuple(run)))
            run = [run[-1]]
        side = near
    if len(run) > 1:
        out.append((side, tuple(run)))
    return out


def _globe(turn):
    """A body as the target panel draws one: its lines of latitude and
    longitude, turned `turn` radians."""
    tilt, lines = math.radians(22.0), []
    for lat in (-60, -30, 0, 30, 60):
        high, wide = math.sin(math.radians(lat)), math.cos(math.radians(lat))
        lines += _runs([_spin(wide * math.cos(a), high, wide * math.sin(a), turn, tilt)
                        for a in (2.0 * math.pi * i / 24 for i in range(25))])
    for k in range(8):
        lon = math.radians(45.0 * k)
        lines += _runs([_spin(math.cos(la) * math.cos(lon), math.sin(la), math.cos(la) * math.sin(lon), turn, tilt)
                        for la in (math.radians(-90.0 + 15.0 * i) for i in range(13))])
    return tuple(lines)


_SOLID = tuple(sorted(set(
    point for a in (-1, 1) for b in (-1, 1) for point in ((a, b, 0), (a, 0, b), (0, a, b)))))
_SOLID_EDGES = tuple((i, j) for i in range(len(_SOLID)) for j in range(i + 1, len(_SOLID))
                     if sum((p - q) ** 2 for p, q in zip(_SOLID[i], _SOLID[j])) == 2)


def _station(turn):
    """A station as the target panel draws one, as plain a solid as there
    is: twelve corners, eight triangles and six squares, turned `turn`."""
    tilt, size = math.radians(24.0), 0.98 / math.sqrt(2.0)
    corners = [_spin(x * size, y * size, z * size, turn, tilt) for x, y, z in _SOLID]
    return tuple((1 if corners[i][2] + corners[j][2] >= 0 else 0, (_flat(corners[i]), _flat(corners[j])))
                 for i, j in _SOLID_EDGES)


def _oval(cx, cy, rx, ry, start=0.0, end=360.0, steps=32):
    return tuple((round(cx + rx * math.cos(math.radians(start + (end - start) * i / steps)), 4),
                  round(cy + ry * math.sin(math.radians(start + (end - start) * i / steps)), 4))
                 for i in range(steps + 1))


def _scanner(step, steps):
    """The scanner's disc: its rings seen from above and behind, its
    spokes, the marker at its middle, three contacts on their stalks, and a
    ring going out from the middle - `step` of `steps` of the way."""
    cy, squash = 0.58, 0.40
    lines = [(0, _oval(0.5, cy, 0.46 * r, 0.46 * r * squash)) for r in (1.0 / 3, 2.0 / 3)]
    lines.append((1, _oval(0.5, cy, 0.46, 0.46 * squash)))
    for k in range(8):
        a = math.radians(22.5 + 45.0 * k)
        lines.append((0, tuple((round(0.5 + 0.46 * r * math.cos(a), 4), round(cy + 0.46 * r * squash * math.sin(a), 4))
                               for r in (1.0 / 3, 1.0))))
    lines.append((1, ((0.5, cy - 0.05), (0.468, cy + 0.022), (0.532, cy + 0.022), (0.5, cy - 0.05))))
    for r, angle, tall in ((0.55, 35.0, 0.17), (0.82, 150.0, 0.11), (0.42, 250.0, 0.22)):
        x = round(0.5 + 0.46 * r * math.cos(math.radians(angle)), 4)
        y = round(cy + 0.46 * r * squash * math.sin(math.radians(angle)), 4)
        top, half = round(y - tall, 4), 0.016
        lines.append((0, ((x, y), (x, top))))
        lines.append((1, ((x - half, top - half), (x + half, top - half), (x + half, top + half),
                          (x - half, top + half), (x - half, top - half))))
    out = (step + 1.0) / steps
    lines.append((1, _oval(0.5, cy, 0.46 * out, 0.46 * out * squash)))
    return tuple(lines)


def _portrait(headset):
    """A pilot's head and shoulders as the comms panel shows a portrait:
    in a helmet, or bare-headed in a headset. Nobody in particular."""
    shoulders = [
        (1, ((0.10, 0.98), (0.13, 0.80), (0.22, 0.725), (0.385, 0.665))),
        (1, ((0.90, 0.98), (0.87, 0.80), (0.78, 0.725), (0.615, 0.665))),
        (1, _oval(0.5, 0.645, 0.125, 0.034)),
        (0, ((0.30, 0.98), (0.335, 0.83), (0.5, 0.755), (0.665, 0.83), (0.70, 0.98))),
    ]
    if headset:
        head = [
            (1, _oval(0.5, 0.385, 0.165, 0.215)),
            (1, _oval(0.5, 0.36, 0.205, 0.255, 196.0, 344.0, 20)),
            (1, ((0.285, 0.33), (0.335, 0.33), (0.335, 0.465), (0.285, 0.465), (0.285, 0.33))),
            (1, ((0.665, 0.33), (0.715, 0.33), (0.715, 0.465), (0.665, 0.465), (0.665, 0.33))),
            (1, ((0.31, 0.465), (0.33, 0.535), (0.425, 0.552))),
            (1, ((0.425, 0.538), (0.455, 0.538), (0.455, 0.566), (0.425, 0.566), (0.425, 0.538))),
            (0, ((0.40, 0.672), (0.5, 0.75), (0.60, 0.672))),
        ]
    else:
        head = [
            (1, _oval(0.5, 0.36, 0.205, 0.245)),
            (1, _oval(0.5, 0.335, 0.165, 0.05, 180.0, 360.0, 14)
                + ((0.652, 0.41), (0.60, 0.455)) + _oval(0.5, 0.455, 0.10, 0.022, 0.0, 180.0, 8)
                + ((0.348, 0.41), (0.335, 0.335))),
            (0, ((0.5, 0.115), (0.5, 0.285))),
            (0, ((0.44, 0.50), (0.56, 0.50), (0.54, 0.565), (0.46, 0.565), (0.44, 0.50))),
            (0, ((0.335, 0.52), (0.36, 0.585), (0.42, 0.612))),
            (0, ((0.665, 0.52), (0.64, 0.585), (0.58, 0.612))),
        ]
    return tuple(head + shoulders)


@functools.lru_cache(maxsize=32)
def sign_frames(kind, theme):
    """The loop of line drawings that stands for a voice with no film: a
    tuple of frames, SIGN_FPS a second, each a tuple of (weight, line) -
    weight 1 drawn bright and 0 dim, a line a tuple of (x, y) in a square
    one unit across, y downwards. () for no sign."""
    kind, voice = clean_sign(kind), str(theme or "").lower()
    if kind == SIGN_NONE:
        return ()
    if kind == SIGN_SCANNER:
        return tuple(_scanner(step, 18) for step in range(18))
    if kind == SIGN_PORTRAIT:
        return (_portrait(voice in HEADSET_VOICES),)
    if voice in STATION_VOICES:
        return tuple(_station(math.radians(90.0) * step / 96) for step in range(96))
    return tuple(_globe(math.radians(45.0) * step / 48) for step in range(48))


def sign_at(kind, theme, seconds):
    """(which frame of the loop, the frame) `seconds` after the picture
    came up; (0, ()) for no sign."""
    frames = sign_frames(kind, theme)
    if not frames:
        return 0, ()
    index = int(max(0.0, float(seconds or 0.0)) * SIGN_FPS) % len(frames)
    return index, frames[index]


def sign_most(kind, theme):
    """The most lines any frame of a sign's loop has: how many the window
    keeps ready."""
    return max((len(frame) for frame in sign_frames(kind, theme)), default=0)


def tint(picture, colour):
    """`picture` (RGBA) in one colour, as the game shows a hologram: its
    light and dark kept, dark to that colour to nearly white, its clear
    parts as clear as they were."""
    from PIL import ImageOps
    red, green, blue = (int(value) for value in tuple(colour)[:3])
    pale = tuple(int(value + (255 - value) * 0.7) for value in (red, green, blue))
    alpha = picture.getchannel("A")
    out = ImageOps.colorize(ImageOps.grayscale(picture.convert("RGB")), (0, 0, 0), pale, mid=(red, green, blue))
    out = out.convert("RGBA")
    out.putalpha(alpha)
    return out


class Projector:
    """The frames of films, made ready away from the window's thread.

    The window asks frame(path, part, size, key, colour) many times a second
    (`colour` None is the film in its own colours; an (r, g, b) is the film
    in that one colour, tint()) and is answered at once: (picture, x, y) - the film's frame for that moment,
    scaled to the box, keyed and with its scan rows, and where it sits in
    the box; WAIT while the first picture of a film is still being made; or
    None for a film that cannot be shown (the window draws the sign).

    One thread of its own opens the film and keeps a few frames ahead of
    the one asked for; it sleeps while nothing is asked. With
    threaded=False the work is done inside frame() instead."""

    def __init__(self, read=None, threaded=True):
        self.read = read or read_file
        self._threaded = bool(threaded)
        self._cond = threading.Condition()
        self._asks = 0
        self._job = None            # (path, (width, height), key, colour) asked for
        self._part = 0.0
        self._made_for = None       # the job the frames below belong to
        self._frames = 0
        self._ready = {}            # {frame index: picture}
        self._at = (0, 0)
        self._last = None           # (job, answer) last given
        self._bad = set()           # films that would not open
        self._thread = None
        self._closed = False
        # The worker's own: the open film, its fitted size, its scan rows.
        self._film = None
        self._fit = (1, 1)
        self._gains = {}
        self.made = 0               # frames made so far, for a check

    # -- asked by the window --------------------------------------------------
    def frame(self, path, part, size, key, colour=None):
        if not path or path in self._bad:
            return None
        job = (path, (max(1, int(size[0])), max(1, int(size[1]))), tuple(key),
               tuple(colour) if colour else None)
        with self._cond:
            self._job = job
            self._part = min(1.0, max(0.0, float(part or 0.0)))
            self._asks += 1
            if self._threaded:
                if self._thread is None and not self._closed:
                    self._thread = threading.Thread(target=self._run, name="hologram", daemon=True)
                    self._thread.start()
                self._cond.notify_all()
        if not self._threaded:
            self._work()
        with self._cond:
            if path in self._bad:
                return None
            if self._made_for == job and self._frames:
                target = min(self._frames - 1, int(self._part * self._frames))
                best = max((index for index in self._ready if index <= target), default=None)
                if best is not None:
                    answer = (self._ready[best], self._at[0], self._at[1])
                    self._last = (job, answer)
                    return answer
            # Not made yet: the frame shown last stays, if it was this film
            # at this size.
            if self._last is not None and self._last[0] == job:
                return self._last[1]
            return WAIT

    def clear(self):
        """Nothing is being shown: let the film and its pictures go."""
        with self._cond:
            self._job = None
            self._made_for = None
            self._ready = {}
            self._last = None
            self._asks += 1
            self._cond.notify_all()

    def stop(self):
        with self._cond:
            self._closed = True
            self._cond.notify_all()
            thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(1.0)

    # -- the work ---------------------------------------------------------------
    def _run(self):
        seen = -1
        while True:
            with self._cond:
                while not self._closed and self._asks == seen:
                    self._cond.wait(1.0)
                if self._closed:
                    return
                seen = self._asks
            self._work()

    def _work(self):
        try:
            while self._step():
                pass
        except Exception:
            # A film that breaks while it is read is not shown again: the
            # ring is, and nothing is ever raised over the game.
            with self._cond:
                if self._job is not None:
                    self._bad.add(self._job[0])
                self._ready = {}
            self._film = None

    def _step(self):
        """Make one frame ready. False when there is nothing left to make
        for what is asked now."""
        with self._cond:
            job, part = self._job, self._part
        if job is None:
            self._film = None
            return False
        if self._film is None or self._film[0] != job:
            self._open(job)
        image = self._film[1]
        with self._cond:
            if self._job != job:
                return True                       # asked for another meanwhile
            target = min(self._frames - 1, int(part * self._frames))
            for old in [index for index in self._ready if index < target - 1]:
                del self._ready[old]
            wanted = next((index for index in range(target, min(self._frames, target + 1 + AHEAD))
                           if index not in self._ready), None)
        if wanted is None:
            return False
        image.seek(wanted)
        image.load()
        phase = scan_phase(wanted, self._fit[1])
        gain = self._gains.get(phase)
        if gain is None:
            gain = self._gains[phase] = scan_gain(self._fit, phase)
        picture = image.convert("RGBA")
        if job[3]:
            picture = tint(picture, job[3])
        picture = keyed(picture, job[2], self._fit, gain)
        with self._cond:
            if self._made_for == job:
                self._ready[wanted] = picture
                self.made += 1
        return True

    def _open(self, job):
        from PIL import Image
        path, size = job[0], job[1]
        data = self.read(path)
        if not data:
            raise ValueError("no film")
        image = Image.open(io.BytesIO(data))
        frames = max(1, int(getattr(image, "n_frames", 1) or 1))
        width, height, x, y = fit(size[0], size[1], *image.size)
        self._film = (job, image)
        self._fit = (width, height)
        self._gains = {}
        with self._cond:
            self._made_for = job
            self._frames = frames
            self._ready = {}
            self._at = (x, y)
