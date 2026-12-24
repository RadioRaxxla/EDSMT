"""Fitting words to the room there is. Pure: no window needed.

A label wider than its place is clipped by the toolkit with nothing to
show for it, and a button centres its words and loses both ends.
"""

ELLIPSIS = "\u2026"


def elide(text, measure, room):
    """`text`, or as much of its start as fits in `room` pixels with an
    ellipsis after it. `measure` gives the pixel width of a string."""
    text = str(text or "")
    if room <= 0 or measure(text) <= room:
        return text
    keep = len(text)
    while keep and measure(text[:keep].rstrip() + ELLIPSIS) > room:
        keep -= 1
    return text[:keep].rstrip() + ELLIPSIS


def wrap_width(pixels, scale=1.0, pad=0, least=200):
    """The wraplength for a place `pixels` wide, `pad` of it spare, at a
    widget scale of `scale`. Never narrower than `least`."""
    try:
        width = (float(pixels) - pad) / (float(scale) or 1.0)
    except (TypeError, ValueError):
        return least
    return max(int(width), least)


def fit_lines(text, measure, width, most):
    """`text`, or as much of its start as wraps into `most` lines of `width`
    pixels, with an ellipsis after it."""
    text = str(text or "")
    if width <= 0 or most < 1:
        return text
    kept, line, lines = [], "", 1
    words = text.split(" ")
    for index, word in enumerate(words):
        longer = (line + " " + word) if line else word
        if line and measure(longer) > width:
            if lines == most:
                while kept and measure(line + ELLIPSIS) > width and " " in line:
                    line = line.rsplit(" ", 1)[0]
                    kept.pop()
                return " ".join(kept).rstrip(" ,.;:-") + ELLIPSIS
            lines += 1
            longer = word
        line = longer
        kept.append(word)
    return text
