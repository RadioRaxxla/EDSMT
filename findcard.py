"""A find as a picture card (1.204), in the one look every card has.

A deposit just marked, drawn the way the session card is drawn - the same
dark glass, amber bar, panels and type (cardlook.py, sessioncard.py) - to
go with the post to a Discord channel. It says what was found, how good it
is and on which body; never a position on the body.

Plain functions. Pillow is asked for only when a card is drawn.
"""
import io
import re
import time

import cardlook as CL
import mapimage as MI
import sessioncard as SC
import survey as SV

SIZE = (1200, 440)
LEFT, RIGHT = 48, 1152
TILES = (236, 372)          # the row of tiles, top and bottom
GAP = 20
BADGE_PX = 44
SITE = MI.SITE


def _words(value):
    return " ".join(str(value or "").split())


def find_facts(deposit, cmdr="", hide=None, when=None):
    """What the card says, from a deposit as the survey keeps it. `hide` is
    streamer mode's rule for a line of text: the system, the body and the
    signal's name pass through it. Never raises."""
    deposit = deposit if isinstance(deposit, dict) else {}
    hide = hide or (lambda text: text)
    rigs = _words(deposit.get("rigs"))
    moment = time.gmtime(time.time() if when is None else when)
    return {
        "commodity": SV.canonical(_words(deposit.get("commodity") or deposit.get("type"))) or "Deposit",
        "rigs": int(rigs) if rigs.isdigit() else 0,
        "amount": _words(deposit.get("amount")),
        "density": _words(deposit.get("density")),
        "system": _words(hide(_words(deposit.get("system")))),
        "body": _words(hide(_words(deposit.get("body")))),
        "signal": _words(hide(_words(deposit.get("location")))),
        "cmdr": _words(cmdr),
        "date": time.strftime("%d %b %Y", moment).lstrip("0"),
    }


def tiles(facts):
    """The tiles as (big figure, label), leaving out what was not said."""
    out = []
    if facts.get("rigs"):
        out.append((str(facts["rigs"]), "Rig" if facts["rigs"] == 1 else "Rigs"))
    if facts.get("amount"):
        out.append((facts["amount"], "Amount"))
    if facts.get("density"):
        out.append((facts["density"], "Density"))
    return out


def card_name(deposit, when=None):
    """find_<commodity>_<yyyymmdd-hhmmss>.png, safe on Windows."""
    deposit = deposit if isinstance(deposit, dict) else {}
    name = re.sub(r"[^A-Za-z0-9]+", "-", _words(deposit.get("commodity") or "deposit")).strip("-").lower()
    return "find_%s_%s.png" % (name or "deposit",
                               time.strftime("%Y%m%d-%H%M%S", time.gmtime(time.time() if when is None else when)))


def render_find(facts, colour=None, badge=None, version=""):
    """The card as a Pillow RGB image, and the texts on it. `colour` gives a
    commodity's colour; `badge` the EDSMT badge. Raises ImportError without
    Pillow."""
    from PIL import Image, ImageDraw

    img = CL.glass(SIZE, glow=False)
    draw = ImageDraw.Draw(img)
    written = []
    text = CL.writer(draw, written, SC.style_font)

    tint = MI.DEFAULT_COLOUR
    if colour is not None:
        try:
            tint = colour(facts["commodity"]) or tint
        except Exception:
            pass

    text((LEFT, 30), "EDSMT NEW FIND", "semi", 24, CL.MUTED)
    if facts.get("date"):
        text((RIGHT, 30), facts["date"], "semi", 24, CL.MUTED, anchor="ra")
    r = 15
    draw.ellipse((LEFT, 96 - r, LEFT + 2 * r, 96 + r), fill=tint)
    text((LEFT + 2 * r + 18, 58), facts["commodity"], "bold", 68, CL.TEXT, room=RIGHT - LEFT - 60, least=36)
    CL.rule(draw, LEFT, RIGHT, 146)
    x = LEFT
    if facts.get("body"):
        x += text((LEFT, 160), facts["body"], "semi", 28, CL.AMBER, room=640) + 16
    if facts.get("system") and facts.get("system") != facts.get("body"):
        x += text((x, 160), facts["system"], "medium", 28, CL.MUTED, room=max(60, RIGHT - x - 200)) + 16
    if facts.get("signal"):
        text((RIGHT, 160), facts["signal"], "medium", 28, CL.MUTED, room=max(60, RIGHT - x), anchor="ra")

    shown = tiles(facts)
    if shown:
        width = (RIGHT - LEFT - 2 * GAP) / 3.0
        for index, (big, label) in enumerate(shown):
            x0 = int(LEFT + index * (width + GAP))
            box = (x0, TILES[0], int(x0 + width), TILES[1])
            CL.panel(draw, box)
            text((x0 + 22, TILES[0] + 12), big, "mono", 64, CL.GOLD, room=width - 44, least=30)
            text((x0 + 22, TILES[0] + 90), label, "semi", 26, CL.MUTED, room=width - 44)

    who = SC._cmdr(facts.get("cmdr"))
    x = LEFT
    if who:
        x += text((LEFT, SIZE[1] - 22), who, "semi", 26, CL.TEXT, room=420, anchor="ls") + 24
    text((x, SIZE[1] - 22), SITE, "semi", 26, CL.AMBER, anchor="ls")
    text((SIZE[0] - 24 - BADGE_PX - 14, SIZE[1] - 22), ("EDSMT %s" % version) if version else "EDSMT",
         "medium", 22, CL.FAINT, anchor="rs")
    if badge is not None:
        mark = badge.convert("RGBA").resize((BADGE_PX, BADGE_PX), Image.LANCZOS)
        img.paste(mark, (SIZE[0] - 24 - BADGE_PX, SIZE[1] - 12 - BADGE_PX), mark)
    return img, written


def find_png(deposit, cmdr="", hide=None, colour=None, badge=None, version="", when=None):
    """(file name, PNG bytes) of a find's card, or None when it cannot be
    drawn - the post then goes without a picture. Never raises."""
    try:
        card, _texts = render_find(find_facts(deposit, cmdr, hide=hide, when=when),
                                   colour=colour, badge=badge, version=version)
        out = io.BytesIO()
        card.save(out, "PNG", optimize=True)
        data = out.getvalue()
        if not data or len(data) > MI.MAX_BYTES:
            return None
        return card_name(deposit, when), data
    except Exception:
        return None
