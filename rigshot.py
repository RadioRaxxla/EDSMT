"""Planning rigs from a picture of the deposit, taken from overhead.

The deposit is found in the picture, the picture is given a scale from the
Rhino in it, and the rigs are laid out on what was found. With where the
Rhino stood and which way it faced, every rig also has a latitude and a
longitude, so the plan can be driven to like one traced from the Rhino.

Pure working: no window and no picture library. The picture comes in as a
grid of colours; everything here is measured in that grid's own squares
(x across, y down) until the layout itself, which is in metres.
"""

import json
import math
import os
import time

import riglayout as RL
import rigplan as RP

# The Rhino's length from nose to tail, for the scale. A setting, because
# it is a measured figure and a better one must not need a new build.
RHINO_LENGTH_M = 12.2
RHINO_LENGTH_MIN_M = 5.0
RHINO_LENGTH_MAX_M = 30.0
LOAD = 6                    # rigs one Rhino has out at a time
GAP_SQUARES = 2             # a break this wide in a deposit's edge is closed
TOLERANCE = 40              # how loosely a colour is matched, 0 to 100
BRUSH_SQUARES = 4
SIMPLIFY_SQUARES = 1.0
PLAN_VERSION = 1
PLAN_SUFFIX = ".rigplan.json"
SHAPE_LEAST_SQUARES = 2.0   # a keep-out shape smaller than this is a slip of the hand
BY_HAND_SLACK = 0.5         # a line drawn by hand is thinned to within this
CORNER_REACH = 3.0          # how near a corner or an edge a press has to be
EDGE_LEAST_SQUARES = 4.0    # an edge pulled flatter than this is refused
NOTE_KEYS = ("commodity", "amount", "density")
NOTE_MOST = 60


def note_text(value):
    """A note as it is kept: one short line of plain text."""
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, float) and value != value:
        return ""
    if not isinstance(value, (str, int, float)):
        return ""
    return " ".join(str(value).split())[:NOTE_MOST]


def _to_segment(x, y, a, b):
    """How far (x, y) is from the line from a to b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy)
                                             / length))
    return math.hypot(x - (a[0] + t * dx), y - (a[1] + t * dy))


# -- the grid ---------------------------------------------------------------------

class Mask:
    """Which squares of the picture are deposit."""

    def __init__(self, width, height, cells=None):
        self.width, self.height = int(width), int(height)
        size = self.width * self.height
        self.cells = bytearray(cells) if cells is not None else bytearray(size)
        if len(self.cells) != size:
            raise ValueError("a mask of %d squares for a %d x %d picture"
                             % (len(self.cells), self.width, self.height))

    def get(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.cells[y * self.width + x]
        return 0

    def count(self):
        return sum(self.cells)

    def copy(self):
        return Mask(self.width, self.height, self.cells)

    def paint(self, x, y, radius, on=True):
        """A round dab at (x, y): deposit, or not."""
        radius = max(0.5, float(radius))
        value = 1 if on else 0
        for j in range(max(0, int(y - radius)), min(self.height, int(y + radius) + 1)):
            for i in range(max(0, int(x - radius)), min(self.width, int(x + radius) + 1)):
                if (i - x) ** 2 + (j - y) ** 2 <= radius * radius:
                    self.cells[j * self.width + i] = value


def _grow(mask, steps, value):
    """Squares beside a `value` square become `value`, `steps` times."""
    width, height = mask.width, mask.height
    cells = mask.cells
    for _ in range(int(steps)):
        new = bytearray(cells)
        for j in range(height):
            row = j * width
            for i in range(width):
                k = row + i
                if cells[k] == value:
                    continue
                if (i > 0 and cells[k - 1] == value) or \
                        (i < width - 1 and cells[k + 1] == value) or \
                        (j > 0 and cells[k - width] == value) or \
                        (j < height - 1 and cells[k + width] == value):
                    new[k] = value
        cells = new
    return Mask(width, height, cells)


def _flood(width, height, open_at, starts):
    """Every square reachable from `starts` through squares `open_at` says
    are open, stepping up, down, left and right."""
    seen = bytearray(width * height)
    stack = []
    for x, y in starts:
        if 0 <= x < width and 0 <= y < height:
            k = y * width + x
            if open_at[k] and not seen[k]:
                seen[k] = 1
                stack.append(k)
    while stack:
        k = stack.pop()
        x = k % width
        for step, fine in ((-1, x > 0), (1, x < width - 1),
                           (-width, k >= width), (width, k < width * (height - 1))):
            n = k + step
            if fine and open_at[n] and not seen[n]:
                seen[n] = 1
                stack.append(n)
    return seen


def enclosed(mask, gap=GAP_SQUARES):
    """The mask with everything it surrounds filled in, so a deposit drawn
    only as a rim becomes the whole deposit. A break in the rim up to `gap`
    squares wide is closed first."""
    width, height = mask.width, mask.height
    shut = _grow(mask, gap, 1) if gap else mask
    open_at = bytearray(0 if c else 1 for c in shut.cells)
    border = [(x, y) for x in range(width) for y in (0, height - 1)]
    border += [(x, y) for y in range(height) for x in (0, width - 1)]
    outside = _flood(width, height, open_at, border)
    filled = Mask(width, height, bytearray(0 if c else 1 for c in outside))
    return _grow(filled, gap, 0) if gap else filled


def piece_at(mask, x, y, reach=12):
    """The one joined-up piece of the mask at (x, y), or the nearest piece
    within `reach` squares, or an empty mask."""
    x, y = int(round(x)), int(round(y))
    start = None
    if mask.get(x, y):
        start = (x, y)
    else:
        best = None
        for j in range(y - reach, y + reach + 1):
            for i in range(x - reach, x + reach + 1):
                if mask.get(i, j):
                    away = (i - x) ** 2 + (j - y) ** 2
                    if best is None or away < best[0]:
                        best = (away, (i, j))
        start = best[1] if best else None
    if start is None:
        return Mask(mask.width, mask.height)
    return Mask(mask.width, mask.height,
                _flood(mask.width, mask.height, mask.cells, [start]))


def biggest_piece(mask):
    """The largest joined-up piece of the mask."""
    width, height = mask.width, mask.height
    left = bytearray(mask.cells)
    best, best_size = None, 0
    for k in range(width * height):
        if not left[k]:
            continue
        piece = _flood(width, height, left, [(k % width, k // width)])
        size = sum(piece)
        for n in range(width * height):
            if piece[n]:
                left[n] = 0
        if size > best_size:
            best, best_size = piece, size
    return Mask(width, height, best) if best else Mask(width, height)


_RING = ((-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1))


def edge_of(mask):
    """The outer edge of the mask's first piece, as the squares along it in
    order: [(x, y), ...]. Holes are not followed."""
    width = mask.width
    start = None
    for k, value in enumerate(mask.cells):
        if value:
            start = (k % width, k // width)
            break
    if start is None:
        return []
    points, here, back = [start], start, 0
    limit = 4 * len(mask.cells) + 8
    while len(points) < limit:
        found = None
        for step in range(1, 9):
            way = (back + step) % 8
            nx, ny = here[0] + _RING[way][0], here[1] + _RING[way][1]
            if mask.get(nx, ny):
                before = (back + step - 1) % 8
                px, py = here[0] + _RING[before][0], here[1] + _RING[before][1]
                back = _RING.index((px - nx, py - ny))
                found = (nx, ny)
                break
        if found is None or found == start:
            break
        points.append(found)
        here = found
    return points


def simplify(points, slack=SIMPLIFY_SQUARES):
    """The same closed line with fewer corners, never more than `slack`
    from the one given."""
    points = list(points)
    if len(points) < 4:
        return points
    # Cut the loop at its two furthest-apart corners and thin each half.
    first = 0
    far = max(range(len(points)), key=lambda i: (points[i][0] - points[0][0]) ** 2
              + (points[i][1] - points[0][1]) ** 2)
    halves = (points[first:far + 1], points[far:] + [points[0]])
    out = []
    for half in halves:
        keep = [False] * len(half)
        keep[0] = keep[-1] = True
        stack = [(0, len(half) - 1)]
        while stack:
            a, b = stack.pop()
            if b <= a + 1:
                continue
            ax, ay = half[a]
            bx, by = half[b]
            length = math.hypot(bx - ax, by - ay)
            worst, at = -1.0, None
            for i in range(a + 1, b):
                px, py = half[i]
                if length == 0:
                    away = math.hypot(px - ax, py - ay)
                else:
                    away = abs((bx - ax) * (ay - py) - (ax - px) * (by - ay)) / length
                if away > worst:
                    worst, at = away, i
            if worst > slack:
                keep[at] = True
                stack.append((a, at))
                stack.append((at, b))
        out.extend(p for p, k in zip(half[:-1], keep[:-1]) if k)
    return out


def from_outline(width, height, points):
    """A mask of everything inside a line drawn by hand."""
    mask = Mask(width, height)
    points = [(float(x), float(y)) for x, y in points or ()]
    count = len(points)
    if count < 3:
        return mask
    for j in range(mask.height):
        y = j + 0.0001
        cuts = []
        for i in range(count):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % count]
            if (y1 > y) != (y2 > y):
                cuts.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        cuts.sort()
        for a, b in zip(cuts[0::2], cuts[1::2]):
            for i in range(max(0, int(math.ceil(a))), min(mask.width - 1, int(b)) + 1):
                mask.cells[j * mask.width + i] = 1
    return mask


# -- finding the deposit by its colour ------------------------------------------

def _hue_gap(a, b):
    gap = abs(int(a) - int(b)) % 256
    return min(gap, 256 - gap)


def sample(colours, width, height, x, y, reach=2):
    """The middle colour of the squares round (x, y): (hue, strength,
    brightness), each 0 to 255."""
    got = []
    for j in range(int(y) - reach, int(y) + reach + 1):
        for i in range(int(x) - reach, int(x) + reach + 1):
            if 0 <= i < width and 0 <= j < height:
                k = 3 * (j * width + i)
                got.append((colours[k], colours[k + 1], colours[k + 2]))
    if not got:
        return None
    got.sort(key=lambda c: c[1])
    return got[len(got) // 2]


def colour_mask(colours, width, height, like, tolerance=TOLERANCE):
    """Every square whose colour is like `like`. `colours` is hue,
    strength, brightness for each square in turn; the brightness is mostly
    left out of it, so a deposit half in shadow is still one deposit."""
    tolerance = max(0.0, min(100.0, float(tolerance)))
    hue, strength, _bright = like
    hue_reach = 4 + tolerance * 0.32
    least = max(24.0, strength * (0.8 - tolerance / 180.0))
    cells = bytearray(width * height)
    for k in range(width * height):
        n = 3 * k
        if colours[n + 1] >= least and colours[n + 2] >= 28 and \
                _hue_gap(colours[n], hue) <= hue_reach:
            cells[k] = 1
    return Mask(width, height, cells)


TOO_MUCH = 0.6              # more of the picture than this is the ground, not a deposit


def _rim_colour(colours, width, height, x, y, like):
    """The colour of the line round the place clicked: looking out eight
    ways from it for the first square of a clearly stronger, different
    colour, and taking the middle one of those found."""
    found = []
    for dx, dy in _RING:
        i, j = int(x), int(y)
        while 0 <= i < width and 0 <= j < height:
            k = 3 * (j * width + i)
            if colours[k + 1] >= like[1] + 50 and _hue_gap(colours[k], like[0]) > 12:
                found.append((colours[k], colours[k + 1], colours[k + 2]))
                break
            i, j = i + dx, j + dy
    if len(found) < 5:
        return None
    found.sort()
    return found[len(found) // 2]


def find_deposit(colours, width, height, x, y, tolerance=TOLERANCE, gap=GAP_SQUARES):
    """The deposit clicked on at (x, y): squares coloured like the one
    clicked, what they surround filled in, and only the piece clicked. A
    click on bare ground inside a deposit drawn as a line finds the line."""
    like = sample(colours, width, height, x, y)
    if like is None:
        return Mask(width, height)
    found = piece_at(enclosed(colour_mask(colours, width, height, like, tolerance), gap),
                     x, y)
    if found.count() > TOO_MUCH * width * height:
        rim = _rim_colour(colours, width, height, x, y, like)
        if rim is None:
            return Mask(width, height)
        found = piece_at(enclosed(colour_mask(colours, width, height, rim, tolerance),
                                  gap), x, y)
        if found.count() > TOO_MUCH * width * height:
            return Mask(width, height)
    return found


# -- scale, and where on the body ------------------------------------------------

def rhino_length(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return RHINO_LENGTH_M
    if number != number:
        return RHINO_LENGTH_M
    return max(RHINO_LENGTH_MIN_M, min(RHINO_LENGTH_MAX_M, number))


def scale_of(nose, tail, length_m=RHINO_LENGTH_M):
    """Metres to one square, from the two ends of the Rhino. 0 when the
    two ends are the same place."""
    squares = math.hypot(nose[0] - tail[0], nose[1] - tail[1])
    return rhino_length(length_m) / squares if squares >= 1.0 else 0.0


class Fix:
    """Where the picture is on the body: the Rhino's two ends in it, where
    the Rhino stood and which way it faced."""

    def __init__(self, nose, tail, scale, lat, lon, heading, radius_m):
        self.scale = float(scale)
        self.origin = (float(lat), float(lon))
        self.radius_m = float(radius_m)
        self.middle = ((nose[0] + tail[0]) / 2.0, (nose[1] + tail[1]) / 2.0)
        drawn = math.atan2(nose[0] - tail[0], -(nose[1] - tail[1]))
        self.turn = math.radians(float(heading)) - drawn

    def offset(self, x, y):
        """(east, north) metres of square (x, y) from the Rhino."""
        across = (x - self.middle[0]) * self.scale
        up = -(y - self.middle[1]) * self.scale
        distance = math.hypot(across, up)
        bearing = math.atan2(across, up) + self.turn
        return distance * math.sin(bearing), distance * math.cos(bearing)

    def position(self, x, y):
        """(lat, lon) of square (x, y)."""
        east, north = self.offset(x, y)
        return RP.from_local(self.origin, east, north, self.radius_m)


def capture_of(lines, name):
    """What the journal says of the picture called `name`: the newest
    Screenshot entry for that file, as {"system", "body", "lat", "lon",
    "heading", "at"} with None for anything it does not give. `lines` are
    journal lines, as text or bytes; one that is not whole is passed over."""
    wanted = os.path.basename(str(name).replace("\\", "/")).lower()
    found = None
    for line in lines or ():
        if isinstance(line, bytes):
            line = line.decode("utf-8", "replace")
        if '"Screenshot"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("event") != "Screenshot":
            continue
        theirs = os.path.basename(str(entry.get("Filename") or "").replace("\\", "/"))
        if theirs.lower() != wanted:
            continue

        def number(key):
            value = entry.get(key)
            return float(value) if isinstance(value, (int, float)) \
                and not isinstance(value, bool) else None

        found = {"system": str(entry.get("System") or ""),
                 "body": str(entry.get("Body") or ""),
                 "lat": number("Latitude"), "lon": number("Longitude"),
                 "heading": number("Heading"),
                 "at": str(entry.get("timestamp") or "")}
    return found


# -- one picture's plan -----------------------------------------------------------

class Session:
    """A picture being planned on: the deposit found in it, the scale, the
    keep-out areas, and the rigs."""

    def __init__(self, width, height, colours=None):
        self.width, self.height = int(width), int(height)
        self.colours = colours
        self.mask = Mask(self.width, self.height)
        self.outline = []
        self.nose = self.tail = None
        self.length_m = RHINO_LENGTH_M
        self.zones = []             # round keep-out areas: (x, y, radius) in squares
        self.shapes = []            # keep-out areas with corners: [(x, y), ...] each
        self.notes = dict.fromkeys(NOTE_KEYS, "")   # what the deposit holds, as typed
        self.spacing = RP.RIG_SPACING_M
        self.inset = RL.INSET_DEFAULT_M
        self.cautious = False
        self.points = []            # the rigs, in squares, in driving order
        self.locked = set()         # which of them stay where they are
        self.edge_count = self.cautious_count = None
        self.more = False
        self.where = {}             # system, body, lat, lon, heading, radius_m

    # the deposit
    def _took(self, mask):
        self.mask = mask
        self.outline = simplify(edge_of(biggest_piece(mask)))
        self._stale()
        return len(self.outline) >= 3

    def _stale(self):
        self.points, self.locked = [], set()
        self.edge_count = self.cautious_count = None
        self.more = False

    def find(self, x, y, tolerance=TOLERANCE):
        """Find the deposit clicked on. False when nothing like it is there."""
        if self.colours is None:
            return False
        found = find_deposit(self.colours, self.width, self.height, x, y, tolerance)
        if found.count() < 4:
            return False
        return self._took(found)

    def paint(self, x, y, on=True, radius=BRUSH_SQUARES):
        self.mask.paint(x, y, radius, on)
        return self._took(self.mask)

    def refresh(self):
        """The edge again, after the squares were painted on directly."""
        return self._took(self.mask)

    def draw(self, points):
        """Take a line drawn by hand as the deposit's edge."""
        return self._took(from_outline(self.width, self.height, points))

    # the corners of the edge
    def _edge(self, outline):
        """Take these corners as the deposit's edge, as they are."""
        self.outline = [(float(x), float(y)) for x, y in outline]
        self.mask = from_outline(self.width, self.height, self.outline)
        self._stale()
        return True

    def corner_at(self, x, y, reach=CORNER_REACH):
        """Which corner of the edge is at (x, y), or None."""
        best = None
        for i, (px, py) in enumerate(self.outline):
            away = math.hypot(px - x, py - y)
            if away <= reach and (best is None or away < best[0]):
                best = (away, i)
        return best[1] if best else None

    def move_corner(self, index, x, y):
        """Put corner `index` of the edge at (x, y), kept inside the
        picture. False, and nothing changed, when there is no such corner
        or the deposit would be left with no ground."""
        if len(self.outline) < 3 or not 0 <= index < len(self.outline):
            return False
        trial = list(self.outline)
        trial[index] = (max(0.0, min(self.width - 1.0, float(x))),
                        max(0.0, min(self.height - 1.0, float(y))))
        if RP.area(trial) < EDGE_LEAST_SQUARES:
            return False
        return self._edge(trial)

    def add_corner(self, x, y, reach=CORNER_REACH):
        """A new corner on the edge at (x, y), between the two it lies
        between. Gives which corner it now is, or None when (x, y) is not
        on the edge."""
        count = len(self.outline)
        if count < 3:
            return None
        best = None
        for i in range(count):
            away = _to_segment(x, y, self.outline[i], self.outline[(i + 1) % count])
            if away <= reach and (best is None or away < best[0]):
                best = (away, i)
        if best is None:
            return None
        trial = list(self.outline)
        trial.insert(best[1] + 1, (float(x), float(y)))
        self._edge(trial)
        return best[1] + 1

    def drop_corner(self, index):
        """Take corner `index` out of the edge. False when there is no such
        corner, or only three are left, or no ground would be."""
        if len(self.outline) <= 3 or not 0 <= index < len(self.outline):
            return False
        trial = self.outline[:index] + self.outline[index + 1:]
        if RP.area(trial) < EDGE_LEAST_SQUARES:
            return False
        return self._edge(trial)

    # the scale
    def rhino(self, nose, tail, length_m=None):
        if length_m is not None:
            self.length_m = rhino_length(length_m)
        if scale_of(nose, tail, self.length_m) <= 0:
            return False
        self.nose, self.tail = tuple(nose), tuple(tail)
        self._stale()
        return True

    @property
    def scale(self):
        if self.nose is None or self.tail is None:
            return 0.0
        return scale_of(self.nose, self.tail, self.length_m)

    # keep-out areas
    def keep_out(self, x, y, radius):
        if radius < 1.0:
            return False
        self.zones.append((float(x), float(y), float(radius)))
        self._stale()
        return True

    def keep_out_shape(self, points, by_hand=False):
        """A keep-out area with corners: the corners clicked, or a line
        drawn round it by hand, which is thinned. False when it has fewer
        than three corners or next to no ground in it."""
        try:
            shape = [(float(x), float(y)) for x, y in points or ()]
        except (TypeError, ValueError):
            return False
        shape = [p for i, p in enumerate(shape) if i == 0 or p != shape[i - 1]]
        if by_hand:
            shape = simplify(shape, BY_HAND_SLACK)
        if len(shape) < 3 or RP.area(shape) < SHAPE_LEAST_SQUARES:
            return False
        self.shapes.append(shape)
        self._stale()
        return True

    def drop_keep_out(self, x, y):
        """Take away the keep-out area clicked in. True when one went."""
        for n in range(len(self.shapes) - 1, -1, -1):
            if RP.inside(self.shapes[n], x, y):
                del self.shapes[n]
                self._stale()
                return True
        for n in range(len(self.zones) - 1, -1, -1):
            zx, zy, radius = self.zones[n]
            if math.hypot(x - zx, y - zy) <= radius:
                del self.zones[n]
                self._stale()
                return True
        return False

    # metres and squares
    def _metres(self, x, y):
        return x * self.scale, -y * self.scale

    def _squares(self, east, north):
        return east / self.scale, -north / self.scale

    def _keep_outs(self):
        """Every keep-out area, in metres, for the layout."""
        scale = self.scale
        zones = [RL.keep_circle(x * scale, -y * scale, r * scale) for x, y, r in self.zones]
        return zones + [RL.keep_polygon([self._metres(x, y) for x, y in shape])
                        for shape in self.shapes]

    def _ground(self, cautious=None):
        cautious = self.cautious if cautious is None else cautious
        zones = self._keep_outs()
        return RL.Ground([self._metres(x, y) for x, y in self.outline], zones,
                         self.inset if cautious else 0.0)

    def missing(self):
        """What still has to be done before a plan, in words, or ""."""
        if len(self.outline) < 3:
            return "Find the deposit first: click inside the purple."
        if self.scale <= 0:
            return "Set the scale: click the Rhino's nose, then its tail."
        return ""

    def area_m2(self):
        if len(self.outline) < 3 or self.scale <= 0:
            return 0.0
        return RP.area([self._metres(x, y) for x, y in self.outline])

    def _start(self):
        if self.nose is not None and self.tail is not None:
            return self._metres((self.nose[0] + self.tail[0]) / 2.0,
                                (self.nose[1] + self.tail[1]) / 2.0)
        return self._metres(*self.outline[0])

    def _order(self, places, fixed=0):
        """Driving order from the Rhino; the first `fixed` stay first."""
        return [self._squares(e, n) for e, n in RP.drive_order(places, self._start())]

    def plan(self):
        """Lay the rigs out. Gives the two counts and sets `points`; rigs
        that are locked stay where they are."""
        if self.missing():
            return None
        spacing = RL.spacing_of(self.spacing)
        self.inset = RL.inset_of(self.inset)
        outline = [self._metres(x, y) for x, y in self.outline]
        zones = self._keep_outs()
        both = RL.counts(outline, spacing, self.inset, zones)
        self.edge_count = both["edge"]["count"]
        self.cautious_count = both["cautious"]["count"]
        chosen = both["cautious" if self.cautious else "edge"]
        self.more = bool(chosen["more"])
        kept = [self._metres(*self.points[i]) for i in sorted(self.locked)
                if i < len(self.points)]
        if kept:
            places = RL.fill_around(self._ground(), spacing, kept)
        else:
            places = chosen["points"]
        ordered = RP.drive_order(places, self._start())
        self.points = [self._squares(e, n) for e, n in ordered]
        self.locked = {i for i, place in enumerate(ordered)
                       if any(math.hypot(place[0] - a, place[1] - b) < 1e-6
                              for a, b in kept)}
        return {"edge": self.edge_count, "cautious": self.cautious_count,
                "placed": len(self.points), "more": self.more}

    # moving a rig by hand
    def rig_at(self, x, y, reach=6.0):
        """Which rig is at (x, y), or None."""
        best = None
        for i, (px, py) in enumerate(self.points):
            away = math.hypot(px - x, py - y)
            if away <= reach and (best is None or away < best[0]):
                best = (away, i)
        return best[1] if best else None

    def move(self, index, x, y):
        """Put rig `index` at (x, y), lock it there and lay the others out
        again round it. ("", True) when it went; otherwise why not, and
        nothing is changed."""
        if not 0 <= index < len(self.points):
            return "No such rig.", False
        spot = self._metres(x, y)
        if not self._ground().ok(*spot):
            return "Not there: that is off the deposit or in a keep-out area.", False
        held = [self._metres(*self.points[i]) for i in self.locked if i != index]
        spacing = RL.spacing_of(self.spacing)
        if not RL.clear_of(spot, held, spacing):
            near = min(math.hypot(spot[0] - a, spot[1] - b) for a, b in held)
            return "Too close: %d m from a rig you placed, %d m needed." % (
                int(near), round(spacing)), False
        self.points[index] = (float(x), float(y))
        self.locked.add(index)
        self.plan()
        return "", True

    def lock(self, index, on=True):
        if 0 <= index < len(self.points):
            (self.locked.add if on else self.locked.discard)(index)

    # what the deposit holds
    def note(self, key, value):
        """Keep one of the notes: the commodity, the amount or the density,
        as typed. Nothing is worked out from them."""
        if key in self.notes:
            self.notes[key] = note_text(value)

    # what comes out
    def fix(self):
        """Where the picture is on the body, or None when that is not known."""
        w = self.where
        if self.scale <= 0 or any(w.get(k) is None for k in
                                  ("lat", "lon", "heading", "radius_m")):
            return None
        if not w.get("radius_m"):
            return None
        return Fix(self.nose, self.tail, self.scale, w["lat"], w["lon"],
                   w["heading"], w["radius_m"])

    def rows(self):
        """One line a rig for a table: number, load, metres east and north
        of the Rhino as the picture lies, latitude and longitude when
        known, and whether it was placed by hand."""
        fix = self.fix()
        start = self._start() if self.points else (0.0, 0.0)
        out = []
        for i, (x, y) in enumerate(self.points):
            east, north = self._metres(x, y)
            if fix is not None:
                east, north = fix.offset(x, y)
                lat, lon = fix.position(x, y)
                where = ["%.6f" % lat, "%.6f" % lon]
            else:
                east, north = east - start[0], north - start[1]
                where = ["", ""]
            out.append([str(i + 1), str(i // LOAD + 1), "%.1f" % east, "%.1f" % north]
                       + where + ["yes" if i in self.locked else ""])
        return out

    def record(self, now=None):
        """The plan as the rig planner keeps one, for the first load of
        rigs, or None when the picture's place on the body is not known."""
        fix = self.fix()
        if fix is None or not self.points:
            return None
        pins = [fix.position(x, y) for x, y in self.points[:LOAD]]
        return {"system": str(self.where.get("system") or "").lower(),
                "body": str(self.where.get("body") or "").lower(),
                "spacing": RL.spacing_of(self.spacing),
                "radius_m": float(self.where["radius_m"]),
                "pins": [{"n": i + 1, "lat": lat, "lon": lon}
                         for i, (lat, lon) in enumerate(pins)],
                "outline": [fix.position(x, y) for x, y in self.outline],
                "at": time.time() if now is None else now,
                "area_m2": self.area_m2(), "fit": len(self.points)}

    def to_data(self):
        """Everything needed to open this plan again on the same picture."""
        return {"version": PLAN_VERSION, "width": self.width, "height": self.height,
                "outline": [list(p) for p in self.outline],
                "nose": list(self.nose) if self.nose else None,
                "tail": list(self.tail) if self.tail else None,
                "length_m": self.length_m,
                "zones": [list(z) for z in self.zones],
                "shapes": [[list(p) for p in shape] for shape in self.shapes],
                "notes": dict(self.notes),
                "spacing": self.spacing, "inset": self.inset,
                "cautious": bool(self.cautious),
                "points": [list(p) for p in self.points],
                "locked": sorted(self.locked),
                "edge_count": self.edge_count, "cautious_count": self.cautious_count,
                "where": dict(self.where)}

    def from_data(self, data):
        """Take a kept plan. False when it is not one, or is for a picture
        of another size; nothing is changed then."""
        try:
            if int(data["version"]) != PLAN_VERSION or \
                    (int(data["width"]), int(data["height"])) != (self.width, self.height):
                return False
            outline = [(float(a), float(b)) for a, b in data["outline"]]
            nose = tuple(float(v) for v in data["nose"]) if data.get("nose") else None
            tail = tuple(float(v) for v in data["tail"]) if data.get("tail") else None
            zones = [(float(a), float(b), float(c)) for a, b, c in data.get("zones") or []]
            shapes = [[(float(a), float(b)) for a, b in shape]
                      for shape in data.get("shapes") or []]
            points = [(float(a), float(b)) for a, b in data.get("points") or []]
            locked = {int(i) for i in data.get("locked") or [] if 0 <= int(i) < len(points)}
            length = rhino_length(data.get("length_m"))
            spacing = RL.spacing_of(data.get("spacing"))
            inset = RL.inset_of(data.get("inset"))
        except (KeyError, TypeError, ValueError):
            return False
        self.mask = from_outline(self.width, self.height, outline)
        self.outline, self.nose, self.tail = outline, nose, tail
        self.zones, self.points, self.locked = zones, points, locked
        self.shapes = [shape for shape in shapes if len(shape) >= 3]
        notes = data.get("notes")
        notes = notes if isinstance(notes, dict) else {}
        self.notes = {key: note_text(notes.get(key)) for key in NOTE_KEYS}
        self.length_m, self.spacing, self.inset = length, spacing, inset
        self.cautious = bool(data.get("cautious"))
        self.edge_count = data.get("edge_count")
        self.cautious_count = data.get("cautious_count")
        where = data.get("where")
        self.where = dict(where) if isinstance(where, dict) else {}
        return True


CSV_HEADERS = ["Rig", "Load", "East m", "North m", "Latitude", "Longitude", "Placed by hand"]


def notes_line(notes):
    """The commodity, the amount and the density as one line, or ""."""
    notes = notes or {}
    bits = [note_text(notes.get("commodity"))]
    bits += ["%s %s" % (key, note_text(notes.get(key))) for key in ("amount", "density")
             if note_text(notes.get(key))]
    line = ", ".join(b for b in bits if b)
    return line[:1].upper() + line[1:]


def summary(session):
    """The plan in a few plain lines, for under the picture and the page."""
    lines = []
    where = session.where
    place = " / ".join(str(v) for v in (where.get("system"), where.get("body")) if v)
    if place:
        lines.append(place)
    holds = notes_line(session.notes)
    if holds:
        lines.append(holds)
    if session.edge_count is not None:
        lines.append("Rigs that fit: %d on the edge, %d kept %d m in from it" % (
            session.edge_count, session.cautious_count or 0, round(session.inset)))
    if session.points:
        loads = (len(session.points) + LOAD - 1) // LOAD
        lines.append("%d rig%s planned, %d m apart, %d load%s of the Rhino" % (
            len(session.points), "" if len(session.points) == 1 else "s",
            round(RL.spacing_of(session.spacing)), loads, "" if loads == 1 else "s"))
    if session.scale > 0:
        lines.append("Deposit about %s m2. Scale from the Rhino at %.1f m long." % (
            "{:,}".format(int(round(session.area_m2(), -1))), session.length_m))
    lines.append("Places worked out from the picture. The ground decides whether "
                 "a rig will go down.")
    return lines


def _clean(text, limit=40):
    kept = "".join(c if c.isalnum() else "-" for c in str(text or "").strip())
    while "--" in kept:
        kept = kept.replace("--", "-")
    return kept.strip("-")[:limit]


def file_stem(session, when=None):
    """A file name for what is saved from this plan, without its ending."""
    stamp = time.strftime("%Y-%m-%d-%H%M", time.localtime(when))
    parts = [_clean(session.where.get("system")), _clean(session.where.get("body")),
             "%d-rigs" % len(session.points) if session.points else "no-plan", stamp]
    return "rig-plan-" + "-".join(p for p in parts if p)


def save_plan(session, path):
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(session.to_data(), handle)
    os.replace(temp, path)
    return path


def load_plan(session, path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and session.from_data(data)


def capture_in_folder(folder, name, most=8):
    """`capture_of` over the newest journals in a folder: what the journal
    says of the picture called `name`, or None. Only ever reads."""
    try:
        names = [n for n in os.listdir(folder)
                 if n.lower().startswith("journal.") and n.lower().endswith(".log")]
    except (OSError, TypeError):
        return None
    paths = []
    for n in names:
        path = os.path.join(folder, n)
        try:
            paths.append((os.path.getmtime(path), path))
        except OSError:
            continue
    for _when, path in sorted(paths, reverse=True)[:most]:
        try:
            with open(path, "rb") as handle:
                found = capture_of(handle.read().split(b"\n"), name)
        except OSError:
            continue
        if found is not None:
            return found
    return None


class Place:
    """The size of the body a kept plan is on, for whoever keeps it."""

    def __init__(self, radius_m):
        self.radius_m = float(radius_m or 0.0)
