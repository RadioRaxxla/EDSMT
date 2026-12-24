"""What each rig gave, kept as it comes up, and a deposit giving less (1.204).

A rig's tonnes are counted from the journal as they are gathered (rigfill.py)
and were forgotten when it was picked up. They are kept here, a record for
each load: where, what, how many, when it started filling (the rig going down,
or the last tonne of the load before) and when it was gathered. Loads that
were filling together on a deposit make one round. When the last three full
rounds on the same spot each gave less a rig than the one before, the deposit
may be close to worked out. That is a hint, never a fact: the game does not
say what is left.

Pure but for load() and save(), which are handed the file's path.
"""
import json

import survey as SV

KEEP = 600              # loads kept, newest
SPOT_M = 250.0          # rigs this close together are on the same deposit
FULL_S = 6 * 60.0       # gathered sooner than this, it never had time to fill
ROUNDS = 3
FALLEN_TO = 2.0 / 3.0   # the last round has to be this small against the first


def _number(value):
    try:
        got = float(value)
    except (TypeError, ValueError):
        return None
    return got if got == got and abs(got) != float("inf") else None


def loads_of(rig, system, body, now):
    """The records of a rig coming up, one a load gathered from it: [] when
    it gave nothing, or has no place, no commodity or no time it went down."""
    rig = rig if isinstance(rig, dict) else {}
    lat, lon, down = (_number(rig.get(k)) for k in ("lat", "lon", "at"))
    what = str(rig.get("commodity") or "").strip()
    if None in (lat, lon, down) or not (system and body and what) or down <= 0 or now <= down:
        return []
    out = []
    for run in rig.get("gathered") or ():
        try:
            first, last, tonnes = float(run[0]), float(run[1]), int(run[2])
        except (IndexError, TypeError, ValueError):
            continue
        if tonnes > 0 and first >= down:
            out.append({"system": str(system), "body": str(body), "commodity": what,
                        "n": rig.get("n"), "lat": lat, "lon": lon, "t": tonnes,
                        "guess": bool(rig.get("guess")), "down": down, "up": first})
            down = last
    return out


def rounds(loads, last, radius_m):
    """[{"rigs", "t", "each"}], oldest first: the rounds of rigs on the
    deposit `last` came from. A round is the loads that were filling
    together; one with a load gathered too soon to be full is left out,
    because it says nothing about what the deposit has left."""
    if not last or not radius_m:
        return []

    def same(row):
        try:
            return (all(SV.fold(row[k]) == SV.fold(last[k]) for k in ("system", "body", "commodity"))
                    and SV.surface_range_m(last["lat"], last["lon"], row["lat"], row["lon"],
                                           radius_m) <= SPOT_M)
        except (KeyError, TypeError, ValueError):
            return False

    groups = []
    for row in sorted((r for r in loads or () if same(r)), key=lambda r: r["down"]):
        if groups and row["down"] < min(r["up"] for r in groups[-1]):
            groups[-1].append(row)
        else:
            groups.append([row])
    out = []
    for group in groups:
        total = sum(r["t"] for r in group)
        if any(r["up"] - r["down"] < FULL_S for r in group):
            continue
        rigs = len({r["n"] for r in group})
        out.append({"rigs": rigs, "t": total, "each": total / float(rigs)})
    return out


def falling(loads, last, radius_m):
    """The last ROUNDS rounds when each gave less a rig than the one before
    and the last is well down on the first, else []."""
    got = rounds(loads, last, radius_m)[-ROUNDS:]
    if len(got) < ROUNDS or any(b["each"] >= a["each"] for a, b in zip(got, got[1:])):
        return []
    return got if got[-1]["each"] <= got[0]["each"] * FALLEN_TO else []


def words(commodity, got):
    """The hint for the status line."""
    each = ["%.0f" % r["each"] for r in got]
    return ("Your rigs on this %s are giving less each time: %s and %s t a rig. "
            "It may be close to worked out." % (commodity, ", ".join(each[:-1]), each[-1]))


def load(path):
    """The loads kept, or [] when there are none or the file is damaged."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    rows = data.get("loads") if isinstance(data, dict) else None
    return [r for r in rows if isinstance(r, dict)
            and all(_number(r.get(k)) is not None for k in ("lat", "lon", "t", "down", "up"))
            and all(isinstance(r.get(k), str) for k in ("system", "body", "commodity"))][-KEEP:] \
        if isinstance(rows, list) else []


def save(path, loads, write):
    """Keep the newest loads. `write` is the app's own safe writer."""
    write(path, json.dumps({"loads": list(loads)[-KEEP:]}, indent=1))
