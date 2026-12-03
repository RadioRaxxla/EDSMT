"""Tidy my finds (1.202): your own doubles, merged into one.

A double is the same commodity on the same body within the community map's own
distance for one spot (ownfinds.one_spot), in your records or on the map under
your CMDR name. One record with its one copy on the map is not a double: a set
is two or more records, or one record - or none - with two or more copies of
the spot on the map.

A set merges into one find: the earliest date and the earliest finder's
position and signal, the newest reading of amount, density and rigs, a tonnes
tally that is not counted twice (the same worked-out day is one, and a tally
copied from the same run is one), and the notes of each. The spares leave your
records; every copy of the spot leaves the map, and the one find goes up again.

Pure: it is handed rows and returns rows. No window, no network, no file.
"""
import ownfinds as OF
import survey as SV


def _spot_key(row):
    return (SV.fold((row or {}).get("system")), SV.fold((row or {}).get("body")),
            SV.fold(SV.canonical((row or {}).get("commodity")) or (row or {}).get("commodity")))


def _cluster(items):
    """Single-link groups of rows that are one spot."""
    groups = []
    for item in items:
        joined = [g for g in groups if any(OF.one_spot(item, other) for other in g)]
        merged = [item]
        for g in joined:
            merged.extend(g)
            groups.remove(g)
        groups.append(merged)
    return groups


def find_sets(deposits, map_rows, cmdr):
    """Your doubles. `deposits` are your records, `map_rows` the community
    map's finds as the app holds them (any commander's: only those under your
    name are looked at). A list of sets, biggest first."""
    mine_map = []
    seen = set()
    for row in map_rows or []:
        if OF.is_mine(row, cmdr) and OF._place(row) is not None and row.get("id") not in seen:
            seen.add(row.get("id"))
            mine_map.append(row)
    kinds = {}
    for dep in deposits or []:
        if OF._place(dep) is not None:
            kinds.setdefault(_spot_key(dep), []).append(("rec", dep))
    for row in mine_map:
        kinds.setdefault(_spot_key(row), []).append(("map", row))
    out = []
    for key, items in kinds.items():
        for group in _cluster([i[1] for i in items]):
            recs = [d for kind, d in items if kind == "rec" and any(d is g for g in group)]
            maps = [d for kind, d in items if kind == "map" and any(d is g for g in group)]
            if len(recs) < 2 and len(maps) < 2:
                continue
            out.append(make_set(key, recs, maps))
    out.sort(key=lambda s: (-(len(s["records"]) + len(s["maps"])), s["system"], s["body"]))
    return out


def make_set(key, records, maps):
    """One set, with what it would be merged into and what would go."""
    pool = [dict(r) for r in records] + [as_record(m) for m in maps]
    merged = merge_records(pool)
    first = merged.get("id") or ""
    keep = next((r for r in records if r.get("id") == first), None) if first else None
    drop = [r["id"] for r in records if r is not keep]
    points = []
    for row in list(records) + list(maps):
        if row is keep:
            continue
        points.append({"system": row.get("system") or "", "body": row.get("body") or "",
                       "commodity": row.get("commodity") or "",
                       "lat": row.get("lat"), "lon": row.get("lon")})
    first_row = (records or maps)[0]
    return {"system": first_row.get("system") or "", "body": first_row.get("body") or "",
            "commodity": merged.get("commodity") or first_row.get("commodity") or "",
            "records": list(records), "maps": list(maps), "merged": merged,
            "keep_id": keep["id"] if keep else None, "drop_ids": drop, "points": points,
            "create": keep is None}


def as_record(row):
    """A map find of yours as the fields of a record, with when it was last
    reported kept for the newest reading."""
    out = OF.as_deposit(row)
    out["_seen"] = OF._stamp(row.get("when"))
    out["_map"] = True
    return out


def _stamp(row):
    return max(str(row.get(k) or "") for k in ("checked_at", "mined_at", "_seen", "recorded"))


def _first(rows, field):
    for row in rows:
        if str(row.get(field) or "").strip():
            return row[field]
    return ""


def _rigs(row):
    try:
        return int(float(row.get("rigs") or 0))
    except (TypeError, ValueError):
        return 0


def merge_records(rows):
    """Several records of one spot as one record. The earliest (by date
    recorded; one already in your records before a map copy) is the one
    kept: its id, signal, position, finder. Nothing is added up twice."""
    rows = [dict(r) for r in rows]
    oldest = sorted(range(len(rows)), key=lambda i: (
        not str(rows[i].get("recorded") or "").strip(),
        str(rows[i].get("recorded") or ""), bool(rows[i].get("_map")), i))
    ordered = [rows[i] for i in oldest]
    # The one kept is one of your records when there is one - its id, signal,
    # position - and the earliest map copy when there is none.
    out = dict(next((r for r in ordered if not r.get("_map")), ordered[0]))
    out.pop("_seen", None)
    out.pop("_map", None)
    newest = sorted(rows, key=_stamp, reverse=True)
    for field in ("amount", "density", "rigs_fit"):
        value = _first(newest, field)
        if value != "":
            out[field] = value
    rigs = next((r.get("rigs") for r in newest if _rigs(r) > 0), None)
    if rigs is not None:
        out["rigs"] = rigs
    out["recorded"] = _first(ordered, "recorded")      # the earliest date
    for field in ("location", "planet_class", "gravity", "atmosphere", "volcanism",
                  "temperature_k", "cmdr"):
        if not str(out.get(field) or "").strip():
            out[field] = _first(ordered, field)
    if any(str(r.get("status") or "") == SV.STATUS_VERIFIED for r in ordered):
        keeper = next(r for r in ordered if str(r.get("status") or "") == SV.STATUS_VERIFIED)
        out["status"], out["verified_by"], out["verified_at"] = (
            keeper["status"], keeper.get("verified_by") or "", keeper.get("verified_at") or "")
    # The dates of looking, and of working out.
    out["checked_at"] = max([str(r.get("checked_at") or "") for r in rows])
    out["mined_at"] = max([str(r.get("mined_at") or "") for r in rows])
    if SV.is_depleted(out.get("amount")):
        out["depleted_at"] = min([str(r.get("depleted_at") or "") for r in rows
                                  if str(r.get("depleted_at") or "").strip()] or [""])
    else:
        out["depleted_at"] = str(newest[0].get("depleted_at") or "")
    out["rechecks"] = ";".join(sorted({c for r in rows for c in str(r.get("rechecks") or "").split(";")
                                       if c.strip()}))
    # Tonnes: each worked-out day once, the larger when two say a day.
    cycles = {}
    for r in rows:
        for chunk in str(r.get("cycles") or "").split(";"):
            day, _, tonnes = chunk.partition("=")
            try:
                cycles[day.strip()] = max(cycles.get(day.strip(), 0), int(tonnes))
            except ValueError:
                continue
    out["cycles"] = ";".join("%s=%d" % (day, cycles[day]) for day in sorted(cycles) if day)
    # Refined since: a tally copied from one run is one tally.
    tally, counted = {}, set()
    for r in ordered:
        text = str(r.get("mined") or "").strip()
        if not text:
            continue
        mark = (text, str(r.get("mined_at") or ""))
        if mark in counted:
            continue
        counted.add(mark)
        SV.add_counts(tally, SV.unpack_counts(text))
    out["mined"] = SV.pack_counts(tally)
    notes = []
    for r in ordered:
        for line in str(r.get("notes") or "").splitlines():
            if line.strip() and line.strip() not in notes:
                notes.append(line.strip())
    out["notes"] = "\n".join(notes)
    return out


def set_line(one):
    """What the window says of a set, in one line."""
    here = len(one["records"])
    maps = len(one["maps"])
    parts = []
    if here:
        parts.append("%d in your records" % here)
    if maps:
        parts.append("%d on the community map" % maps)
    return "%s at %s - %s" % (one["commodity"] or "A find", one["body"] or one["system"],
                              " and ".join(parts))


def after_line(one):
    """What merging it will leave."""
    spare = len(one["drop_ids"])
    out = "One find, dated %s" % (str(one["merged"].get("recorded") or "")[:10] or "as first marked")
    if spare:
        out += "; %d spare %s leave%s your records" % (spare, "copy" if spare == 1 else "copies",
                                                       "s" if spare == 1 else "")
    return out + "."


def done_line(sets):
    """What it did, said once at the end."""
    if not sets:
        return "Nothing to tidy: no doubles among your finds."
    spare = sum(len(s["drop_ids"]) for s in sets)
    line = "Tidied %d set%s of doubles into %d find%s" % (
        len(sets), "" if len(sets) == 1 else "s", len(sets), "" if len(sets) == 1 else "s")
    if spare:
        line += ": %d spare %s removed from your records" % (spare, "copy" if spare == 1 else "copies")
    return line + "; the community map is being asked to take every copy of them off and keep the one."
