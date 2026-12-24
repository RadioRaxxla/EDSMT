"""What colours the dots on the map (1.204).

By material is how the map has always been: one colour for each commodity.
By value shades each dot by what its commodity pays at the last market seen,
and by deposit size by how much is left in it. Plain data and small
functions; no window.
"""

import survey as SV

MODES = (("By material", "material"), ("By value", "value"),
         ("By deposit size", "size"))
DEFAULT = "material"

LOW = "#4f6d8f"          # the least
HIGH = "#f2c94c"         # the most
UNKNOWN = "#9a8f84"      # not priced, or no size noted


MEDALS = ((6, "gold", "#f2c94c"), (5, "silver", "#c9d1d9"), (4, "bronze", "#cd7f32"))


def medal(rigs):
    """(name, colour) of the medal a spot's rig count earns - bronze for 4
    rigs, silver for 5, gold for 6 or more - or None for fewer."""
    try:
        count = int(float(rigs))
    except (TypeError, ValueError):
        return None
    for need, name, tint in MEDALS:
        if count >= need:
            return name, tint
    return None


def mode_of(value):
    """The stored mode for a setting value, "material" when it is not one."""
    text = str(value or "").strip().lower()
    for _label, key in MODES:
        if text == key:
            return key
    return DEFAULT


def _mix(a, b, t):
    t = max(0.0, min(1.0, float(t)))
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def share_of(mode, commodity, deposit, prices):
    """0.0 to 1.0 for how much a deposit has of what the mode measures, or
    None when that is not known."""
    if mode == "value":
        prices = {SV.fold(k): v for k, v in (prices or {}).items()}
        top = max([float(v) for v in prices.values() if _num(v)] or [0.0])
        price = prices.get(SV.fold(commodity))
        if not top or not _num(price):
            return None
        return float(price) / top
    if mode == "size":
        rank = SV.amount_rank((deposit or {}).get("amount"))
        top = len(SV.AMOUNT_TIERS) - 1
        if rank < 1:                       # not noted, or depleted
            return None
        return (rank - 1) / float(top - 1)
    return None


def _num(value):
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def colour(mode, commodity, deposit, prices, material):
    """The dot's colour. `material` is the commodity's own colour, kept for
    the default mode."""
    mode = mode_of(mode)
    if mode == "material":
        return material
    share = share_of(mode, commodity, deposit, prices)
    if share is None:
        return UNKNOWN
    return _mix(LOW, HIGH, share)
