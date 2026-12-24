"""A thin centre line over the game (1.204).

A hairline down the middle of the screen: the Rhino goes where it points.
Over it, when there is something to drive to, which way to turn and by how
much, and how far it is. It turns green when you are pointing at it.

Plain logic: no window. The overlay draws what this works out.
"""

LENGTH_SHARE = 0.34         # of the screen's height
LENGTH_MIN, LENGTH_MAX = 0.1, 0.9
WIDTH_PX = 240              # room for the words above the line
ON_IT_DEG = 3.0
WORDS_PX = 26


def relative(heading, bearing):
    """Degrees to turn, right positive, -180 to 180."""
    return (float(bearing) - float(heading) + 180.0) % 360.0 - 180.0


def length_share(value):
    try:
        share = float(value)
    except (TypeError, ValueError):
        return LENGTH_SHARE
    if share > 1.0:
        share /= 100.0          # typed as a percentage
    return max(LENGTH_MIN, min(LENGTH_MAX, share))


def box(screen_w, screen_h, share=LENGTH_SHARE):
    """(width, height, x, y) of the line's window: centred on the screen."""
    height = int(round(screen_h * length_share(share))) + WORDS_PX
    return WIDTH_PX, height, (int(screen_w) - WIDTH_PX) // 2, (int(screen_h) - height) // 2


def far_words(metres):
    metres = float(metres)
    return "%.2f km" % (metres / 1000.0) if metres >= 1000.0 else "%d m" % int(round(metres))


def view(heading, aim=None):
    """What to draw. `aim` is what to point at, as {"bearing", "range_m",
    "name"}, or None for the plain line. {"words", "on_it", "turn"}: the
    words above the line ("" for none), whether you are pointing at it, and
    the degrees to turn (None without an aim)."""
    if not isinstance(aim, dict) or aim.get("bearing") is None or heading is None:
        return {"words": "", "on_it": False, "turn": None}
    try:
        turn = relative(heading, aim["bearing"])
    except (TypeError, ValueError):
        return {"words": "", "on_it": False, "turn": None}
    on_it = abs(turn) <= ON_IT_DEG
    name = str(aim.get("name") or "").strip()[:14]
    try:
        far = far_words(aim["range_m"]) if aim.get("range_m") is not None else ""
    except (TypeError, ValueError):
        far = ""
    if on_it:
        steer = "ON IT"
    elif abs(turn) > 150:
        steer = "BEHIND"
    else:
        steer = "%s %d" % ("<" if turn < 0 else ">", int(round(abs(turn))))
        if turn < 0:
            steer = "< %d" % int(round(-turn))
        else:
            steer = "%d >" % int(round(turn))
    return {"words": "  ".join(bit for bit in (name, steer, far) if bit),
            "on_it": on_it, "turn": turn}


def pick(rows, target=None, marks=None):
    """What the line points at: the deposit being driven to, else the
    newest free marker, else nothing."""
    wanted = str(target or "")
    if wanted:
        for row in rows or []:
            deposit = row.get("deposit") if isinstance(row, dict) else None
            if isinstance(deposit, dict) and str(deposit.get("id") or "") == wanted \
                    and row.get("bearing") is not None:
                return {"bearing": row["bearing"], "range_m": row.get("range_m"),
                        "name": str(deposit.get("commodity") or "")}
    if marks:
        mark = max(marks, key=lambda m: m.get("n") or 0)
        return {"bearing": mark.get("bearing"), "range_m": mark.get("range_m"),
                "name": mark.get("name") or "M%d" % int(mark.get("n") or 0)}
    return None
