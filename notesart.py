"""The look of the patch notes (1.204): one design for every Radio Raxxla app.

Every release is a station on a radio dial. The banner's needle sits on the
version; on the strip over each section it moves to that section. The colours,
sizes and places below are the shared design's own, written in its units: a
picture 1600 across. Every word, the dial and its needle are drawn here with
Pillow at the width the window has, so they stay sharp at every text size.
Behind them are the Rhino and the badge EDSMT already ships and a drawn
night sky; without those files the rest is drawn all the same. A finished
picture is kept, so the same one is not drawn twice.

Pictures out, no toolkit: the window in edsmt.py puts them on screen.
`ready()` says whether they can be made.
"""

import collections
import functools
import os
import random

# The design's colours.
GROUND = (5, 5, 5)            # #050505  behind everything
ORANGE = (255, 122, 24)       # #ff7a18  the version, the titles, the Beta tag
AMBER = (255, 181, 106)       # #ffb56a  the app's name and the corners
PALE = (255, 220, 180)        # #ffdcb4  the line, and where the needle is
STATION = (196, 110, 40)      # #c46e28  the other stations on the dial
NOTCH = (196, 90, 16)         # #c45a10  the dial's small marks

# What a picture is drawn in. The design's own, or, for a theme made to be
# read more easily, that theme's colours with no pictures behind.
Look = collections.namedtuple("Look", "ground orange amber pale station notch pictures")
DESIGN = Look(GROUND, ORANGE, AMBER, PALE, STATION, NOTCH, True)

# The design's sizes, in its own units.
WIDE, BANNER_HIGH, STRIP_HIGH = 1600, 590, 262
DIAL_TYPE = 36                # the smallest words on a picture
LEAST_TYPE = 12               # and the fewest pixels they are drawn at, at Small
LINE_STEP, LINE_WIDE = 52, 860
LINE_TYPE = 44

BOLD, WORDS, FIGURES = "Rajdhani-Bold.ttf", "Rajdhani-SemiBold.ttf", "ShareTechMono-Regular.ttf"
BADGE, RHINO = "edsmt-badge-256.png", "rhino-about.png"
# What is behind a section: a part of the Rhino as (left, top, width) in the
# design's units, or, for a title not here, the sky.
PLACES = {"new": (-460, -790, 2160), "fixed": (-420, -400, 2300)}


def hex_of(colour):
    return "#%02x%02x%02x" % tuple(colour)


def theme_look(ground, orange, amber, pale, station, notch):
    """A theme's own colours ("#rrggbb") as a look with no pictures."""
    return Look(*[tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
                  for c in (ground, orange, amber, pale, station, notch)], False)


def ready(fonts):
    """Whether the pictures can be drawn: Pillow and the type are there."""
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk  # noqa: F401
    except Exception:
        return False
    return all(os.path.isfile(os.path.join(fonts, name)) for name in (BOLD, WORDS, FIGURES))


def unit(width, text=1.0, tallest=None):
    """Pixels to one of the design's units: the width decides, a banner no
    taller than `tallest`, and never so few that the dial cannot be read at
    this text size."""
    most = width / WIDE
    if tallest:
        most = min(most, tallest / BANNER_HIGH)
    return max(most, LEAST_TYPE * text / DIAL_TYPE)


@functools.lru_cache(maxsize=96)
def _face(folder, name, size):
    from PIL import ImageFont
    return ImageFont.truetype(os.path.join(folder, name), size)


@functools.lru_cache(maxsize=8)
def _file(path):
    from PIL import Image
    with Image.open(path) as source:
        return source.convert("RGBA" if source.mode == "RGBA" else "RGB")


def wrap(text, face, room):
    """The words in lines no wider than `room`; a word is never cut."""
    lines = []
    for word in str(text or "").split():
        if lines and face.getlength(lines[-1] + " " + word) <= room:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines


class _Sheet:
    """One picture being drawn, addressed in the design's units."""

    def __init__(self, width, height, u, fonts, look):
        from PIL import Image, ImageDraw
        self.u, self.fonts, self.look = u, fonts, look
        self.wide, self.high = width / u, height / u
        self.img = Image.new("RGB", (width, height), look.ground)
        self.draw = ImageDraw.Draw(self.img)

    def px(self, value):
        return int(round(value * self.u))

    def face(self, name, size):
        return _face(self.fonts, name, max(6, self.px(size)))

    def length(self, text, name, size, spread=0.0):
        return self.face(name, size).getlength(text) / self.u + spread * size * len(text)

    def fitted(self, text, name, size, room):
        """The size, or the largest under it the words fit the room at."""
        long = self.length(text, name, size)
        return size if long <= room else size * room / long * 0.99

    def text(self, x, y, text, name, size, fill, spread=0.0, middle=False, dark=False):
        """Words from x, standing on y; `spread` is the gap put between
        letters, as a part of the size; `dark` keeps the ground behind
        them, over a picture."""
        face = self.face(name, size)
        if middle:
            x -= self.length(text, name, size, spread) / 2 - spread * size / 2
        if not spread:
            self.draw.text((x * self.u, y * self.u), text, font=face, fill=fill, anchor="ls",
                           stroke_width=max(1, self.px(5)) if dark else 0, stroke_fill=self.look.ground)
            return
        at = x * self.u
        for letter in text:
            self.draw.text((at, y * self.u), letter, font=face, fill=fill, anchor="ls")
            at += face.getlength(letter) + spread * size * self.u

    def glowing(self, x, y, text, name, size, strength, reach):
        """Orange words with the light they give off."""
        if not self.look.pictures:
            self.text(x, y, text, name, size, self.look.orange)
            return
        from PIL import Image, ImageDraw, ImageFilter
        small = 4
        mask = Image.new("L", (self.img.width // small + 1, self.img.height // small + 1), 0)
        ImageDraw.Draw(mask).text((x * self.u / small, y * self.u / small), text, fill=255, anchor="ls",
                                  font=_face(self.fonts, name, max(4, self.px(size) // small)))
        mask = mask.filter(ImageFilter.GaussianBlur(max(1, reach * self.u / small)))
        mask = mask.resize(self.img.size, Image.BILINEAR).point([int(v * strength) for v in range(256)])
        self.img.paste(self.look.orange, (0, 0), mask)
        self.text(x, y, text, name, size, self.look.orange)

    def picture(self, source, left, top, wide, bright):
        """A picture behind the words, `wide` units across. Only the part
        that shows is made larger."""
        from PIL import Image
        want = (self.px(wide), max(1, int(round(self.px(wide) * source.height / source.width))))
        at = (self.px(left), self.px(top))
        part = [max(0, -at[0]), max(0, -at[1]),
                min(want[0], self.img.width - at[0]), min(want[1], self.img.height - at[1])]
        if part[2] <= part[0] or part[3] <= part[1]:
            return
        by = source.width / want[0]
        shown = source.convert("RGB").resize((part[2] - part[0], part[3] - part[1]), Image.BICUBIC,
                                             box=[min(v * by, most) for v, most in zip(part, source.size * 2)])
        shown = shown.point([min(255, int(v * bright)) for v in range(256)] * 3)
        self.img.paste(shown, (max(0, at[0]), max(0, at[1])))

    def shade(self, stops, along=True, top=0.0):
        """The ground laid over the picture: (where, how solid) from left to
        right, or from `top` down to the foot."""
        from PIL import Image
        steps = 128
        row = []
        for i in range(steps):
            at = i / (steps - 1)
            before = [s for s in stops if s[0] <= at][-1]
            after = next((s for s in stops if s[0] > at), before)
            part = (at - before[0]) / (after[0] - before[0]) if after[0] > before[0] else 0
            row.append(int(255 * (before[1] + (after[1] - before[1]) * part)))
        first = self.px(top)
        size = (self.img.width, self.img.height - first)
        mask = Image.new("L", (steps, 1) if along else (1, steps))
        mask.putdata(row)
        self.img.paste(self.look.ground, (0, first), mask.resize(size, Image.BILINEAR))

    def lines(self):
        """The screen's fine lines."""
        if not self.look.pictures:
            return
        from PIL import Image
        step = max(3, self.px(6))
        thick = max(1, self.px(2))
        mask = Image.new("L", (1, self.img.height))
        mask.putdata([51 if y % step < thick else 0 for y in range(self.img.height)])
        self.img.paste(self.look.ground, (0, 0), mask.resize(self.img.size, Image.NEAREST))

    def corners(self):
        inset, long, thick = 14, 44, max(1, self.px(5))
        w, h = self.img.size
        a, b = self.px(inset), self.px(inset + long)
        for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
            for box in ((a, a, b, a + thick - 1), (a, a, a + thick - 1, b)):
                x0, y0, x1, y1 = box
                if x:
                    x0, x1 = w - 1 - x1, w - 1 - x0
                if y:
                    y0, y1 = h - 1 - y1, h - 1 - y0
                self.draw.rectangle((x0, y0, x1, y1), fill=self.look.amber)

    def dial(self, stops, at, pad, size=DIAL_TYPE):
        """The radio dial along the foot, its needle on station `at`. A
        station whose name would print over another's gives way."""
        from PIL import Image, ImageDraw, ImageFilter
        foot, count = self.high, max(1, len(stops) - 1)
        step = (self.wide - 2 * pad) / count
        where = [pad + i * step for i in range(len(stops))] if len(stops) > 1 else [pad]
        gap = step / 10 if len(stops) > 1 else 40.0
        first = -int(pad / gap)
        for k in range(first, int((self.wide - pad) / gap) + 1):
            x = pad + k * gap
            station = k % 10 == 0 and 0 <= k <= (len(stops) - 1) * 10
            tall = 40 if station else 28 if k % 5 == 0 else 18
            thick = max(1, self.px(5 if station else 3))
            left = self.px(x) - thick // 2
            self.draw.rectangle((left, self.px(foot - tall), left + thick - 1, self.img.height),
                                fill=self.look.orange if station else tuple(int(v * 0.75) for v in self.look.notch))
        taken = []
        for i in [at] + [n for n in range(len(stops)) if n != at]:
            if not stops[i]:
                continue
            half = self.length(stops[i], FIGURES, size, 0.05) / 2 + 12
            if any(where[i] - half < right and where[i] + half > left for left, right in taken):
                continue
            taken.append((where[i] - half, where[i] + half))
            self.text(where[i], foot - 54, stops[i], FIGURES, size,
                      self.look.pale if i == at else self.look.station, 0.05, middle=True)
        needle = where[at]
        room = (self.px(120), self.px(100))
        glow = Image.new("L", room, 0)
        ImageDraw.Draw(glow).rectangle((self.px(48), self.px(52), self.px(72), room[1]), fill=255)
        glow = glow.filter(ImageFilter.GaussianBlur(max(1, self.px(10))))
        self.img.paste(self.look.orange, (self.px(needle - 60), self.img.height - room[1]), glow)
        half = max(1, self.px(5))
        self.draw.rectangle((self.px(needle) - half, self.px(foot - 46), self.px(needle) + half - 1,
                             self.img.height), fill=self.look.pale)
        self.draw.polygon([(self.px(needle + dx), self.px(foot + dy))
                           for dx, dy in ((-22, -112), (22, -112), (0, -90))], fill=self.look.orange)


def _said(width, u, fonts, text, size):
    """A line under a title, wrapped to the picture."""
    if not text:
        return []
    face = _face(fonts, WORDS, max(6, int(round(size * u))))
    return wrap(text, face, min(LINE_WIDE * u, width - 132 * u))


def banner_size(width, u, fonts, line=""):
    more = max(0, len(_said(width, u, fonts, line, LINE_TYPE)) - 1)
    return int(width), int(round((BANNER_HIGH + LINE_STEP * more) * u))


@functools.lru_cache(maxsize=4)
def banner(width, u, fonts, images, app, version, stops, at, line="", look=DESIGN):
    """The top of one version's notes."""
    from PIL import Image
    sheet = _Sheet(*banner_size(width, u, fonts, line), u, fonts, look)
    if look.pictures:
        try:
            rhino = _file(os.path.join(images, RHINO))
            across = 1120 * max(1.0, sheet.high / BANNER_HIGH)
            sheet.picture(rhino, sheet.wide - across + 60, -20, across, 1.4)
            # Dark under the words, and the picture's own edge never shows.
            edge = max(0.0, (sheet.wide - across + 60) / sheet.wide)
            sheet.shade(((0, 1.0), (edge, 1.0), (edge + 0.3 * (1 - edge), 0.45),
                         (edge + 0.55 * (1 - edge), 0.0), (1, 0.0)))
        except OSError:
            pass                  # without its picture it is still a banner
        light = Image.radial_gradient("L").point([int(max(0, 178 - v) * 0.3) for v in range(256)])
        light = light.resize((sheet.px(1100), sheet.px(700)), Image.BILINEAR)
        sheet.img.paste(look.orange, (sheet.px(290 - 550), sheet.px(270 - 350)), light)
    if look.pictures:             # and the foot is dark behind the dial
        sheet.shade(((0, 0.0), (0.45, 0.82), (1, 0.96)), along=False, top=sheet.high - 160)
    sheet.lines()
    left = 64
    try:
        size = sheet.px(132)
        badge = _file(os.path.join(images, BADGE)).resize((size, size), Image.BICUBIC, reducing_gap=2.0)
        sheet.img.paste(badge, (sheet.px(60), sheet.px(40)), badge)
        left = 216
    except OSError:
        pass
    sheet.text(left, 106, app.upper(), BOLD, 84, look.amber, 0.04)
    sheet.text(left + 2, 160, "PATCH NOTES", FIGURES, 40, look.orange, 0.2)
    size = sheet.fitted(version, BOLD, 250 if len(version) <= 5 else 225, sheet.wide - 110)
    sheet.glowing(54, 300 + 0.29 * size, version, BOLD, size, 0.75, 28)
    for i, words in enumerate(_said(width, u, fonts, line, LINE_TYPE)):
        sheet.text(66, 436 + i * LINE_STEP, words, WORDS, LINE_TYPE, look.pale, dark=True)
    sheet.dial(stops, at, 150)
    sheet.corners()
    return sheet.img


@functools.lru_cache(maxsize=1)
def _sky():
    """A night sky with a band of cloud across it: a made pattern, the same
    each time."""
    from PIL import Image, ImageChops
    dice = random.Random(1204)
    wide, high = 960, 240
    cloud = Image.new("L", (wide, high), 0)
    for cells, share in ((24, 0.45), (60, 0.33), (150, 0.22)):
        part = Image.new("L", (cells, max(4, cells // 4)))
        part.putdata([int(dice.randrange(256) * share) for _ in range(part.width * part.height)])
        cloud = ImageChops.add(cloud, part.resize((wide, high), Image.BICUBIC))
    cloud = cloud.point([max(0, min(255, int((v - 95) * 3))) for v in range(256)])
    band = Image.radial_gradient("L").point([max(0, min(255, int((170 - v) * 1.7))) for v in range(256)])
    band = band.resize((760, 330), Image.BILINEAR).rotate(24, Image.BILINEAR, expand=True)
    held = Image.new("L", (wide, high), 0)
    held.paste(band, (230, (high - band.height) // 2))
    sky = Image.composite(Image.new("RGB", (wide, high), (150, 98, 66)),
                          Image.new("RGB", (wide, high), (9, 9, 14)), ImageChops.multiply(cloud, held))
    for _ in range(900):
        shine = dice.choice((50, 70, 90, 110, 110, 150, 235))
        sky.putpixel((dice.randrange(wide), dice.randrange(high)), (shine, shine, min(255, shine + 14)))
    return sky


def strip_size(width, u, fonts, detail=""):
    more = len(_said(width, u, fonts, detail, LINE_TYPE))
    return int(width), int(round((STRIP_HIGH + (LINE_STEP * more + 6 if more else 0)) * u))


@functools.lru_cache(maxsize=12)
def strip(width, u, fonts, images, title, detail, stops, at, look=DESIGN):
    """The strip over one section."""
    sheet = _Sheet(*strip_size(width, u, fonts, detail), u, fonts, look)
    if look.pictures:
        place = PLACES.get(title.lower())
        try:
            if place:
                sheet.picture(_file(os.path.join(images, RHINO)), place[0] + sheet.wide - WIDE, place[1],
                              place[2], 1.5)
            else:
                sheet.picture(_sky(), 0, 0, max(sheet.wide, sheet.high * 4), 1.5)
        except OSError:
            pass
        # Words under the title reach over the picture.
        sheet.shade(((0, 1.0), (0.5, 0.86), (0.85, 0.3), (1, 0.1)) if detail else
                    ((0, 1.0), (0.3, 0.86), (0.66, 0.05), (1, 0.05)))
    if look.pictures:             # and the foot is dark behind the dial
        sheet.shade(((0, 0.0), (0.45, 0.82), (1, 0.96)), along=False, top=sheet.high - 160)
    sheet.lines()
    shown = title.upper()
    size = sheet.fitted(shown, BOLD, 116, sheet.wide - 124)
    sheet.glowing(62, 122, shown, BOLD, size, 0.6, 20)
    for i, words in enumerate(_said(width, u, fonts, detail, LINE_TYPE)):
        sheet.text(66, 178 + i * LINE_STEP, words, WORDS, LINE_TYPE, look.pale, dark=True)
    sheet.dial(stops, at, 200)
    sheet.corners()
    return sheet.img


def beta_mark(px, fonts, look=DESIGN):
    """The Beta tag: a dark B on orange, as in every app's notes."""
    from PIL import Image, ImageDraw
    big = 4 * px
    img = Image.new("RGB", (big, big), look.orange)
    ImageDraw.Draw(img).text((big / 2, big * 0.86), "B", font=_face(fonts, BOLD, int(big * 0.98)),
                             fill=look.ground, anchor="ms")
    return img.resize((px, px), Image.LANCZOS)


def tick_mark(px, look=DESIGN):
    """What stands before something fixed."""
    from PIL import Image, ImageDraw
    big = 4 * px
    img = Image.new("RGB", (big, big), look.ground)
    ImageDraw.Draw(img).line([(big * x / 128, big * y / 128) for x, y in ((14, 64), (48, 98), (114, 24))],
                             fill=look.orange, width=max(1, int(big * 14 / 128)), joint="curve")
    return img.resize((px, px), Image.LANCZOS)


def notch_mark(px, look=DESIGN):
    """What stands before anything else: one mark of the dial."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (px, px), look.ground)
    thick = max(2, px // 5)
    left = (px - thick) // 2
    ImageDraw.Draw(img).rectangle((left, px // 8, left + thick - 1, px - px // 8), fill=look.orange)
    return img
