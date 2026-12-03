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

Pure: it is handed rows as survey.rows_near makes them and your CMDR name.
"""
import ownfinds as OF
import survey as SV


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
    for row in rows or []:
        deposit = row.get("deposit") if isinstance(row, dict) else None
        if not isinstance(deposit, dict):
            groups.append([row])
            continue
        kind = _commodity(deposit)
        joined = [g for g in groups if isinstance(g[0], dict)
                  and isinstance(g[0].get("deposit"), dict)
                  and _commodity(g[0]["deposit"]) == kind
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
    for group in groups:
        if len(group) == 1:
            chosen.add(id(group[0]))
            continue
        best = group[0]
        for row in group[1:]:
            if _rank(row, cmdr) > _rank(best, cmdr):
                best = row
        chosen.add(id(best))
    return [row for row in rows or [] if id(row) in chosen]
