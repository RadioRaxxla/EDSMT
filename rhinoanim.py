"""A little Rhino that drives across a strip and puts two rigs down.

Everything here is numbers: `frame` gives the shapes for one moment, and the
window draws them. `Taps` says when the version has been clicked enough
times, close enough together, to have been meant.

A shape is (kind, points, colour name, width): "poly" is filled, "oval" is a
filled box, "line" is drawn `width` wide.
"""
import math

HEIGHT = 92             # the strip, in pixels before scaling
FRAME_MS = 40
GROUND = 76             # where the wheels touch
WHEEL = 9
HALF = 52               # half the Rhino's length, with room to spare
TAPS, TAPS_WITHIN_S = 5, 3.0

# What happens and for how long: drive to the first place, put a rig down,
# drive to the second, put one down, drive off, and a moment of rigs working.
LEGS = (("drive", 2.4), ("drop", 1.2), ("drive", 1.9), ("drop", 1.2),
        ("drive", 2.2), ("rest", 1.0))
DURATION = sum(seconds for _what, seconds in LEGS)


class Taps:
    """Counts clicks. `tap` is True on the last of TAPS made within
    TAPS_WITHIN_S seconds, and the count starts again."""

    def __init__(self, needed=TAPS, within_s=TAPS_WITHIN_S):
        self.needed, self.within_s, self.times = needed, within_s, []

    def tap(self, now):
        self.times = [t for t in self.times if 0 <= now - t <= self.within_s] + [now]
        if len(self.times) < self.needed:
            return False
        self.times = []
        return True


def _ease(part):
    part = max(0.0, min(1.0, part))
    return part * part * (3.0 - 2.0 * part)


def stops(width):
    """Where the Rhino's middle is at each stand-still: before it comes on,
    at the first rig, at the second, and gone."""
    width = max(200.0, float(width))
    return (-HALF - 10.0, width * 0.38, width * 0.72, width + HALF + 10.0)


def state(t, width):
    """Where things are at `t` seconds: the Rhino's x, whether it is moving,
    and each rig as (x, how far down it is 0 to 1, seconds it has worked)."""
    places = stops(width)
    x, moving, at, rigs, begun = places[0], False, 0, [], 0.0
    for what, seconds in LEGS:
        if t < begun:
            break
        part = (t - begun) / seconds
        if what == "drive":
            x = places[at] + (places[at + 1] - places[at]) * _ease(part)
            moving = part < 1.0
            at += 1
        elif what == "drop":
            rigs.append((places[at] - HALF - 10.0, _ease(part * 1.4),
                         max(0.0, t - begun - seconds * 0.75)))
        begun += seconds
    return {"x": x, "moving": moving, "rigs": rigs, "done": t >= DURATION}


def _rig(x, down, worked):
    """One rig: three legs, a body, a drill that turns and a lamp."""
    y = GROUND - 26 - (1.0 - down) * 16
    leg = 12 * down
    bob = math.sin(worked * 16.0) * 1.5 if worked else 0.0
    out = [("line", [x - 6, y + 12, x - 6 - leg * 0.6, y + 14 + leg], "metal", 2),
           ("line", [x + 6, y + 12, x + 6 + leg * 0.6, y + 14 + leg], "metal", 2),
           ("line", [x, y + 12, x, y + 14 + leg + bob], "lamp", 3),
           ("poly", [x - 9, y + 13, x - 7, y, x + 7, y, x + 9, y + 13], "rig", 1),
           ("line", [x, y, x, y - 8], "metal", 2)]
    lit = worked and int(worked * 4) % 2 == 0
    out.append(("oval", [x - 2.5, y - 12, x + 2.5, y - 7], "lit" if lit else "metal", 1))
    if worked:
        for n in range(3):
            age = (worked * 1.6 + n / 3.0) % 1.0
            side = -1 if n % 2 else 1
            px, py = x + side * (4 + age * 13), GROUND - 2 - math.sin(age * math.pi) * 8
            out.append(("oval", [px - 1.5, py - 1.5, px + 1.5, py + 1.5], "dust", 1))
    return out


def _wheel(x, y, turn, colour):
    out = [("oval", [x - WHEEL, y - WHEEL, x + WHEEL, y + WHEEL], colour, 1),
           ("oval", [x - 4, y - 4, x + 4, y + 4], "metal", 1)]
    for n in range(3):
        a = turn + n * math.tau / 3.0
        out.append(("line", [x, y, x + math.cos(a) * 7, y + math.sin(a) * 7], "metal", 1))
    return out


def _rhino(x, moving, t, carrying):
    """The Rhino from its right side: six wheels, the cab in front with its
    horn, and the rigs it still carries on the deck behind."""
    hop = math.sin(t * 17.0) * 1.2 if moving else 0.0
    turn = x / float(WHEEL)
    out = []
    for dx in (-29, 1, 31):                       # the far three
        out.append(("oval", [x + dx - WHEEL + 5, GROUND - 2 * WHEEL - 3,
                             x + dx + WHEEL + 5, GROUND - 3], "far", 1))
    y = GROUND - 14 + hop
    for n in range(carrying):
        rx = x - 34 + n * 17
        out += [("poly", [rx - 6, y - 14, rx - 4, y - 24, rx + 4, y - 24, rx + 6, y - 14], "rig", 1),
                ("line", [rx, y - 24, rx, y - 29], "metal", 2)]
    out += [
        ("poly", [x - 46, y - 2, x - 46, y - 14, x + 8, y - 14, x + 14, y - 29,
                  x + 33, y - 29, x + 45, y - 13, x + 48, y - 2], "hull", 1),
        ("poly", [x + 17, y - 15, x + 20, y - 26, x + 31, y - 26, x + 39, y - 15], "glass", 1),
        ("poly", [x + 43, y - 13, x + 55, y - 25, x + 48, y - 8], "horn", 1),
        ("line", [x - 46, y - 8, x + 12, y - 8], "trim", 2),
        ("line", [x + 14, y - 29, x + 10, y - 38], "metal", 1),
        ("oval", [x + 44, y - 8, x + 49, y - 3], "lit", 1)]
    for dx in (-32, -2, 28):                      # the near three
        out += _wheel(x + dx, GROUND - WHEEL, turn, "tyre")
    if moving:
        for n in range(5):
            age = (t * 1.9 + n / 5.0) % 1.0
            px, py, r = x - 46 - age * 26, GROUND - 3 - age * (6 + n * 2), 1.5 + age * 3
            out.append(("oval", [px - r, py - r, px + r, py + r], "dust", 1))
    return out


def frame(t, width):
    """Every shape at `t` seconds on a strip `width` wide, back to front.
    An empty list once it is over."""
    now = state(t, width)
    if t < 0 or now["done"]:
        return []
    out = [("line", [0, GROUND, width, GROUND], "ground", 2)]
    for n in range(int(width // 46) + 1):         # stones, the same every time
        sx = n * 46 + (n * 29) % 31
        out.append(("line", [sx, GROUND + 5 + n % 3 * 3, sx + 5 + n % 4 * 2,
                             GROUND + 5 + n % 3 * 3], "ground", 1))
    for rig in now["rigs"]:
        out += _rig(*rig)
    return out + _rhino(now["x"], now["moving"], t, 2 - len(now["rigs"]))
