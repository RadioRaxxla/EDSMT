"""The ground under the map: a faint texture for the kind of body you are on.

`kind_of` says which of the six looks a journal PlanetClass has, and
`tile` draws one square of it with Pillow. Everything is drawn here, from
numbers with a fixed seed, so the same body always looks the same and
nothing moves between two redraws.

A tile meets itself at every edge, so one tile laid side by side covers a
map of any size: a resize draws nothing new. The last few tiles are kept.

It stays faint on purpose. No point of a tile is more than LIFT steps (of
255) brighter than the map's own background, in any colour theme.
"""
import math
import random

TILE = 1280             # pixels along a tile's side: most maps show no repeat
LIFT = 26               # the most any channel is raised above the background
KEPT = 4                # tiles kept: a body, and the one before it, twice over

ROCKY, HMC, RICH, ICY, RICE, NEUTRAL = (
    "rocky", "metal", "rich", "icy", "rockyice", "neutral")
KINDS = (ROCKY, HMC, RICH, ICY, RICE, NEUTRAL)

# The light each ground is seen in: how much of LIFT each channel gets.
TINTS = {
    ROCKY: (1.00, 0.80, 0.60),
    HMC: (1.00, 0.58, 0.42),
    RICH: (0.92, 0.82, 0.48),
    ICY: (0.52, 0.80, 1.00),
    RICE: (0.76, 0.84, 0.92),
    NEUTRAL: (0.70, 0.70, 0.70),
}

_tiles = {}
_inks = {}


def kind_of(planet_class):
    """Which ground a journal PlanetClass is: one of KINDS. "neutral" for a
    class that is not one of the five, or none at all."""
    name = " ".join(str(planet_class or "").lower().split())
    if name.startswith("rocky ice"):
        return RICE
    if name.startswith("icy"):
        return ICY
    if name.startswith("metal rich"):
        return RICH
    if name.startswith("high metal content"):
        return HMC
    if name.startswith("rocky"):
        return ROCKY
    return NEUTRAL


def rgb(colour):
    """"#rrggbb" as three numbers; black for anything else."""
    text = str(colour or "").lstrip("#")
    try:
        if len(text) == 6:
            return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        pass
    return (0, 0, 0)


def spots(kind, size=TILE):
    """The marks on a tile as plain data, the same every time: a list of
    ("crater", x, y, r) and ("line", [(x, y), ...], width)."""
    dice = random.Random("ground-" + str(kind))
    out = []

    def craters(count, small, large):
        for _ in range(count):
            r = small + (large - small) * dice.random() ** 3
            out.append(("crater", dice.random() * size, dice.random() * size, r))

    def lines(count, steps, step, bend, width):
        for _ in range(count):
            x, y = dice.random() * size, dice.random() * size
            angle = dice.random() * math.tau
            points = [(x, y)]
            for _ in range(steps):
                angle += (dice.random() - 0.5) * bend
                x, y = x + math.cos(angle) * step, y + math.sin(angle) * step
                points.append((x, y))
            out.append(("line", points, width))

    if kind == ROCKY:
        craters(94, 4, 46)
    elif kind == HMC:
        craters(44, 5, 60)
        lines(25, 12, 26, 0.7, 2)
    elif kind == RICH:
        craters(22, 4, 26)
        lines(72, 9, 20, 0.35, 2)
    elif kind == ICY:
        lines(66, 11, 30, 0.8, 2)
    elif kind == RICE:
        craters(44, 4, 36)
        lines(33, 9, 28, 0.8, 2)
    return out


def _noise(dice, cells, size):
    """Soft noise that meets itself at the edges, as an "L" image."""
    from PIL import Image
    grid = Image.frombytes("L", (cells, cells), dice.randbytes(cells * cells))
    # The grid with its own far edges round it, enlarged and the middle cut
    # out, so the left edge runs on into the right and the top into the foot.
    edge = 3
    wide = Image.new("L", (cells + 2 * edge, cells + 2 * edge))
    for dx in (-cells, 0, cells):
        for dy in (-cells, 0, cells):
            wide.paste(grid, (edge + dx, edge + dy))
    return wide.resize((size, size), Image.BICUBIC,
                       box=(edge, edge, edge + cells, edge + cells))


def relief(kind, size=TILE):
    """The ground's light and shade as an "L" image, 0 dark to 255 light."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    dice = random.Random("noise-" + str(kind))
    land = _noise(dice, 8, size)
    for cells, share in ((18, 0.42), (43, 0.30), (150, 0.20)):
        land = Image.blend(land, _noise(dice, cells, size), share)
    # The marks, in light and in dark, each drawn again past the edges it
    # crosses. Drawn at twice the size and brought down, for clean edges.
    marks = Image.new("L", (size * 2, size * 2), 128)
    pen = ImageDraw.Draw(marks)
    for mark in spots(kind, size):
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                if mark[0] == "crater":
                    _what, x, y, r = mark
                    x, y = (x + dx) * 2, (y + dy) * 2
                    if not (-r * 3 < x < size * 2 + r * 3 and -r * 3 < y < size * 2 + r * 3):
                        continue
                    r *= 2
                    box = (x - r, y - r, x + r, y + r)
                    wide = max(2, int(r * 0.16))
                    pen.ellipse(box, fill=84)
                    pen.arc(box, 0, 110, fill=215, width=wide)
                    pen.arc(box, 180, 290, fill=52, width=wide)
                else:
                    points = [((x + dx) * 2, (y + dy) * 2) for x, y in mark[1]]
                    pen.line(points, fill=225, width=mark[2] * 2, joint="curve")
                    pen.line([(x + 3, y + 3) for x, y in points], fill=70,
                             width=mark[2] * 2, joint="curve")
    marks = marks.resize((size, size), Image.BOX)
    # Softened with the far edges round it, so the blur meets itself too.
    round_it = Image.new("L", (size + 16, size + 16))
    for dx in (-size, 0, size):
        for dy in (-size, 0, size):
            round_it.paste(marks, (8 + dx, 8 + dy))
    marks = round_it.filter(ImageFilter.GaussianBlur(1.1)).crop((8, 8, 8 + size, 8 + size))
    return ImageChops.add(land.point([int(v * 0.8) for v in range(256)]), marks, 1, -102)


def tile(kind, background="#000000", size=TILE):
    """One square of `kind`'s ground on `background` ("#rrggbb"), as a Pillow
    RGB image, kept for the next time it is asked for."""
    from PIL import Image
    kind = kind if kind in KINDS else NEUTRAL
    key = (kind, str(background).lower(), int(size))
    found = _tiles.get(key)
    if found is not None:
        return found
    # Mostly dark, with the light kept for ridges and rims: the middle of the
    # range is what a label sits on.
    shade = relief(kind, int(size)).point(
        [int(round(255 * (v / 255.0) ** 1.4)) for v in range(256)])
    base = rgb(background)
    bands = [shade.point([min(255, base[i] + int(round(LIFT * TINTS[kind][i] * v / 255.0)))
                          for v in range(256)]) for i in range(3)]
    made = Image.merge("RGB", bands)
    while len(_tiles) >= KEPT:
        _tiles.pop(next(iter(_tiles)))
    _tiles[key] = made
    return made


def _light(colour):
    parts = [c / 255.0 for c in colour]
    parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(ink, ground):
    """How far apart two (r, g, b) colours are, 1 (the same) to 21."""
    a, b = sorted((_light(ink), _light(ground)))
    return (b + 0.05) / (a + 0.05)


def average(kind, background):
    """The colour a tile comes to, taken as a whole."""
    from PIL import Image
    return tile(kind, background).resize((1, 1), Image.BOX).getpixel((0, 0))


def ink(colour, kind, background):
    """`colour` made just bright enough to stand out from the ground as much
    as it does from the plain background: for the faintest lines and words."""
    key = ("ink", str(colour), kind, str(background))
    found = _inks.get(key)
    if found is None:
        was = rgb(colour)
        wanted, ground = contrast(was, rgb(background)), average(kind, background)
        now, step = was, 0
        while contrast(now, ground) < wanted and step < 80:
            step += 1
            now = tuple(min(255, int(round(c * (1 + step * 0.02) + step * 0.2))) for c in was)
        if len(_inks) > 200:
            _inks.clear()
        found = _inks[key] = "#%02x%02x%02x" % now
    return found


def corners(width, height, pan=(0, 0), size=TILE):
    """Where each tile's top left corner goes so the tiles cover a map
    `width` by `height` that has been dragged by `pan` pixels."""
    size = int(size)
    left, top = int(round(pan[0])) % size, int(round(pan[1])) % size
    left, top = left - size if left else 0, top - size if top else 0
    return [(x, y) for y in range(top, int(height), size)
            for x in range(left, int(width), size)]


def cover(kind, background, width, height, scale=1):
    """A whole picture of the ground, `width` by `height`, for a saved map.
    `scale` enlarges the marks, for a picture drawn large and brought down."""
    from PIL import Image
    scale = max(1, int(scale))
    small = (int(math.ceil(width / scale)), int(math.ceil(height / scale)))
    out = Image.new("RGB", small, background)
    one = tile(kind, background)
    for spot in corners(*small):
        out.paste(one, spot)
    if scale > 1:
        out = out.resize((small[0] * scale, small[1] * scale), Image.BILINEAR)
    return out.crop((0, 0, int(width), int(height)))
