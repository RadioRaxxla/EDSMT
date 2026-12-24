"""The text size for the whole app (1.204): the five choices and the sums.

Settings > Accessibility > Text size picks one. Small is the size EDSMT has
always been; the others make the words, buttons, tables, notes and menus of
every tab and window larger by the same amount. The boxes over the game have
sizes of their own (overlay.TEXT_SIZES) and are not touched by this.

Also the sums for whether words can be read on what is behind them.

No toolkit in here: edsmt.py asks for a figure and draws with it.
"""

SETTING = "app_text_size"
DEFAULT = "small"

# (key kept in settings, its name in Settings, times Small).
SIZES = (
    ("small", "Small (the usual size)", 1.0),
    ("medium", "Medium (15% larger)", 1.15),
    ("large", "Large (30% larger)", 1.3),
    ("xlarge", "Extra large (60% larger)", 1.6),
    ("double", "Double (twice the size, for 4K screens)", 2.0),
)

# The usual pixels to a point at 100% Windows scaling: 96 to an inch.
PX_PER_PT = 96.0 / 72.0

# The height of window one tab needs at Small and 100% to show its filters
# and a useful piece of its table. Under it the tab scrolls.
ROOMY_HEIGHT = 690
# The least the whole window is ever given; under it the map has no room.
LEAST_HEIGHT = 560


def key_of(value):
    """A size's key from whatever settings.json holds; Small when unknown."""
    text = str(value or "").strip().lower()
    return text if text in {key for key, _name, _factor in SIZES} else DEFAULT


def factor(value):
    """How many times Small this size is."""
    key = key_of(value)
    return next(times for name, _label, times in SIZES if name == key)


def scale_of(size, dpi=1.0):
    """The text size and Windows' own scaling together."""
    try:
        dpi = float(dpi)
    except (TypeError, ValueError):
        dpi = 1.0
    if not 0.4 <= dpi <= 10.0:
        dpi = 1.0
    return factor(size) * dpi


def scaled(px, scale):
    """Pixels at Small and 100%, at this scale. Never less than one."""
    if not px:
        return 0
    size = max(1, int(round(abs(px) * float(scale))))
    return size if px > 0 else -size


def font_px(points, size, dpi=1.0, tk_px_per_pt=PX_PER_PT):
    """How tall a font of `points` is drawn, in pixels, on a plain Tk widget.

    At 100% and Small it is what Tk itself would draw. Above 100% Tk may not
    have been told, so whichever is larger of Tk's own figure and Windows'
    scaling is used."""
    try:
        base = float(tk_px_per_pt)
    except (TypeError, ValueError):
        base = PX_PER_PT
    if not base > 0:
        base = PX_PER_PT
    alone = scale_of(DEFAULT, dpi)
    if alone > 1.0:
        base = max(base, PX_PER_PT * alone)
    return max(6, int(round(abs(points) * base * factor(size))))


def clip(want, most):
    """No more than the screen has."""
    return max(1, min(int(want), int(most))) if most and most > 0 else max(1, int(want))


def fits(size, width, height, least_w, least_h=ROOMY_HEIGHT, dpi=1.0):
    """Whether a window of width x height has room for a tab at this size
    without scrolling."""
    scale = scale_of(size, dpi)
    return width >= least_w * scale and height >= least_h * scale


def choices(width, height, least_w, least_h=ROOMY_HEIGHT, dpi=1.0):
    """[(name, key)] for the picker, the ones too big for a full screen of
    width x height saying so. They can still be picked: the tabs scroll, and
    Save is always in view to go back with."""
    out = []
    for key, name, _factor in SIZES:
        if key != DEFAULT and not fits(key, width, height, least_w, LEAST_HEIGHT, dpi):
            name = "%s - too big for this screen" % name
        elif key != DEFAULT and not fits(key, width, height, least_w, least_h, dpi):
            name = "%s - tabs will scroll on this screen" % name
        out.append((name, key))
    return out


def _light(colour):
    """A colour's lightness as WCAG counts it, from #rrggbb."""
    parts = [int(colour.lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(one, other):
    """How far apart two colours are, 1 to 21. Words want 4.5 or more."""
    low, high = sorted((_light(one), _light(other)))
    return (high + 0.05) / (low + 0.05)


def readable(colour, grounds, towards, least=4.5):
    """The colour itself where it can be read on every one of the grounds,
    or the nearest step on the way to `towards` that can."""
    def ok(shade):
        return all(contrast(shade, ground) >= least for ground in grounds)
    pair = [[int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)] for c in (colour, towards)]
    for step in range(0, 101, 2):
        shade = "#%02x%02x%02x" % tuple(
            int(round(a + (b - a) * step / 100.0)) for a, b in zip(*pair))
        if ok(shade):
            return shade
    return towards


def page(view, wanted):
    """(how tall the page is laid out, whether it needs a scroll bar): the
    whole view when the page fits, its own height when it does not."""
    view, wanted = max(1, int(view)), max(1, int(wanted))
    return (view, False) if wanted <= view else (wanted, True)


def offset(top, view, whole):
    """Where the page's top may be: never past either end."""
    return max(0, min(int(top), max(0, int(whole) - int(view))))


def to_show(top, view, whole, start, end):
    """The page's new top that brings start..end into view, moved no further
    than it has to be. Something taller than the view shows its start."""
    if start < top or end - start > view:
        top = start
    elif end > top + view:
        top = end - view
    return offset(top, view, whole)
