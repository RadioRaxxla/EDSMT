"""A site card from Find and Where to land (1.10040, #325).

A site on the community map as a picture: the body's shared finds where
they are, the location asked for in the middle, and one line under it with
what the map knows. Since 1.204 the card round the map is in the one look
every card has (cardlook.py); the map inside it is mapimage's, the same as
the session map, in the map's own colours. Everything here is a plain
function; Pillow is asked for only when a card is drawn.
"""
import time

import cardlook as CL
import mapimage as MI
import sessioncard as SC

SIZE = (1280, 900)                      # the size a site card has always been
LEFT, RIGHT = 56, 1224
MAP_PANEL = (56, 188, 672, 804)
LIST_PANEL = (696, 188, 1224, 804)
PLOT_PX = 600                           # the map inside its panel, square
BADGE_PX = 56
LEGEND_MOST = 12


def _rigs(row):
    try:
        return int(str(row.get("rigs") or "0").strip() or 0)
    except ValueError:
        return 0


def _same(a, b):
    return str(a or "").strip().lower() == str(b or "").strip().lower()


def facts(rows, spot=""):
    """What the map knows about a location (or, with no `spot`, the whole
    body): finds, rigs, the commodities in order of first sighting, who
    found it first, how many are reported worked out, and how many
    locations the body has."""
    mine = [r for r in rows or [] if not spot or _same(r.get("location"), spot)]
    kinds = []
    for r in mine:
        name = str(r.get("commodity") or "").strip()
        if name and name not in kinds:
            kinds.append(name)
    dated = sorted(mine, key=lambda r: str(r.get("when") or ""))
    first = next((str(r.get("cmdr") or "").strip() for r in dated if str(r.get("cmdr") or "").strip()), "")
    return {"finds": len(mine), "rigs": sum(_rigs(r) for r in mine), "commodities": kinds,
            "found_by": first,
            "worked_out": sum(1 for r in mine if str(r.get("amount") or "").lower() == "depleted"),
            "locations": len({str(r.get("location") or "") for r in rows or [] if str(r.get("location") or "")})}


def note(got):
    """The line under the picture."""
    if not got["finds"]:
        return "Nothing shared on this body yet."
    parts = ["%d find%s" % (got["finds"], "" if got["finds"] == 1 else "s"),
             "%d rig%s" % (got["rigs"], "" if got["rigs"] == 1 else "s")]
    parts += got["commodities"][:4]
    line = "Community map: " + ", ".join(parts) + "."
    if got["worked_out"]:
        line += " %d reported worked out." % got["worked_out"]
    if got["found_by"]:
        line += " First found by %s." % got["found_by"]
    return line


def rows_for(rows, spot=""):
    """The rows the picture draws: the location's finds first, then the
    rest of the body marked dim, so the card is about the site and still
    shows the body round it."""
    mine = [dict(r) for r in rows or [] if not spot or _same(r.get("location"), spot)]
    rest = [dict(r, dim=True) for r in rows or [] if spot and not _same(r.get("location"), spot)]
    return mine + rest


def picture_name(system, body, spot="", when=None):
    """site_<system>_<body>_<location>_<yyyymmdd-hhmm>.png, safe on Windows."""
    moment = time.gmtime(when if when is not None else time.time())
    return "site_%s_%s_%s_%s.png" % (MI._clean(system), MI._clean(body), MI._clean(spot or "all", 8),
                                     time.strftime("%Y%m%d-%H%M", moment))


# >>> 1.204 Y row 445: the site card in the one look
def _lines(value, font, room, most=2):
    """`value` in at most `most` lines no wider than `room`; what is left
    over stays on the last one, for the writer to cut."""
    words, out = str(value or "").split(), []
    while words and len(out) < most - 1:
        line = words.pop(0)
        while words and font.getlength(line + " " + words[0]) <= room:
            line += " " + words.pop(0)
        out.append(line)
    if words:
        out.append(" ".join(words))
    return out


def render_site(rows, system="", body="", spot="", when=None, version="", colour=None,
                note="", badge=None):
    """The site card as a Pillow RGB image, and the card's own texts. `rows`
    are those of rows_for; `note` the line of note(). The map's own labels are
    inside the map and are not among the texts. Raises ImportError without
    Pillow."""
    from PIL import ImageDraw

    # The scene says what is on the card; its plot is the map, cut out whole.
    scene = MI.build_scene(rows, system=system, body=body, signal=spot or "", cmdr="", when=when,
                           version=version, colour=colour, note=note,
                           size=(PLOT_PX + 1000, PLOT_PX + 150))     # the map's own legend
                                                                     # falls outside the cut
    x0, y0, x1, y1 = (int(v) for v in scene["plot"])

    img = CL.glass(SIZE)
    draw = ImageDraw.Draw(img)
    written = []
    text = CL.writer(draw, written, SC.style_font)

    # The frame: what, where, when; a rule; which signal and how much.
    text((LEFT, 34), "EDSMT COMMUNITY SITE", "semi", 24, CL.MUTED)
    text((RIGHT, 34), scene["stamp"], "semi", 24, CL.MUTED, anchor="ra")
    text((LEFT, 64), body or system or "Mining map", "bold", 58, CL.TEXT, room=RIGHT - LEFT, least=30)
    CL.rule(draw, LEFT, RIGHT, 140)
    counted = " \u00b7 ".join(p for p in scene["sub"].split("   ") if p)
    wide = text((RIGHT, 150), counted, "medium", 22, CL.MUTED, anchor="ra")
    end = RIGHT - wide - 24
    x = LEFT
    signal = " ".join(str(spot or "").split())
    if signal:
        x += text((x, 150), "Signal %s" % signal, "semi", 22, CL.AMBER, room=300) + 14
    if system and body:
        text((x, 150), system, "medium", 22, CL.MUTED, room=max(60, end - x))

    CL.panel(draw, MAP_PANEL)
    CL.panel(draw, LIST_PANEL)
    plot = MI.draw_scene(scene).crop((x0, y0, x1, y1))
    img.paste(plot, (MAP_PANEL[0] + (MAP_PANEL[2] - MAP_PANEL[0] - plot.size[0]) // 2,
                     MAP_PANEL[1] + (MAP_PANEL[3] - MAP_PANEL[1] - plot.size[1]) // 2))

    # What is there, and each find.
    px0, py0, px1, py1 = LIST_PANEL
    left, right = px0 + 20, px1 - 20

    def dot(y, fill, outline=None, r=7, line=1):
        draw.ellipse((left + 8 - r, y - r, left + 8 + r, y + r), fill=fill, outline=outline, width=line)

    y = py0 + 14
    text((left, y), "DEPOSITS", "semi", 22, CL.AMBER)
    y += 32
    for name, entry in scene["legend"][:LEGEND_MOST]:
        dot(y + 11, entry["colour"])
        detail = "%d find%s" % (entry["finds"], "" if entry["finds"] == 1 else "s")
        if entry["rigs"]:
            detail += " \u00b7 %dR" % entry["rigs"]
        if entry["depleted"]:
            detail += " \u00b7 %d depleted" % entry["depleted"]
        used = text((right, y), detail, "medium", 18, CL.MUTED, anchor="ra")
        text((left + 24, y - 1), name, "medium", 22, CL.TEXT, room=right - left - 24 - used - 14)
        y += 26
    if len(scene["legend"]) > LEGEND_MOST:
        text((left + 24, y), "+ %d more" % (len(scene["legend"]) - LEGEND_MOST), "medium", 18, CL.FAINT)
        y += 24
    patch = scene["patch"]
    if patch:
        y += 10
        dot(y + 11, None, CL.GOLD, r=8, line=2)
        used = text((right, y), "%dR \u00b7 %d finds" % (patch["rigs"], patch["count"]),
                    "medium", 18, CL.MUTED, anchor="ra")
        text((left + 24, y), "BEST PATCH", "semi", 20, CL.GOLD, room=right - left - 24 - used - 14)
        y += 24
        text((left + 24, y), ", ".join(patch["commodities"]), "medium", 18, CL.MUTED,
             room=right - left - 24)
        y += 26
    if scene["top_patches"]:
        dot(y + 11, None, CL.GOLD, r=8)
        wide = text((left + 24, y), "TOP PATCHES", "semi", 20, CL.GOLD)
        text((right, y), " \u00b7 ".join("%d: %dR" % (p["n"], p["rigs"]) for p in scene["top_patches"]),
             "medium", 18, CL.MUTED, room=right - left - 24 - wide - 14, anchor="ra")
        y += 26

    finds = sorted(scene["markers"], key=lambda m: m["from_centre_m"])
    if finds:
        y += 8
        text((left, y), "FINDS", "semi", 22, CL.AMBER)
        y += 30
    fit = max(0, int((py1 - 10 - y) // 22))
    if len(finds) > fit:
        fit = max(0, fit - 1)           # a line to say how many are not listed
    for marker in finds[:fit]:
        name = marker["commodity"] or "Unknown"
        if marker["rigs"]:
            name += "  %sR" % marker["rigs"]
        where = [" / ".join(p for p in (marker["amount"], marker["density"]) if p),
                 MI.metres_text(marker["from_centre_m"]), marker["compass"],
                 MI.position_text(marker["position"])]
        dot(y + 10, CL.PANEL if marker["hollow"] else marker["colour"], marker["colour"], r=5,
            line=2 if marker["hollow"] else 1)
        used = text((right, y), " \u00b7 ".join(p for p in where if p), "medium", 17, CL.MUTED,
                    room=right - left - 150, anchor="ra")
        text((left + 24, y), name, "medium", 18, CL.MUTED if marker["hollow"] else CL.TEXT,
             room=right - left - 24 - used - 12)
        y += 22
    if len(finds) > fit:
        text((left + 24, y), "+ %d more" % (len(finds) - fit), "medium", 17, CL.FAINT)

    # What the map knows, across the whole card, and the foot.
    y = 816
    for line in _lines(scene["note"], SC.style_font("medium", 22), RIGHT - LEFT - 80):
        text((LEFT, y), line, "medium", 22, CL.TEXT, room=RIGHT - LEFT - 80, least=18)
        y += 26
    CL.foot(img, text, MI.SITE, version, badge, BADGE_PX)
    return img, written
# <<< 1.204 Y row 445
