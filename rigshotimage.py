"""The picture side of planning rigs from a picture: opening it, giving
rigshot its grid of colours, and drawing the plan back onto it.

The only module of the rig planner that needs the picture library, which is
brought in when first wanted, so everything else starts without it.
"""

import html
import math
import os

import rigshot as RS

WORK_MOST = 420             # the longest side of the grid the deposit is found on
KINDS = (".bmp", ".png", ".jpg", ".jpeg", ".webp")
FOOT_LINE = 26
INK = (255, 255, 255)
EDGE = (255, 176, 0)
KEEP_OUT = (255, 70, 70)
THIS_LOAD = (255, 176, 0)
LATER_LOAD = (120, 200, 255)
PLACED = (90, 230, 120)
FOOT = (16, 12, 8)


def open_picture(path):
    """The picture at `path`, in full."""
    from PIL import Image
    with Image.open(path) as handle:
        return handle.convert("RGB")


def working(image):
    """A smaller copy to find the deposit on, and how many of the
    picture's own dots go to one of its squares."""
    longest = max(image.size)
    factor = max(1.0, longest / float(WORK_MOST))
    size = (max(1, int(round(image.size[0] / factor))),
            max(1, int(round(image.size[1] / factor))))
    return image.resize(size), factor


def colours_of(small):
    """Hue, strength and brightness of every square, as rigshot reads them."""
    return small.convert("HSV").tobytes()


def session_for(image):
    """(a new planning session, the working copy, the factor) for a picture."""
    small, factor = working(image)
    return RS.Session(small.size[0], small.size[1], colours_of(small)), small, factor


def newest_picture(folder):
    """The newest picture in a folder, or ""."""
    best = ("", 0.0)
    try:
        names = os.listdir(folder)
    except OSError:
        return ""
    for name in names:
        if name.lower().endswith(KINDS):
            path = os.path.join(folder, name)
            try:
                when = os.path.getmtime(path)
            except OSError:
                continue
            if when > best[1]:
                best = (path, when)
    return best[0]


def pictures_folder(home=None):
    """Where the game keeps the pictures it takes."""
    home = home or os.path.expanduser("~")
    return os.path.join(home, "Pictures", "Frontier Developments", "Elite Dangerous")


def _font(size):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(int(size))
    except TypeError:
        return ImageFont.load_default()


def rig_colour(index, locked=False):
    if locked:
        return PLACED
    return THIS_LOAD if index < RS.LOAD else LATER_LOAD


def draw_plan(image, session, factor, lines=None):
    """A copy of the picture with the deposit's edge, the keep-out areas
    and the numbered rigs drawn on, and the plan in words underneath."""
    from PIL import Image, ImageDraw
    lines = RS.summary(session) if lines is None else list(lines)
    width, height = image.size
    out = Image.new("RGB", (width, height + FOOT_LINE * len(lines) + 14), FOOT)
    out.paste(image, (0, 0))
    draw = ImageDraw.Draw(out)
    thick = max(2, int(round(width / 700.0)))

    def at(point):
        return (point[0] + 0.5) * factor, (point[1] + 0.5) * factor

    if len(session.outline) >= 3:
        edge = [at(p) for p in session.outline]
        draw.line(edge + [edge[0]], fill=EDGE, width=thick)
    for x, y, radius in session.zones:
        cx, cy = at((x, y))
        reach = radius * factor
        draw.ellipse((cx - reach, cy - reach, cx + reach, cy + reach),
                     outline=KEEP_OUT, width=thick)
        draw.line((cx - reach * 0.7, cy - reach * 0.7, cx + reach * 0.7, cy + reach * 0.7),
                  fill=KEEP_OUT, width=thick)
    for shape in session.shapes:
        corners = [at(p) for p in shape]
        draw.line(corners + [corners[0]], fill=KEEP_OUT, width=thick)
    if session.nose is not None and session.tail is not None:
        draw.line((at(session.nose), at(session.tail)), fill=INK, width=thick)
    size = max(11, int(round(width / 90.0)))
    font = _font(size)
    dot = size * 0.9
    for index, point in enumerate(session.points):
        cx, cy = at(point)
        colour = rig_colour(index, index in session.locked)
        draw.ellipse((cx - dot, cy - dot, cx + dot, cy + dot), fill=FOOT,
                     outline=colour, width=thick)
        label = str(index + 1)
        box = draw.textbbox((0, 0), label, font=font)
        draw.text((cx - (box[2] - box[0]) / 2.0 - box[0],
                   cy - (box[3] - box[1]) / 2.0 - box[1]), label, fill=colour, font=font)
    foot = _font(max(12, min(20, int(width / 70.0))))
    for n, line in enumerate(lines):
        draw.text((12, height + 8 + n * FOOT_LINE), line, fill=INK, font=foot)
    return out


def save_png(image, path):
    """Write a picture as a PNG carrying nothing but the picture."""
    from PIL import Image
    clean = Image.new("RGB", image.size)
    clean.paste(image)
    clean.save(path, "PNG")
    return path


def page(session, picture_name, lines=None):
    """A page to print: the drawn picture, the plan in words and the table
    of rigs. Text, to be written beside the picture as UTF-8."""
    lines = RS.summary(session) if lines is None else list(lines)
    cells = "".join("<th>%s</th>" % html.escape(h) for h in RS.CSV_HEADERS)
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % html.escape(c) for c in row)
                   for row in session.rows())
    words = "".join("<p>%s</p>" % html.escape(line) for line in lines)
    return ("<!DOCTYPE html>\n<html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
            "<title>Rig plan</title><style>"
            "body{font-family:sans-serif;margin:24px;color:#111}"
            "img{max-width:100%%}table{border-collapse:collapse;margin-top:12px}"
            "td,th{border:1px solid #888;padding:4px 10px;text-align:right}"
            "p{margin:4px 0}</style></head><body><h1>Rig plan</h1>"
            "<img src=\"%s\" alt=\"The deposit with the rigs drawn on\">%s"
            "<table><tr>%s</tr>%s</table></body></html>\n"
            % (html.escape(os.path.basename(picture_name), quote=True), words, cells, body))


def view_fit(size, room):
    """How much to shrink or grow a picture of `size` to sit in `room`."""
    if size[0] <= 0 or size[1] <= 0:
        return 1.0
    return max(0.05, min(room[0] / float(size[0]), room[1] / float(size[1])))


def spacing_ring(scale, spacing):
    """How many squares the spacing is, for drawing a rig's ring."""
    return spacing / scale if scale > 0 else 0.0


def distance_m(session, a, b):
    """Metres between two squares, or 0 with no scale yet."""
    return math.hypot(a[0] - b[0], a[1] - b[1]) * session.scale
