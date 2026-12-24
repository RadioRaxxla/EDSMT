"""The rig planner: how many rigs a deposit takes, and where.

Works on the same flat plane as rigplan, in metres east and north. A
deposit is an outline - driven round with the planner tracing, or found in
a picture - and inside it there can be keep-out areas, a polygon or a
circle, where no rig may go.

Two counts are given side by side:

- edge allowed: a rig's centre may sit on the outline itself;
- cautious: every rig's centre is at least an inset in from the outline
  and from every keep-out area, for an outline that is not exact.

Each layout is a triangular lattice at the spacing, turned and shifted
until the most rigs fit, with a sweep across the ground as a second opinion
for shapes a lattice fits badly. A work budget keeps it quick on a deposit
of any size. Pure geometry: no game and no window.
"""

import math

import rigplan as RP

SPACING_MIN_M = 30.0
SPACING_MAX_M = 300.0
INSET_MIN_M = 0.0
INSET_MAX_M = 50.0
INSET_DEFAULT_M = 5.0
COUNT_CAP = 128              # rigs counted up to; past it, "128 or more"
TURN_STEP_DEG = 3            # every lattice turn is tried, 3 degrees apart
SHIFT_STEP_M = 4.0           # the best turns are tried again, shifted 4 m at a time
COARSE_SHIFTS = 4            # first pass: this many shifts each way per turn
FINE_TURNS = 4               # how many of the best turns get the fine shifts
WORK_BUDGET = 400000         # places looked at in all, the most for one count
GRID_CELLS = 20000           # the ground is held as about this many cells
EDGE_SLACK_M = RP.ON_EDGE_M  # on the line to within this still counts as on it


def _number(value, low, high, default):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number:
        return default
    return max(low, min(high, number))


def spacing_of(value):
    """The spacing setting as metres, kept to SPACING_MIN_M..SPACING_MAX_M."""
    return _number(value, SPACING_MIN_M, SPACING_MAX_M, RP.RIG_SPACING_M)


def inset_of(value):
    """The cautious inset as metres, kept to INSET_MIN_M..INSET_MAX_M."""
    return _number(value, INSET_MIN_M, INSET_MAX_M, INSET_DEFAULT_M)


# -- keep-out areas -------------------------------------------------------------

def keep_circle(east, north, radius):
    """A round keep-out area."""
    return {"kind": "circle", "x": float(east), "y": float(north),
            "r": abs(float(radius))}


def keep_polygon(points):
    """A keep-out area with corners."""
    return {"kind": "polygon", "points": [(float(a), float(b)) for a, b in points]}


def clean_zones(zones):
    """The keep-out areas that make sense; anything else is left out."""
    kept = []
    for zone in zones or ():
        try:
            if zone.get("kind") == "circle" and float(zone["r"]) > 0:
                kept.append(keep_circle(zone["x"], zone["y"], zone["r"]))
            elif zone.get("kind") == "polygon":
                shape = keep_polygon(zone["points"])
                if len(shape["points"]) >= 3 and RP.area(shape["points"]) > 0.5:
                    kept.append(shape)
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    return kept


def in_zone(zone, x, y):
    if zone["kind"] == "circle":
        return math.hypot(x - zone["x"], y - zone["y"]) < zone["r"]
    return RP.inside(zone["points"], x, y)


def zone_edge(zone, x, y):
    """How far (x, y) is from a keep-out area's edge."""
    if zone["kind"] == "circle":
        return abs(math.hypot(x - zone["x"], y - zone["y"]) - zone["r"])
    return RP.edge_distance(zone["points"], x, y)


def _zone_box(zone):
    if zone["kind"] == "circle":
        return (zone["x"] - zone["r"], zone["y"] - zone["r"],
                zone["x"] + zone["r"], zone["y"] + zone["r"])
    xs = [p[0] for p in zone["points"]]
    ys = [p[1] for p in zone["points"]]
    return min(xs), min(ys), max(xs), max(ys)


# -- the ground ------------------------------------------------------------------

class Ground:
    """Where a rig's centre may go, for one outline, keep-out areas and
    inset. `fits` answers quickly from a grid of cells, and exactly near any
    edge; `ok` is always exact."""

    def __init__(self, outline, zones=(), inset=0.0, cells=GRID_CELLS):
        self.outline = [(float(x), float(y)) for x, y in outline or []]
        self.zones = clean_zones(zones)
        self.inset = max(0.0, float(inset or 0.0))
        self.empty = len(self.outline) < 3 or RP.area(self.outline) < 1.0
        if self.empty:
            self.cell, self.cols, self.rows = 1.0, 0, 0
            self.x0 = self.y0 = 0.0
            self.state, self.deep = bytearray(), []
            return
        xs = [p[0] for p in self.outline]
        ys = [p[1] for p in self.outline]
        width, height = max(xs) - min(xs), max(ys) - min(ys)
        self.cell = max(0.25, math.sqrt(max(1.0, (width + 8.0) * (height + 8.0))
                                        / float(cells)))
        pad = EDGE_SLACK_M + 3.0 * self.cell
        self.x0, self.y0 = min(xs) - pad, min(ys) - pad
        self.cols = int((width + 2 * pad) / self.cell) + 1
        self.rows = int((height + 2 * pad) / self.cell) + 1
        free = self._fill()
        inner = self._distance(free, True)
        outer = self._distance(free, False)
        band = 2.0 * self.cell + EDGE_SLACK_M
        state = bytearray(self.cols * self.rows)
        self.deep = inner
        for k in range(len(state)):
            if free[k]:
                depth = inner[k] - self.cell / 2.0
                if depth >= self.inset + band:
                    state[k] = 1
                elif depth >= self.inset - band:
                    state[k] = 2
            elif self.inset <= 0 and outer[k] - self.cell / 2.0 <= band:
                state[k] = 2
        self.state = state

    def _fill(self):
        """1 for every cell whose middle is inside the outline and outside
        every keep-out area."""
        cols, rows, cell = self.cols, self.rows, self.cell
        free = bytearray(cols * rows)
        count = len(self.outline)
        for j in range(rows):
            y = self.y0 + (j + 0.5) * cell
            cuts = []
            for i in range(count):
                x1, y1 = self.outline[i]
                x2, y2 = self.outline[(i + 1) % count]
                if (y1 > y) != (y2 > y):
                    cuts.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            cuts.sort()
            for a, b in zip(cuts[0::2], cuts[1::2]):
                first = max(0, int(math.ceil((a - self.x0) / cell - 0.5)))
                last = min(cols - 1, int(math.floor((b - self.x0) / cell - 0.5)))
                for i in range(first, last + 1):
                    free[j * cols + i] = 1
        for zone in self.zones:
            left, bottom, right, top = _zone_box(zone)
            for j in range(max(0, int((bottom - self.y0) / cell) - 1),
                           min(rows, int((top - self.y0) / cell) + 2)):
                y = self.y0 + (j + 0.5) * cell
                for i in range(max(0, int((left - self.x0) / cell) - 1),
                               min(cols, int((right - self.x0) / cell) + 2)):
                    if in_zone(zone, self.x0 + (i + 0.5) * cell, y):
                        free[j * cols + i] = 0
        return free

    def _distance(self, free, of_free):
        """For each cell of the kind asked for (free, or not free), roughly
        how far its middle is from the middle of the nearest cell of the
        other kind, in metres. Two passes over the grid."""
        cols, rows, cell = self.cols, self.rows, self.cell
        far = float(cols + rows) * cell * 2.0
        diag = cell * math.sqrt(2.0)
        want = 1 if of_free else 0
        dist = [far if free[k] == want else 0.0 for k in range(cols * rows)]
        for j in range(rows):
            row = j * cols
            for i in range(cols):
                k = row + i
                d = dist[k]
                if d == 0.0:
                    continue
                if i > 0:
                    d = min(d, dist[k - 1] + cell)
                if j > 0:
                    d = min(d, dist[k - cols] + cell)
                    if i > 0:
                        d = min(d, dist[k - cols - 1] + diag)
                    if i < cols - 1:
                        d = min(d, dist[k - cols + 1] + diag)
                dist[k] = d
        for j in range(rows - 1, -1, -1):
            row = j * cols
            for i in range(cols - 1, -1, -1):
                k = row + i
                d = dist[k]
                if d == 0.0:
                    continue
                if i < cols - 1:
                    d = min(d, dist[k + 1] + cell)
                if j < rows - 1:
                    d = min(d, dist[k + cols] + cell)
                    if i < cols - 1:
                        d = min(d, dist[k + cols + 1] + diag)
                    if i > 0:
                        d = min(d, dist[k + cols - 1] + diag)
                dist[k] = d
        return dist

    def ok(self, x, y):
        """Exactly: can a rig's centre go at (x, y)."""
        if self.empty:
            return False
        outline = self.outline
        if self.inset > 0:
            if not RP.inside(outline, x, y) or \
                    RP.edge_distance(outline, x, y) < self.inset - 1e-6:
                return False
            return all(not in_zone(z, x, y) and zone_edge(z, x, y) >= self.inset - 1e-6
                       for z in self.zones)
        if not (RP.inside(outline, x, y)
                or RP.edge_distance(outline, x, y) <= EDGE_SLACK_M):
            return False
        return all(not in_zone(z, x, y) or zone_edge(z, x, y) <= EDGE_SLACK_M
                   for z in self.zones)

    def _index(self, x, y):
        i = int((x - self.x0) / self.cell)
        j = int((y - self.y0) / self.cell)
        if i < 0 or j < 0 or i >= self.cols or j >= self.rows:
            return -1
        return j * self.cols + i

    def fits(self, x, y):
        """The same answer as `ok`, from the grid where it is certain."""
        k = self._index(x, y)
        if k < 0:
            return False
        state = self.state[k]
        if state == 1:
            return True
        if state == 0:
            return False
        return self.ok(x, y)

    def depth(self, x, y):
        """Roughly how far in from the nearest edge (x, y) is."""
        k = self._index(x, y)
        return self.deep[k] if k >= 0 else 0.0

    def box(self):
        xs = [p[0] for p in self.outline]
        ys = [p[1] for p in self.outline]
        return min(xs), min(ys), max(xs), max(ys)


# -- the search ------------------------------------------------------------------

def _lattice_base(spacing, reach):
    """Every point of an unturned, unshifted triangular lattice within
    `reach` of its middle, as (u, v)."""
    row_step = spacing * math.sqrt(3) / 2.0
    rows = int(reach / row_step) + 2
    cols = int(reach / spacing) + 2
    base = []
    for r in range(-rows, rows + 1):
        for c in range(-cols, cols + 1):
            u = c * spacing + (spacing / 2.0 if r % 2 else 0.0)
            v = r * row_step
            if math.hypot(u, v) <= reach:
                base.append((u, v))
    return base


_ORDERS = (
    lambda p: (p[0], p[1]), lambda p: (p[1], p[0]),
    lambda p: (-p[0], p[1]), lambda p: (p[1], -p[0]),
    lambda p: (p[0], -p[1]), lambda p: (-p[1], p[0]),
    lambda p: (-p[0], -p[1]), lambda p: (-p[1], -p[0]),
)


def _sweep(ground, spacing, cap):
    """The second opinion: places across the ground, the outline's corners
    among them, taken in eight sweeps from every side, each a spacing from
    those already taken."""
    left, bottom, right, top = ground.box()
    step = max(ground.cell, spacing / 6.0)
    places = []
    if ground.inset <= 0:
        places = [p for p in ground.outline if ground.fits(p[0], p[1])]
    y = bottom
    while y <= top + 1e-9:
        x = left
        while x <= right + 1e-9:
            if ground.fits(x, y):
                places.append((x, y))
            x += step
        y += step
    best = []
    for order in _ORDERS:
        taken, buckets = [], {}
        for point in sorted(places, key=order):
            if len(taken) >= cap:
                break
            bx, by = int(math.floor(point[0] / spacing)), int(math.floor(point[1] / spacing))
            if all((point[0] - a) ** 2 + (point[1] - b) ** 2 >= (spacing - 1e-6) ** 2
                   for di in (-1, 0, 1) for dj in (-1, 0, 1)
                   for a, b in buckets.get((bx + di, by + dj), ())):
                taken.append(point)
                buckets.setdefault((bx, by), []).append(point)
        if len(taken) > len(best):
            best = taken
    return best


def search(ground, spacing, cap=COUNT_CAP, budget=WORK_BUDGET):
    """The most rigs that fit on `ground`, each at least `spacing` from
    every other: [(east, north), ...], at most `cap` of them.

    Every lattice turn is tried 3 degrees apart with a few shifts; the
    best turns are tried again shifted about SHIFT_STEP_M at a time, while
    the work budget lasts. Then the sweep, and the most rigs wins; between
    as many, the layout furthest in from the edges."""
    spacing = float(spacing)
    if ground.empty or spacing <= 0:
        return []
    left, bottom, right, top = ground.box()
    cx, cy = (left + right) / 2.0, (bottom + top) / 2.0
    reach = math.hypot(right - left, top - bottom) / 2.0 + 2.0 * spacing
    base = _lattice_base(spacing, reach)
    row_step = spacing * math.sqrt(3) / 2.0
    spent = [0]

    def lay(turn, sx, sy):
        cos_t, sin_t = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        found = []
        for u, v in base:
            u, v = u + sx, v + sy
            x = cx + u * cos_t - v * sin_t
            y = cy + u * sin_t + v * cos_t
            if left - spacing <= x <= right + spacing and \
                    bottom - spacing <= y <= top + spacing and ground.fits(x, y):
                found.append((x, y))
        spent[0] += len(base)
        return found

    def key(points):
        return (min(len(points), cap), sum(ground.depth(x, y) for x, y in points))

    best, best_key = [], (0, 0.0)
    per_turn = {}
    for turn in range(0, 60, TURN_STEP_DEG):
        for i in range(COARSE_SHIFTS):
            for j in range(COARSE_SHIFTS):
                if spent[0] >= budget and best:
                    break
                found = lay(turn, spacing * i / COARSE_SHIFTS, row_step * j / COARSE_SHIFTS)
                k = key(found)
                if k > per_turn.get(turn, (-1, 0.0)):
                    per_turn[turn] = k
                if k > best_key:
                    best, best_key = found, k
    shifts_u = max(COARSE_SHIFTS, int(round(spacing / SHIFT_STEP_M)))
    shifts_v = max(COARSE_SHIFTS, int(round(row_step / SHIFT_STEP_M)))
    for turn in sorted(per_turn, key=lambda t: per_turn[t], reverse=True)[:FINE_TURNS]:
        for i in range(shifts_u):
            for j in range(shifts_v):
                if spent[0] >= budget:
                    break
                found = lay(turn, spacing * i / shifts_u, row_step * j / shifts_v)
                k = key(found)
                if k > best_key:
                    best, best_key = found, k
    swept = _sweep(ground, spacing, cap)
    if key(swept) > best_key:
        best = swept
    if len(best) > cap:
        best = sorted(best, key=lambda p: -ground.depth(p[0], p[1]))[:cap]
    return best


def layout(outline, spacing, inset=0.0, zones=(), cap=COUNT_CAP, budget=WORK_BUDGET):
    """One count: {"count", "points", "more", "inset"}. `more` is True when
    the count reached `cap` and more may fit."""
    ground = Ground(outline, zones, inset)
    points = search(ground, spacing, cap, budget)
    return {"count": len(points), "points": points, "more": len(points) >= cap,
            "inset": float(inset or 0.0)}


def counts(outline, spacing=RP.RIG_SPACING_M, inset=INSET_DEFAULT_M, zones=(),
           cap=COUNT_CAP):
    """The two counts side by side: {"edge": ..., "cautious": ...}, each as
    `layout` gives it. The cautious count is never more than the other."""
    edge = layout(outline, spacing, 0.0, zones, cap)
    cautious = layout(outline, spacing, inset, zones, cap) if inset > 0 else dict(edge)
    if cautious["count"] > edge["count"]:
        edge = dict(cautious, inset=0.0)
    return {"edge": edge, "cautious": cautious, "spacing": float(spacing),
            "inset": float(inset)}


def count_text(result):
    """"12", or "128+" when the count reached the cap."""
    return "%d%s" % (result["count"], "+" if result.get("more") else "")


def clear_of(point, others, spacing):
    """Whether `point` is at least `spacing` from every one of `others`."""
    return all(math.hypot(point[0] - a, point[1] - b) >= spacing - 1e-6
               for a, b in others)


def fill_around(ground, spacing, fixed, cap=COUNT_CAP):
    """The most rigs that fit with some already decided: `fixed` are kept
    where they are, first in the answer, and the rest of the ground is
    filled round them. A lattice is laid through the first fixed rig at
    every turn, and the free search has its say as well."""
    spacing = float(spacing)
    fixed = [(float(x), float(y)) for x, y in fixed or ()]
    if ground.empty or spacing <= 0:
        return fixed
    if not fixed:
        return search(ground, spacing, cap)
    left, bottom, right, top = ground.box()
    reach = math.hypot(right - left, top - bottom) + 2.0 * spacing
    base = _lattice_base(spacing, reach)
    ax, ay = fixed[0]

    def joined(places):
        got = list(fixed)
        for point in places:
            if len(got) >= cap:
                break
            if clear_of(point, got, spacing):
                got.append(point)
        return got

    best = joined(search(ground, spacing, cap))
    swept = joined(_sweep(ground, spacing, cap))
    if len(swept) > len(best):
        best = swept
    for turn in range(0, 60, TURN_STEP_DEG):
        cos_t, sin_t = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        places = []
        for u, v in base:
            x = ax + u * cos_t - v * sin_t
            y = ay + u * sin_t + v * cos_t
            if ground.fits(x, y):
                places.append((x, y))
        got = joined(places)
        if len(got) > len(best):
            best = got
    return best
