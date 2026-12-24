"""The reference card (1.204): one box that answers three questions at a
glance - where are my rigs, where are the best patches, and what is on this
body worth.

  RIGS      every rig that is down, always in the order of its number. The
            game's own list moves rigs about as they unpack and work; this
            one never does, so rig 3 is on the third line every time.
  PATCHES   the top patches on this body: rigs, how far, which way, and
            what each comes to an hour where there is a price.
  MINERALS  what has been found here: how many live deposits of each, the
            rigs they take, and what the last market seen pays a tonne.

Only what EDSMT already knows goes on it: the finds on this body, the rigs
it has been told are down, and the prices of the last market visited.
Nothing is looked up and nothing is guessed - a mineral nobody has priced
says so.

Pure: no window, no files. The overlay draws what `sections` hands back.
"""

import math

import planview as PV
import rigcharge as RCH

HEAD = "head"
ROW = "row"
NOTE = "note"

# The most lines each part may take when all three have something to say.
MAX_RIGS = 12
MAX_PATCHES = 3


def _text(value):
    return str(value or "").strip()


def _number(value, default=0.0):
    try:
        got = float(value)
    except (TypeError, ValueError):
        return default
    return got if math.isfinite(got) else default


def items(rows):
    """The finds as the patch finder wants them: each with where it is in
    metres east and north of the commander. A row that already says where
    it is keeps that; otherwise it is worked out from how far and which
    way. A row that says neither is left out."""
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        item = dict(row)
        if item.get("east_m") is None or item.get("north_m") is None:
            if row.get("range_m") is None or row.get("bearing") is None:
                continue
            away, bearing = _number(row.get("range_m")), math.radians(_number(row.get("bearing")))
            item["east_m"] = away * math.sin(bearing)
            item["north_m"] = away * math.cos(bearing)
        if not _text(item.get("commodity")):
            item["commodity"] = _text((row.get("deposit") or {}).get("commodity"))
        out.append(item)
    return out


def price_of(name, prices):
    """What a tonne of `name` sells for at the prices given, or 0."""
    worth = PV.deposit_value({"commodity": name, "deposit": {"rigs": 1}}, prices)
    return int(round(worth / PV.TONNES_PER_RIG)) if worth > 0 else 0


def minerals(rows, prices):
    """One line a mineral found on this body, dearest first, the unpriced
    after them by name: {"commodity", "sites", "rigs", "price"}. Worked-out
    deposits are not counted."""
    found = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        deposit = row.get("deposit") or {}
        if _text(deposit.get("amount")).lower() == "depleted":
            continue
        name = _text(row.get("commodity") or deposit.get("commodity"))
        if not name:
            continue
        entry = found.setdefault(name.lower(), {"commodity": name, "sites": 0, "rigs": 0})
        entry["sites"] += 1
        entry["rigs"] += PV._rigs_of(row)
    for entry in found.values():
        entry["price"] = price_of(entry["commodity"], prices)
    return sorted(found.values(),
                  key=lambda e: (e["price"] <= 0, -e["price"], e["commodity"].lower()))


def patches(rows, prices, radius_m=None, limit=MAX_PATCHES):
    """The top patches, as the map and the scope number them:
    {"n", "rigs", "range_m", "bearing", "cr_per_h", "commodities"}."""
    try:
        groups = PV.golden_groups(items(rows), prices or {}, radius_m, limit=limit)
    except Exception:
        return []
    return [{"n": group["n"], "rigs": group["rigs"], "range_m": group["range_m"],
             "bearing": group["bearing"], "cr_per_h": group.get("cr_per_h"),
             "commodities": list(group.get("commodities") or [])}
            for group in groups]


def _rig_order(mark):
    number = mark.get("n")
    try:
        return (0, int(number), _text(mark.get("label")))
    except (TypeError, ValueError):
        return (1, 0, _text(mark.get("label")))


def rig_list(rigs):
    """Every rig that is down, in the order of its number and in no other:
    {"label", "range_m", "bearing", "far", "commodity", "watched", "down"},
    "down" being how long it has been down, "" when not known. `rigs` is what the app hands the overlay about them."""
    if not isinstance(rigs, dict):
        return []
    limit = _number(rigs.get("limit_m"))
    out = []
    for mark in rigs.get("rigs") or []:
        if not isinstance(mark, dict):
            continue
        label = _text(mark.get("label") or mark.get("n"))
        if not label:
            continue
        away = _number(mark.get("range_m"))
        out.append({"order": _rig_order(mark), "label": label, "range_m": away,
                    "bearing": _number(mark.get("bearing")) % 360.0,
                    "far": bool(limit and away > limit),
                    "commodity": _text(mark.get("commodity")),
                    "watched": mark.get("watched", True) is not False,
                    "down": RCH.down_text(mark.get("down_min"))})
    out.sort(key=lambda rig: rig["order"])
    for rig in out:
        del rig["order"]
    return out


def metres(value):
    value = _number(value)
    if value >= 9950:
        return "%.0fkm" % (value / 1000.0)
    if value >= 1000:
        return "%.2fkm" % (value / 1000.0)
    return "%dm" % int(round(value))


def credits(value):
    value = _number(value)
    if value >= 1e9:
        return "%.2fB" % (value / 1e9)
    if value >= 1e6:
        return "%.2fM" % (value / 1e6)
    if value >= 1e3:
        return "%.0fk" % (value / 1e3)
    return "%d" % int(value)


def _bearing(value):
    return "%03d" % (int(round(_number(value))) % 360)


def share(lines, wanted):
    """How many lines each part gets out of `lines`, in the order given.
    `wanted` is what each would take with all the room in the world, its
    heading included. Every part with something to say gets at least its
    heading and one line before any part gets more; what is left goes to
    the parts in order."""
    lines = max(0, int(lines))
    given = [0] * len(wanted)
    for index, want in enumerate(wanted):
        if want >= 2 and lines >= 2:
            given[index] = 2
            lines -= 2
    for index, want in enumerate(wanted):
        if given[index] and lines > 0:
            more = min(lines, want - given[index])
            given[index] += more
            lines -= more
    return given


def sections(rows, prices, rigs, lines=12, radius_m=None):
    """The card as lines to draw, top to bottom, no more than `lines`:

      (HEAD, text)                      a heading
      (ROW, left, right, kind, name)    a line: words on the left, figures
                                        on the right. `kind` is "rig",
                                        "far" (a rig past the warning
                                        distance), "patch" or "mineral";
                                        `name` is the mineral to colour by.
      (NOTE, text)                      a line of plain words

    Rigs come first because that is the list that must not move, then the
    patches, then the minerals."""
    down = rig_list(rigs)[:MAX_RIGS]
    tops = patches(rows, prices, radius_m)
    here = minerals(rows, prices)
    if not (down or tops or here):
        return [(NOTE, "nothing logged here yet")][:max(0, int(lines))]
    wanted = [len(part) + 1 if part else 0 for part in (down, tops, here)]
    rig_n, patch_n, mineral_n = share(lines, wanted)
    out = []
    if rig_n:
        out.append((HEAD, "RIGS DOWN  %d" % len(down)))
        for rig in down[:rig_n - 1]:
            left = "RIG %s" % rig["label"]
            if rig["commodity"]:
                left += "  " + rig["commodity"]
            right = "%s  %s" % (metres(rig["range_m"]), _bearing(rig["bearing"]))
            if rig["down"]:
                right = "%s  %s" % (rig["down"], right)
            out.append((ROW, left, right, "far" if rig["far"] else "rig", rig["commodity"]))
    if patch_n:
        out.append((HEAD, "TOP PATCHES"))
        for patch in tops[:patch_n - 1]:
            left = "P%d  %dR" % (patch["n"], patch["rigs"])
            if patch["commodities"]:
                left += "  " + ", ".join(patch["commodities"][:2])
            rate = patch.get("cr_per_h")
            right = "%s%s  %s" % (("%s/h  " % credits(rate)) if rate else "",
                                  metres(patch["range_m"]), _bearing(patch["bearing"]))
            out.append((ROW, left, right, "patch", ""))
    if mineral_n:
        out.append((HEAD, "MINERALS HERE"))
        shown = here[:mineral_n - 1]
        for entry in shown:
            left = "%s  x%d  %dR" % (entry["commodity"], entry["sites"], entry["rigs"])
            right = ("%s/t" % credits(entry["price"])) if entry["price"] else "no price"
            out.append((ROW, left, right, "mineral", entry["commodity"]))
    return out[:max(0, int(lines))]
