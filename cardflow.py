"""Which stat cards go on which row (1.202).

The Earnings tab and the band over the map lay out the same stat cards, and
the width they have to do it in is whatever the window is. This is the one
place that works out how: given what each card wants, the gap between cards
and the width there is, which cards go on which row.

Pure: numbers in, numbers out. No window, no widget.
"""

# The band over the map sits over the map, and the map keeps the height it
# needs: in the full type it takes two rows at most, and when that is not
# enough its cards go compact, which may take three but not more.
BAND_FULL_ROWS = 2
BAND_MAX_ROWS = 3


def rows_that_fit(heights, gap, room):
    """How many of the rows of `heights`, `gap` apart, fit in `room`: from
    the top, never none."""
    used, fit = 0.0, 0
    for height in heights:
        used += height + (gap if fit else 0)
        if fit and used > room:
            break
        fit += 1
    return fit


def columns(count, available, wanted, gap=0):
    """Columns for a grid of `count` equal cards that are each at least
    `wanted` wide, in `available`: as many as fit, then as few rows as that
    needs, then the fewest columns those rows need - so ten cards that seven
    fit across go five and five, not seven and three. 0 for nothing to lay
    out or no width to lay it in."""
    try:
        count, available = int(count), float(available)
        wanted, gap = max(1.0, float(wanted)), max(0.0, float(gap))
    except (TypeError, ValueError):
        return 0
    if count <= 0 or available < 2:
        return 0
    fit = max(1, int((available + gap) // (wanted + gap)))
    rows = -(-count // fit)
    return -(-count // rows)


def flow(widths, available, gap=0):
    """The cards, in order, on rows: [[card numbers, ...], ...]. A card goes
    on the row it fits on, and on the next when it does not; one wider than
    the whole width has a row to itself."""
    try:
        wide, gap = [max(0.0, float(w)) for w in widths], max(0.0, float(gap))
        available = float(available)
    except (TypeError, ValueError):
        return []
    rows, row, used = [], [], 0.0
    for number, width in enumerate(wide):
        need = width if not row else used + gap + width
        if row and need > available:
            rows.append(row)
            row, used = [number], width
        else:
            row.append(number)
            used = need
    if row:
        rows.append(row)
    return rows


def balanced(widths, available, gap=0):
    """flow(), then the rows evened out: with the same number of rows, the
    cards dealt so that no row is much emptier than another - the last row
    is not left with one card because the first filled to the edge. Never
    more rows than flow() makes."""
    rows = flow(widths, available, gap)
    if len(rows) < 2:
        return rows
    wide = [max(0.0, float(w)) for w in widths]
    target = len(rows)
    # Move the first card of each later row back up while that does not
    # leave the row before it too full and makes the rows more alike.
    best = rows
    for _ in range(len(wide)):
        moved = False
        for index in range(len(best) - 1, 0, -1):
            upper, lower = best[index - 1], best[index]
            if len(upper) < 2:
                continue
            card = upper[-1]
            trial_lower = [card] + lower
            if _row_width(wide, trial_lower, gap) > available:
                continue
            trial = [list(r) for r in best]
            trial[index - 1] = upper[:-1]
            trial[index] = trial_lower
            if _spread(wide, trial, gap) < _spread(wide, best, gap):
                best, moved = trial, True
        if not moved:
            break
    return best if len(best) == target else rows


def _row_width(wide, row, gap):
    return sum(wide[i] for i in row) + gap * max(0, len(row) - 1)


def _spread(wide, rows, gap):
    sizes = [_row_width(wide, row, gap) for row in rows]
    return max(sizes) - min(sizes)


def place(widths, rows, available, gap=0):
    """{card number: (x, row number, width)} for cards laid out on `rows`:
    each row is made as wide as `available` by sharing out what is left
    equally between its cards, so every row ends where the next does. A row
    that is already wider than `available` keeps its cards' own widths."""
    out = {}
    for row_number, row in enumerate(rows):
        if not row:
            continue
        wide = [max(0.0, float(widths[i])) for i in row]
        spare = float(available) - sum(wide) - gap * (len(row) - 1)
        extra = spare / len(row) if spare > 0 else 0.0
        x = 0.0
        for number, width in zip(row, wide):
            out[number] = (x, row_number, width + extra)
            x += width + extra + gap
    return out
