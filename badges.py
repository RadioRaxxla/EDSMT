"""Badges for the paired member page: which are earned, and what is sent.

Sent only with the switch on and this computer paired, and only the badge
names - no system, body, tonnage or money. Switched off again, an empty list
takes them down. No toolkit in here.
"""

import calendar
import time

import ownfinds as OF
import survey as SV

SWITCH = "badges_send"
COUNT_TAG = "badges_count"
EARNED, SENT = "badges_earned", "badges_sent"

HAUL_T = 500                   # tonnes dug in one Rhino session
NIGHT_HOURS = range(0, 5)      # started between midnight and 5, local time
PAYDAY_CR = 100_000_000        # sold from one session
HIGH_G = 2.0                   # dug on a body at least this heavy
WEEK_S = 7 * 86400

# The badges: key, name, the levels, what earns it. A family with levels is
# sent as key_1, key_2, key_3; one without as the key alone. A family of
# credits shows its level names only, never the figures.
FAMILIES = (
    ("heavy_hauler", "Heavy hauler", (), "500 t dug in one Rhino session"),
    ("night_rider", "Night rider", (), "A Rhino session started between midnight and 05:00"),
    ("big_payday", "Big payday", (), "A very large sale from one Rhino session"),
    ("high_g", "High G", (), "Tonnes dug on a body of 2.0 g or more"),
    ("wingman", "Wingman", (), "A Rhino session with a wing"),
    ("rough_ride", "Rough ride", (5, 25, 100), "Finds on rough or not drivable ground"),
    ("volcanic", "Volcanic", (5, 25, 100), "Finds on bodies with volcanism"),
    ("rich_seam", "Rich seam", (5, 25, 100), "Finds whose Amount reads High"),
    ("tonne_tally", "Tonne tally", (1000, 10000, 50000), "Tonnes mined in Rhino sessions, all added up"),
    ("rhino_runs", "Rhino runs", (10, 50, 200), "Rhino sessions closed"),
    ("long_shift", "Long shift", (10, 50, 200), "Hours in Rhino sessions, pauses left out"),
    ("material_collector", "Material collector", (50, 500, 2000), "Materials picked up during sessions"),
    ("full_spread", "Full spread", (1, 10, 50), "Finds where seven or more rigs fit"),
    ("worked_again", "Worked again", (1, 10, 50), "Finds worked out three or more times"),
    ("crewed", "Crewed", (1, 10, 50), "Sessions in which NPC crew was paid"),
    ("profit", "Profit", (10_000_000, 100_000_000, 1_000_000_000), "Profit from your sessions, added up"),
    ("rank_climber", "Rank climber", (10, 50, 100), "Your highest Powerplay rank"),
    ("loyal", "Loyal", (4, 12, 26), "Weeks pledged to one Power without a break"),
    ("jump_count", "Jump count", (100, 1000, 5000), "Jumps made"),
    ("landings", "Landings", (25, 250, 1000), "Landings on a body"),
    ("surveyor", "Surveyor", (50, 500, 2000), "Planets and moons scanned"),
    ("systems_with_a_find", "Systems with a find", (5, 25, 100), "Different systems with a find of yours"),
    ("wing_joins", "Wing joins", (5, 25, 100), "Times you joined a wing"),
    ("wreck", "Wreck", (1, 5, 20), "SRVs destroyed"),
    ("butterfingers", "Butterfingers", (10, 100, 500), "Times cargo was ejected"),
    ("turncoat", "Turncoat", (), "A Powerplay defection"),
)
FIGURES_HIDDEN = ("profit",)
ROMAN = ("I", "II", "III")


def keys_of(family, levels):
    return ["%s_%d" % (family, n) for n in range(1, len(levels) + 1)] or [family]


ORDER = tuple(key for family, _name, levels, _how in FAMILIES for key in keys_of(family, levels))
NAMES = {key: ("%s %s" % (name, ROMAN[i]) if levels else name)
         for family, name, levels, _how in FAMILIES
         for i, key in enumerate(keys_of(family, levels))}


def _tonnes(row):
    return sum(SV.unpack_counts(row.get("mined")).values())


def _number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _local_hour(stamp):
    try:
        when = calendar.timegm(time.strptime(str(stamp)[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return None
    return time.localtime(when).tm_hour


def _seconds(stamp):
    try:
        return calendar.timegm(time.strptime(str(stamp)[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return None


def _hours(row):
    start, end = _seconds(row.get("started")), _seconds(row.get("closed"))
    if start is None or end is None:
        return 0.0
    return max(0.0, end - start - _number(row.get("paused"))) / 3600.0


def _winged(row, times):
    """The session overlaps a time in a wing."""
    start, end = str(row.get("started") or "")[:19], str(row.get("closed") or "")[:19]
    return bool(start and end) and any(a[:19] <= end and b[:19] >= start for a, b in times)


def _totals(rows, deposits, extras, tally, cmdr):
    """What each family with levels has come to."""
    rhino = [r for r in rows if r.get("kind") == "rhino"]
    mine = [d for d in deposits or [] if OF.is_mine(d, cmdr)]
    extra = [(extras or {}).get(str(r.get("id"))) or {} for r in rows]
    tally = tally or {}
    return {
        "rough_ride": sum(d.get("terrain") in ("Rough", "Not drivable") for d in mine),
        "volcanic": sum(SV.fold(d.get("volcanism")) not in ("", "none", "no volcanism") for d in mine),
        "rich_seam": sum(SV.fold(d.get("amount")) == "high" for d in mine),
        "tonne_tally": sum(_tonnes(r) for r in rhino),
        "rhino_runs": sum(bool(r.get("closed")) for r in rhino),
        "long_shift": sum(_hours(r) for r in rhino),
        "material_collector": sum(sum((e.get("materials") or {}).values()) for e in extra),
        "full_spread": sum(_number(d.get("rigs_fit")) >= 7 for d in mine),
        "worked_again": sum(len(SV.cycle_tonnes(d)) >= 3 for d in mine),
        # wages is None until a wage has been seen.
        "crewed": sum(e.get("wages") is not None for e in extra),
        "profit": sum(_number(r.get("credits")) - _number(r.get("cost")) for r in rows),
        "rank_climber": tally.get("rank", 0),
        "loyal": tally.get("pledged_s", 0) // WEEK_S,
        "jump_count": tally.get("jumps", 0),
        "landings": tally.get("landings", 0),
        "surveyor": tally.get("scans", 0),
        "systems_with_a_find": len({SV.fold(d.get("system")) for d in mine if d.get("system")}),
        "wing_joins": tally.get("wing_joins", 0),
        "wreck": tally.get("wrecks", 0),
        "butterfingers": tally.get("ejects", 0),
    }


def earned(rows, last=None, gravity=None, wing=False, deposits=(), extras=None,
           tally=None, cmdr=""):
    """The badges earned by the books (`rows`, `deposits`, `extras` by session
    id) and the journals' `tally`, and what the session just closed (`last`,
    with its body's gravity and whether a wing was there) adds. In ORDER."""
    got = set()
    rows = list(rows or [])
    if last and not any(r is last or (r.get("id") and r.get("id") == last.get("id")) for r in rows):
        rows.append(last)
    for row in rows:
        if row.get("kind") != "rhino" or not _tonnes(row):
            continue
        if _tonnes(row) >= HAUL_T:
            got.add("heavy_hauler")
        if _local_hour(row.get("started")) in NIGHT_HOURS:
            got.add("night_rider")
        if _number(row.get("credits")) >= PAYDAY_CR:
            got.add("big_payday")
        if _winged(row, (tally or {}).get("wing") or ()):
            got.add("wingman")
    if last and last.get("kind") == "rhino" and _tonnes(last):
        if _number(gravity) >= HIGH_G:
            got.add("high_g")
        if wing:
            got.add("wingman")
    if (tally or {}).get("defects"):
        got.add("turncoat")
    totals = _totals(rows, deposits, extras, tally, cmdr)
    for family, _name, levels, _how in FAMILIES:
        got.update(key for key, need in zip(keys_of(family, levels), levels)
                   if totals[family] >= need)
    return [name for name in ORDER if name in got]


def listing(names, tr=str):
    """Every badge, what earns it and what of it is in `names`, a line each,
    worded by `tr`. A badge's name is a name: the same in every language."""
    lines = []
    for family, name, levels, how in FAMILIES:
        keys = keys_of(family, levels)
        have = [ROMAN[i] for i, key in enumerate(keys) if key in names]
        if not levels:
            state = tr("you have it") if keys[0] in names else tr("not yet")
        else:
            state = tr("you have %s") % ", ".join(have) if have else tr("not yet")
        figures = "" if not levels or family in FIGURES_HIDDEN \
            else " (%s)" % " / ".join(str(n) for n in levels)
        lines.append("%s: %s%s - %s" % (name, tr(how), figures, state))
    return "\n".join(lines)


def to_send(settings):
    """The list the member page should be given now, or None when it has it:
    what is earned while the switch is on, and once an empty one after it
    goes off, so nothing stays up that is no longer meant to be."""
    settings = settings or {}
    names = list(settings.get(EARNED) or []) if settings.get(SWITCH) else []
    if not str(settings.get("portal_token") or "").strip():
        return None
    return None if names == list(settings.get(SENT) or []) else names
