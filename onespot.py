"""One deposit is one target (1.202).

The compass, the scope, the targets list, the nearest lists, the spoken
directions and the map's own list are all drawn from the rows near you. Those
rows are your own finds plus the community map's. When both hold the same
find, or the map holds it twice, it was listed twice: two "Iridium 181m" lines
under the compass.

Finds of one commodity within the map's one-spot distance of each other
(ownfinds.one_spot) are one target. Yours stands for the spot before anybody
else's; among equals the newest reading does. Another commodity on the same
spot, or the same commodity further away than one spot, stays a target.

Where the map sends the rigs figure most commanders give for a find
(rigs_consensus, rigs_agreeing, rigs_readings), a find that is not yours
shows it. Without those fields nothing changes.

Pure: it is handed rows as survey.rows_near makes them and your CMDR name.
"""
import ownfinds as OF
import survey as SV

MAP_FIELDS = ("rigs_consensus", "rigs_agreeing", "rigs_readings")


def _commodity(deposit):
    name = (deposit or {}).get("commodity")
    return SV.fold(SV.canonical(name) or name)


def _is_own(deposit, cmdr):
    """Yours: held in your records, or on the map under your name."""
    deposit = deposit or {}
    held = not deposit.get("shared") and not str(deposit.get("id") or "").startswith("shared-")
    return held or OF.is_mine(deposit, cmdr)


def _read_at(deposit):
    """When the reading was taken, as seconds; 0 when it does not say."""
    deposit = deposit or {}
    for key in ("when", "recorded", "created"):
        stamp = SV._epoch(deposit.get(key))
        if stamp:
            return stamp
    return 0


def _rank(row, cmdr):
    deposit = row.get("deposit") or {}
    return (1 if _is_own(deposit, cmdr) else 0, _read_at(deposit))


def one_target_each(rows, cmdr=""):
    """The rows with each spot listed once, in the order given. Rows without
    a position, and a row that is not a dict, are left as they are."""
    groups = []
    # 1.204: each find's commodity is worked out once. It was worked out
    # again for every spot before it in the list, on every draw.
    kinds = {}

    def kind_of(deposit):
        kind = kinds.get(id(deposit))
        if kind is None:
            kind = kinds[id(deposit)] = _commodity(deposit)
        return kind

    for row in rows or []:
        deposit = row.get("deposit") if isinstance(row, dict) else None
        if not isinstance(deposit, dict):
            groups.append([row])
            continue
        kind = kind_of(deposit)
        joined = [g for g in groups if isinstance(g[0], dict)
                  and isinstance(g[0].get("deposit"), dict)
                  and kind_of(g[0]["deposit"]) == kind
                  and any(OF.one_spot(deposit, other["deposit"]) for other in g)]
        if not joined:
            groups.append([row])
            continue
        first = joined[0]
        first.append(row)
        for extra in joined[1:]:
            first.extend(extra)
            groups.remove(extra)
    chosen = set()
    swaps = {}
    for group in groups:
        best = group[0]
        for row in group[1:]:
            if _rank(row, cmdr) > _rank(best, cmdr):
                best = row
        chosen.add(id(best))
        agreed = agreed_rigs(group, cmdr)
        if agreed is not None and agreed[0] != _rigs(best.get("deposit")):
            swaps[id(best)] = agreed
    out = []
    for row in rows or []:
        if id(row) not in chosen:
            continue
        if id(row) in swaps:
            # A copy: the reading it stands for is left as it was recorded.
            rigs, count, total = swaps[id(row)]
            row = dict(row)
            was = row["deposit"].get("rigs")
            row["deposit"] = dict(row["deposit"], rigs_agreed=count, rigs_readings=total,
                                  rigs=str(rigs) if isinstance(was, str) else rigs)
        out.append(row)
    return out


def _rigs(deposit):
    try:
        rigs = int(float((deposit or {}).get("rigs") or 0))
    except (TypeError, ValueError):
        return 0
    return rigs if rigs > 0 else 0


def map_consensus(deposit):
    """The figure the map sends with a find as (rigs, commanders giving it,
    commanders who gave any), or None when it sends none or it does not hang
    together. Two commanders at least, as for the app's own count."""
    try:
        rigs, agreeing, readings = (int((deposit or {})[name]) for name in
                                    ("rigs_consensus", "rigs_agreeing", "rigs_readings"))
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if rigs <= 0 or agreeing < 2 or readings < agreeing:
        return None
    return rigs, agreeing, readings


def agreed_rigs(group, cmdr=""):
    """The rigs figure for one spot held more than once (1.204), as
    (rigs, how many readings say so, how many readings gave a figure), or
    None when the row that stands for the spot keeps its own.

    Your own count is never overruled: you were there. With no reading of
    yours, a figure that at least two readings give, and more readings
    than any other figure, is the one shown. Where no figure leads like
    that the newest reading stands, as it always has."""
    readings = [row["deposit"] for row in group
                if isinstance(row, dict) and isinstance(row.get("deposit"), dict)]
    if any(_is_own(deposit, cmdr) and _rigs(deposit) for deposit in readings):
        return None
    sent = [figure for figure in map(map_consensus, readings) if figure]
    if sent:
        return max(sent, key=lambda figure: (figure[1], figure[2], figure[0]))
    said = [(_rigs(deposit), _read_at(deposit)) for deposit in readings if _rigs(deposit)]
    if len(said) < 2:
        return None
    votes = {}
    for rigs, when in said:
        count, newest = votes.get(rigs, (0, 0))
        votes[rigs] = (count + 1, max(newest, when))
    rigs = max(votes, key=lambda figure: (votes[figure][0], votes[figure][1], figure))
    lead = votes[rigs][0]
    if lead < 2 or sum(1 for count, _when in votes.values() if count == lead) > 1:
        return None
    return rigs, lead, len(said)
