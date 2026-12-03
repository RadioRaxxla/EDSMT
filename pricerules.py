"""Which listed prices a hold can be sold at (1.202).

Until 1.202 a price with Demand 0 was "a market that lists it and buys
none", and was left out of every table and every estimate. That is true of
a fleet carrier, whose demand is the buy order set on it. It is not true of a
station or a port: with nothing in demand it still buys what is in your hold
at the price it lists - a whole hold of a mined commodity was sold at one,
at the listed price, with Demand 0 on the board. Most of what the Rhino digs
is in demand nowhere, so the old rule left it with no price anywhere.

Pure: a row in, an answer out.
"""
import re

# A Community Goal's stand-in for "as much as you can bring".
PLACEHOLDER_DEMAND = 999999
_CALLSIGN = re.compile(r"^[A-Z0-9]{3}-[A-Z0-9]{3}$")


def number(value):
    """A whole number out of a price row, or None when it has none."""
    if value in (None, "") or isinstance(value, bool):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def is_carrier(station_type="", station=""):
    """True for a fleet carrier: by the type the game gives it, or by a name
    that is a carrier's callsign (ABC-123)."""
    kind = str(station_type or "").replace(" ", "").lower()
    if "carrier" in kind:
        return True
    return bool(_CALLSIGN.match(str(station or "").strip().upper()))


def buys(row):
    """True when a price row is one a hold can be sold at: it has a price,
    its demand is not a Community Goal's placeholder, and - at a fleet
    carrier only - its demand is above nought. A row that does not say its
    demand is kept."""
    row = row or {}
    sell = number(row.get("sell"))
    if not sell or sell <= 0:
        return False
    demand = number(row.get("demand"))
    if demand is None:
        return True
    if demand == PLACEHOLDER_DEMAND:
        return False
    if demand <= 0:
        return not is_carrier(row.get("station_type"), row.get("station"))
    return True


def takes(count, demand, carrier=False):
    """How many of `count` tonnes one sale takes at the price listed. A
    station with Demand 0 lists the price it pays with nothing in demand,
    and takes the hold at it. A demand above nought is how many tonnes the
    listed price holds for, as before. A fleet carrier takes no more than
    its buy order, and none at Demand 0."""
    count = max(0, number(count) or 0)
    wanted = number(demand)
    if wanted is None:
        return count
    if wanted <= 0:
        return 0 if carrier else count
    return min(count, wanted)


def mined_name(name):
    """The list's own spelling of a commodity the Rhino digs, or "" when it
    is not one (1.202). Uses the survey's list, the one every other table
    already follows."""
    import survey
    return survey.known_commodity(name)


def mined_rows(rows, picked=(), unnamed=False):
    """Price rows for what the Rhino digs and nothing else (1.202), each
    under the list's own name. A commander's market read holds everything on
    the board - tissue samples, artefacts, data, alloys - and none of that is
    mined. `picked` is the "for" box: when it names commodities, only those
    stay, for every row alike. A row that names no commodity - an answer to
    a question about one commodity - is kept only when `unnamed` says so."""
    import survey
    wanted = {survey.fold(name) for name in picked or () if survey.fold(name)}
    out = []
    for row in rows or ():
        if not isinstance(row, dict):
            continue
        if unnamed and not str(row.get("commodity") or "").strip():
            out.append(dict(row))
            continue
        name = mined_name(row.get("commodity"))
        if not name:
            continue
        if wanted and survey.fold(name) not in wanted:
            continue
        out.append(dict(row, commodity=name))
    return out
