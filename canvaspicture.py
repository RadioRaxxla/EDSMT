"""A canvas as a picture (1.204): what a box shows, painted again off screen.

The overlay's boxes are drawn on plain canvases. To show one somewhere a
window cannot go - inside a headset - it has to be a picture. This module
makes that picture from the canvas's own list of what is on it: every line,
shape and word is read back and painted with Pillow at whatever size is
asked for. Nothing is taken from the screen, so the game's own picture is
never looked at, and the result is as sharp at twice the size as at one.

`paint(canvas, width, height)` is the whole of it. The canvas can be the
toolkit's or anything that answers `find_all`, `type`, `coords` and
`itemconfigure` the same way, which is how it is checked without a display.

The colour the boxes use for "nothing here" (`clear`) comes out see-through,
and a shape filled with a mesh comes out part see-through, as it looks over
the game.

Pillow is needed; `ready()` says whether it is there.
"""

import importlib
import math
import os

# How solid a meshed fill is, by the toolkit's name for the mesh.
MESH = {"gray12": 0.12, "gray25": 0.25, "gray50": 0.5, "gray75": 0.75}

# A typeface by name: (regular file, bold file). Looked for in the system's
# font folders first, then in the app's own fonts folder.
FACES = {
    "consolas": ("consola.ttf", "consolab.ttf"),
    "segoe ui": ("segoeui.ttf", "segoeuib.ttf"),
    "arial": ("arial.ttf", "arialbd.ttf"),
    "courier new": ("cour.ttf", "courbd.ttf"),
    "rajdhani": ("Rajdhani-Medium.ttf", "Rajdhani-Bold.ttf"),
    "share tech mono": ("ShareTechMono-Regular.ttf", "ShareTechMono-Regular.ttf"),
    "dejavu sans mono": ("DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf"),
}
# What stands in when the named face is not on this machine: the app's own.
SPARE_FIXED = ("ShareTechMono-Regular.ttf", "ShareTechMono-Regular.ttf")
SPARE = ("Rajdhani-Medium.ttf", "Rajdhani-Bold.ttf")
FIXED_HINTS = ("mono", "consol", "courier", "fixed")

_fonts = {}


def ready():
    """(True, "") when pictures can be made, else (False, why)."""
    try:
        for name in ("PIL.Image", "PIL.ImageDraw", "PIL.ImageFont", "PIL.ImageColor"):
            importlib.import_module(name)
    except Exception as exc:
        return False, "the Pillow image library is not installed (%s)" % exc
    return True, ""


def font_folders():
    here = os.path.dirname(os.path.abspath(__file__))
    found = [os.path.join(here, "fonts")]
    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    if windir:
        found.insert(0, os.path.join(windir, "Fonts"))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        found.append(os.path.join(local, "Microsoft", "Windows", "Fonts"))
    found += ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF",
              "/usr/share/fonts/dejavu", "/usr/share/fonts/dejavu-sans-mono-fonts"]
    return found


def face_files(family, bold=False):
    """The font files to try for a family, best first."""
    name = str(family or "").strip().lower()
    index = 1 if bold else 0
    tries = []
    if name in FACES:
        tries.append(FACES[name][index])
    spare = SPARE_FIXED if (not name or any(hint in name for hint in FIXED_HINTS)) else SPARE
    tries.append(spare[index])
    return tries


def load_font(family, pixels, bold=False, folders=None):
    """A Pillow font near the one the canvas used. Never raises."""
    from PIL import ImageFont
    pixels = max(4, int(round(pixels)))
    key = (str(family).lower(), pixels, bool(bold))
    if key in _fonts:
        return _fonts[key]
    font = None
    for name in face_files(family, bold):
        for folder in (folders or font_folders()):
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                try:
                    font = ImageFont.truetype(path, pixels)
                except Exception:
                    font = None
                if font is not None:
                    break
        if font is not None:
            break
    if font is None:
        try:
            font = ImageFont.load_default(pixels)
        except Exception:
            font = ImageFont.load_default()
    _fonts[key] = font
    return font


def parse_font(text):
    """(family, size, bold) from a font written the toolkit's way:
    "Consolas 9 bold", "{Segoe UI} 10", or a bare name. A size above nought
    is points, below is pixels, nought is "not said"."""
    text = str(text or "").strip()
    family, rest = text, ""
    if text.startswith("{") and "}" in text:
        end = text.index("}")
        family, rest = text[1:end], text[end + 1:]
    else:
        words = text.split()
        for at, word in enumerate(words):
            if word.lstrip("-").isdigit():
                family, rest = " ".join(words[:at]), " ".join(words[at:])
                break
    size, bold = 0, False
    for word in rest.split():
        if word.lstrip("-").isdigit() and not size:
            size = int(word)
        elif word.lower() == "bold":
            bold = True
    return family.strip(), size, bold


def actual_font(canvas, text):
    """(family, size, bold) as the toolkit itself resolves the font, which
    also answers for a named font; parsed from the words when it cannot be
    asked."""
    tk = getattr(canvas, "tk", None)
    call = getattr(tk, "call", None)
    if callable(call):
        try:
            got = call("font", "actual", text)
            if isinstance(got, str):
                got = tk.splitlist(got)
            pairs = dict(zip([str(item) for item in got[0::2]], got[1::2]))
            return (str(pairs.get("-family", "")), int(pairs.get("-size", 0)),
                    str(pairs.get("-weight", "")).lower() == "bold")
        except Exception:
            pass
    return parse_font(text)


def colour(value, alpha=255, canvas=None):
    """An (r, g, b, a) for a colour written the toolkit's way, or None for
    "no colour"."""
    from PIL import ImageColor
    text = str(value or "").strip()
    if not text:
        return None
    if text.startswith("#") and len(text) == 13:
        text = "#" + text[1:3] + text[5:7] + text[9:11]
    try:
        rgb = ImageColor.getrgb(text)[:3]
    except ValueError:
        rgb = None
        probe = getattr(canvas, "winfo_rgb", None)
        if callable(probe):
            try:
                rgb = tuple(int(part) // 257 for part in probe(text))
            except Exception:
                rgb = None
        if rgb is None:
            return None
    return (rgb[0], rgb[1], rgb[2], int(alpha))


def _value(options, name, default=""):
    """One option out of what itemconfigure answered: the last of its
    tuple is the value now. A plain value is taken as it is."""
    got = options.get(name, default)
    if isinstance(got, (tuple, list)):
        got = got[-1] if got else default
    return got


def _number(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _dashes(value):
    if isinstance(value, (tuple, list)):
        parts = value
    else:
        parts = str(value or "").split()
    out = []
    for part in parts:
        try:
            out.append(max(1.0, float(part)))
        except (TypeError, ValueError):
            return []
    return out


def dash_runs(points, pattern):
    """The drawn stretches of a dashed line through `points`: a list of
    ((x0, y0), (x1, y1)). `pattern` is drawn, gap, drawn, gap ... lengths."""
    if not pattern:
        return list(zip(points, points[1:]))
    if len(pattern) % 2:
        pattern = list(pattern) * 2
    runs, at, left, drawn = [], 0, pattern[0], True
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        length = math.hypot(x1 - x0, y1 - y0)
        if length <= 0:
            continue
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        done = 0.0
        while done < length:
            step = min(left, length - done)
            if drawn:
                runs.append(((x0 + ux * done, y0 + uy * done),
                             (x0 + ux * (done + step), y0 + uy * (done + step))))
            done += step
            left -= step
            if left <= 1e-9:
                at = (at + 1) % len(pattern)
                left, drawn = pattern[at], not drawn
    return runs


def _pairs(coords, scale):
    flat = [_number(value) * scale for value in coords]
    return list(zip(flat[0::2], flat[1::2]))


def _box(coords, scale):
    flat = [_number(value) * scale for value in coords[:4]]
    if len(flat) < 4:
        return None
    return (min(flat[0], flat[2]), min(flat[1], flat[3]),
            max(flat[0], flat[2]), max(flat[1], flat[3]))


def _oval_points(box, start=0.0, extent=360.0, steps=48):
    cx, cy = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
    rx, ry = (box[2] - box[0]) / 2.0, (box[3] - box[1]) / 2.0
    count = max(2, int(steps * abs(extent) / 360.0) + 1)
    out = []
    for index in range(count + 1):
        angle = math.radians(start + extent * index / count)
        out.append((cx + rx * math.cos(angle), cy - ry * math.sin(angle)))
    return out


def wrap(text, limit, measure):
    """`text` broken at spaces so no line is wider than `limit` pixels."""
    if limit <= 0:
        return text
    lines = []
    for line in str(text).split("\n"):
        words, now = line.split(" "), ""
        for word in words:
            trial = word if not now else now + " " + word
            if now and measure(trial) > limit:
                lines.append(now)
                now = word
            else:
                now = trial
        lines.append(now)
    return "\n".join(lines)


class _Painter:
    def __init__(self, canvas, image, scale, clear, point_px, images):
        from PIL import ImageDraw
        self.canvas = canvas
        self.image = image
        self.draw = ImageDraw.Draw(image)
        self.scale = scale
        self.clear = colour(clear) if clear else None
        self.point_px = point_px
        self.images = images or {}

    # -- colours -----------------------------------------------------------

    def ink(self, value, mesh=""):
        """The colour to paint with: see-through for the clear colour."""
        got = colour(value, canvas=self.canvas)
        if got is None:
            return None
        if self.clear is not None and got[:3] == self.clear[:3]:
            return (0, 0, 0, 0)
        share = MESH.get(str(mesh or ""), 1.0)
        return (got[0], got[1], got[2], int(round(255 * share)))

    def shape(self, paint, blended):
        """Run `paint(draw)`: straight onto the picture, or for a part
        see-through colour onto a sheet laid over it."""
        if not blended:
            paint(self.draw)
            return
        from PIL import Image, ImageDraw
        sheet = Image.new("RGBA", self.image.size, (0, 0, 0, 0))
        paint(ImageDraw.Draw(sheet))
        self.image.alpha_composite(sheet)

    # -- one item ----------------------------------------------------------

    def item(self, kind, coords, options):
        if str(_value(options, "state", "")) == "hidden":
            return
        painter = getattr(self, "_" + kind, None)
        if painter is not None:
            painter(coords, options)

    def _width(self, options):
        return max(1, int(round(_number(_value(options, "width", 1), 1.0) * self.scale)))

    def _stroke(self, points, ink, width, pattern, closed=False):
        if ink is None or len(points) < 2:
            return
        if closed:
            points = list(points) + [points[0]]
        scaled = [part * self.scale for part in pattern]
        if scaled:
            for start, end in dash_runs(points, scaled):
                self.draw.line([start, end], fill=ink, width=width)
        else:
            self.draw.line(points, fill=ink, width=width, joint="curve")

    def _line(self, coords, options):
        points = _pairs(coords, self.scale)
        self._stroke(points, self.ink(_value(options, "fill", "")),
                     self._width(options), _dashes(_value(options, "dash", "")))

    def _filled(self, points, options, closed_shape):
        mesh = _value(options, "stipple", "")
        fill = self.ink(_value(options, "fill", ""), mesh)
        outline = self.ink(_value(options, "outline", ""))
        if fill is not None and len(points) >= 3:
            self.shape(lambda draw: draw.polygon(points, fill=fill),
                       blended=0 < fill[3] < 255)
        if outline is not None:
            self._stroke(points, outline, self._width(options),
                         _dashes(_value(options, "dash", "")), closed=closed_shape)

    def _rectangle(self, coords, options):
        box = _box(coords, self.scale)
        if box is None:
            return
        points = [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
        self._filled(points, options, True)

    def _oval(self, coords, options):
        box = _box(coords, self.scale)
        if box is None:
            return
        self._filled(_oval_points(box)[:-1], options, True)

    def _polygon(self, coords, options):
        points = _pairs(coords, self.scale)
        if "outline" not in options:
            options = dict(options, outline="")
        self._filled(points, options, True)

    def _arc(self, coords, options):
        box = _box(coords, self.scale)
        if box is None:
            return
        start = _number(_value(options, "start", 0.0))
        extent = _number(_value(options, "extent", 90.0), 90.0)
        style = str(_value(options, "style", "pieslice") or "pieslice")
        points = _oval_points(box, start, extent)
        if style == "arc":
            # An arc is a line: its colour is the outline's.
            self._stroke(points, self.ink(_value(options, "outline", "")),
                         self._width(options), _dashes(_value(options, "dash", "")))
            return
        if style == "pieslice":
            points = points + [((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)]
        self._filled(points, options, True)

    def _text(self, coords, options):
        text = str(_value(options, "text", ""))
        ink = self.ink(_value(options, "fill", ""))
        if not text or ink is None or len(coords) < 2:
            return
        family, size, bold = actual_font(self.canvas, _value(options, "font", ""))
        if size > 0:
            pixels = size * self.point_px
        elif size < 0:
            pixels = -size
        else:
            pixels = 9 * self.point_px
        font = load_font(family, pixels * self.scale, bold)
        limit = _number(_value(options, "width", 0)) * self.scale
        if limit > 0:
            text = wrap(text, limit, lambda words: self.draw.textlength(words, font=font))
        justify = str(_value(options, "justify", "left") or "left")
        left, top, right, bottom = self.draw.multiline_textbbox(
            (0, 0), text, font=font, align=justify, spacing=2)
        wide, high = right - left, bottom - top
        anchor = str(_value(options, "anchor", "center") or "center")
        x, y = _number(coords[0]) * self.scale, _number(coords[1]) * self.scale
        if anchor == "center":
            x, y = x - wide / 2.0, y - high / 2.0
        else:
            x -= 0 if "w" in anchor else (wide if "e" in anchor else wide / 2.0)
            y -= 0 if "n" in anchor else (high if "s" in anchor else high / 2.0)
        self.draw.multiline_text((x - left, y - top), text, font=font, fill=ink,
                                 align=justify, spacing=2)

    def _image(self, coords, options):
        picture = self.images.get(str(_value(options, "image", "")))
        if picture is None or len(coords) < 2:
            return
        from PIL import Image
        if picture.mode != "RGBA":
            picture = picture.convert("RGBA")
        if self.scale != 1.0:
            picture = picture.resize(
                (max(1, int(round(picture.width * self.scale))),
                 max(1, int(round(picture.height * self.scale)))), Image.BILINEAR)
        anchor = str(_value(options, "anchor", "center") or "center")
        x, y = _number(coords[0]) * self.scale, _number(coords[1]) * self.scale
        if anchor == "center":
            x, y = x - picture.width / 2.0, y - picture.height / 2.0
        else:
            x -= 0 if "w" in anchor else (picture.width if "e" in anchor else picture.width / 2.0)
            y -= 0 if "n" in anchor else (picture.height if "s" in anchor else picture.height / 2.0)
        self.image.alpha_composite(picture, (int(round(x)), int(round(y)))) \
            if 0 <= x and 0 <= y else self._paste_clipped(picture, int(round(x)), int(round(y)))

    def _paste_clipped(self, picture, x, y):
        from PIL import Image
        sheet = Image.new("RGBA", self.image.size, (0, 0, 0, 0))
        sheet.paste(picture, (x, y))
        self.image.alpha_composite(sheet)


def point_pixels(canvas):
    """How many pixels the canvas draws a point of type as."""
    probe = getattr(canvas, "winfo_fpixels", None)
    if callable(probe):
        try:
            got = float(probe("1p"))
            if 0.5 <= got <= 8:
                return got
        except Exception:
            pass
    return 96.0 / 72.0


def paint(canvas, width, height, scale=1.0, clear=None, images=None, point_px=None):
    """The canvas as an RGBA picture of (width x height) * scale pixels.

    `clear` is the colour that means "nothing here": it comes out
    see-through, as does everything nothing was drawn on. `images` gives
    the picture behind each image on the canvas, by the name the canvas
    knows it by. An item that cannot be read is left out; the rest are
    still painted."""
    from PIL import Image
    scale = max(0.25, float(scale))
    size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    painter = _Painter(canvas, picture, scale, clear,
                       point_px if point_px else point_pixels(canvas), images)
    try:
        items = list(canvas.find_all())
    except Exception:
        return picture
    for item in items:
        try:
            kind = str(canvas.type(item))
            coords = list(canvas.coords(item))
            options = canvas.itemconfigure(item) or {}
            painter.item(kind, coords, options)
        except Exception:
            continue
    return picture
