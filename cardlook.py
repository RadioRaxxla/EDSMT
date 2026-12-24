"""One look for every card and every stream page (1.204).

The weekly card's design - dark glass over a faint grid, a bar of amber,
panels with a thin edge, Rajdhani for words and Share Tech Mono for figures -
is the one the session card was drawn in. This file holds it once, so the
session card (sessioncard.py), the OBS pages (streamout.py), the second
screen and the posts to a Discord channel (edonline.py) take the same
colours, type and shape from one place and cannot drift apart.

Plain values and strings, and the few strokes every picture card is made
with. No Tk. The imaging library is asked for only when a card is drawn, so
the pages take the values without it.
"""

# Colours, as (red, green, blue).
INK = (5, 9, 20)
PANEL = (11, 19, 34)
EDGE = (38, 54, 80)
GRID = (10, 17, 31)
AMBER = (240, 160, 48)
GOLD = (255, 200, 96)
TEXT = (228, 234, 244)
MUTED = (146, 158, 178)
FAINT = (80, 94, 118)

# The type: the files that ship in fonts/ (SIL Open Font License), by the
# name a page asks for them by.
FONT_FILES = {
    "rajdhani-bold.ttf": "Rajdhani-Bold.ttf",
    "rajdhani-semibold.ttf": "Rajdhani-SemiBold.ttf",
    "rajdhani-medium.ttf": "Rajdhani-Medium.ttf",
    "sharetechmono.ttf": "ShareTechMono-Regular.ttf",
}
WORDS_STACK = '"EDSMT Rajdhani", Rajdhani, "Segoe UI", "DejaVu Sans", sans-serif'
FIGURES_STACK = '"EDSMT Share Tech Mono", "Share Tech Mono", Consolas, "DejaVu Sans Mono", monospace'


def hex_of(colour):
    """(r, g, b) as "#rrggbb"."""
    return "#%02x%02x%02x" % tuple(int(part) for part in colour)


def number_of(colour):
    """(r, g, b) as the one number Discord takes for an embed's stripe."""
    red, green, blue = (int(part) for part in colour)
    return (red << 16) | (green << 8) | blue


EMBED_COLOUR = number_of(AMBER)


def web_colours():
    """The page's colour names, in the card's colours, for where the app
    gives no theme of its own."""
    return {"orange": hex_of(AMBER), "amber": hex_of(GOLD), "text": hex_of(TEXT),
            "dim": hex_of(MUTED), "void": hex_of(INK), "green": "#35d07f",
            "red": "#d1483a", "cyan": "#37c6d4"}


# The shape a page wears: the variables the card colours stand behind, the
# faces, and the glass every box on a page is made of.
CSS = """@font-face { font-family: "EDSMT Rajdhani"; font-weight: 400 600; src: url("/font/rajdhani-medium.ttf") format("truetype"); }
@font-face { font-family: "EDSMT Rajdhani"; font-weight: 700; src: url("/font/rajdhani-bold.ttf") format("truetype"); }
@font-face { font-family: "EDSMT Share Tech Mono"; font-weight: 400 700; src: url("/font/sharetechmono.ttf") format("truetype"); }
:root { --orange: %(amber)s; --amber: %(gold)s; --text: %(text)s; --dim: %(muted)s;
        --void: %(ink)s; --green: #35d07f; --red: #d1483a; --cyan: #37c6d4;
        --edge: %(edge)s; --grid: %(grid)s; --panel: rgba(11, 19, 34, 0.78);
        --words: %(words)s; --figures: %(figures)s;
        --glassgrid: linear-gradient(var(--grid) 1px, transparent 1px),
                     linear-gradient(90deg, var(--grid) 1px, transparent 1px); }
.value, .figure, .big { font-family: var(--figures); }""" % {
    "amber": hex_of(AMBER), "gold": hex_of(GOLD), "text": hex_of(TEXT), "muted": hex_of(MUTED),
    "ink": hex_of(INK), "edge": hex_of(EDGE), "grid": hex_of(GRID),
    "words": WORDS_STACK, "figures": FIGURES_STACK}


def page_root(colours, alpha):
    """The first colours of a page's style sheet, over CSS above: the theme's
    own by name, and the panel behind the words, the ground seen through."""
    ground = tuple(int(colours["void"][i:i + 2], 16) for i in (1, 3, 5))
    return ":root { %s\n        --panel: rgba(%d, %d, %d, %s); }" % (
        (" ".join("--%s: %s;" % item for item in colours.items()),) + ground + (alpha,))


# What a box on a page is made of: the card's dark glass, its faint grid and
# its thin edge, in place of a plain wash.
GLASS = ("background-color: var(--panel); background-image: var(--glassgrid); "
         "background-size: 32px 32px; box-shadow: inset 0 0 0 1px var(--edge);")


# -- the strokes of a picture card ---------------------------------------------

def glass(size, glow=True):
    """The dark cockpit glass a card is drawn on: the ink, its faint grid and
    the bar of amber; `glow` the warm light in the top right of a large one."""
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGB", size, INK)
    draw = ImageDraw.Draw(img)
    for x in range(0, size[0], 48):
        draw.line((x, 0, x, size[1]), fill=GRID)
    for y in range(0, size[1], 48):
        draw.line((0, y, size[0], y), fill=GRID)
    if glow:
        light = Image.new("L", size, 0)
        ImageDraw.Draw(light).ellipse((size[0] - 520, -360, size[0] + 320, 300), fill=70)
        light = light.filter(ImageFilter.GaussianBlur(90))
        img = Image.composite(Image.new("RGB", size, (70, 44, 12)), img, light)
    ImageDraw.Draw(img).rectangle((0, 0, size[0], 4), fill=AMBER)
    return img


def brackets(draw, box, colour=AMBER, length=16, width=3):
    """The amber corners round a panel."""
    x0, y0, x1, y1 = box
    for (x, y, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        draw.line((x, y, x + dx * length, y), fill=colour, width=width)
        draw.line((x, y, x, y + dy * length), fill=colour, width=width)


def panel(draw, box):
    """A bracketed panel: the glass box with its thin edge."""
    draw.rounded_rectangle(box, radius=6, fill=PANEL, outline=EDGE, width=1)
    brackets(draw, box)


def rule(draw, left, right, y):
    """The line under a card's heading: a stroke of amber, then the thin edge."""
    draw.line((left, y, left + 140, y), fill=AMBER, width=4)
    draw.line((left + 150, y, right, y), fill=EDGE, width=1)


def writer(draw, written, face):
    """The one way words go on a card. `face` answers the type for a kind and
    a size; every line written is added to `written`. With `room`, the type is
    made smaller first and the line cut short only then. Answers the width."""

    def text(xy, value, kind, size, fill, room=None, anchor="la", least=None):
        value = " ".join(str(value).split())
        font = face(kind, size)
        if room:
            least = least or max(12, int(size * 0.6))
            while font.getlength(value) > room and size > least:
                size -= 2
                font = face(kind, size)
            if font.getlength(value) > room:
                while len(value) > 2 and font.getlength(value + "\u2026") > room:
                    value = value[:-1]
                value = value.rstrip() + "\u2026"
        written.append(value)
        try:
            draw.text(xy, value, font=font, fill=fill, anchor=anchor)
        except ValueError:
            draw.text(xy, value, font=font, fill=fill)
        return font.getlength(value)

    return text


def foot(img, text, site, version="", badge=None, badge_px=56):
    """A large card's foot: where to find it, the version, the badge."""
    from PIL import Image
    width, height = img.size
    text((56, height - 18), site, "semi", 26, AMBER, anchor="ls")
    text((width - 24 - badge_px - 16, height - 18), ("EDSMT %s" % version) if version else "EDSMT",
         "medium", 22, FAINT, anchor="rs")
    if badge is not None:
        mark = badge.convert("RGBA").resize((badge_px, badge_px), Image.LANCZOS)
        img.paste(mark, (width - 24 - badge_px, height - 16 - badge_px), mark)
