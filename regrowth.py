"""Depleted deposits and when to look at them again (1.10035).

How fast a deposit grows back is not published, and measurements differ from
ground to ground, so nothing here assumes a number it can act on silently.
What it keeps is a short, honest record on each deposit:

    depleted_at   when it was FIRST marked depleted (UTC)
    rechecks      each time you went back, found it still empty and said so

and a few rules over those two dates:

  * a deposit marked depleted stays marked: nothing lifts the mark on a
    timer (1.10042). It is lifted when you say it has grown back, or when the
    first tonne of its own commodity is refined at it;
  * until the community's reports have measured how long deposits take to
    come back, a fortnight (HOLD_DAYS) after it was worked out its card says
    "depleted 14 days - recheck due"; once they have, it is their time
    (regrow_days), and the card says "may be back - needs a check";
  * if you look, and mark it still depleted with nothing refined there since,
    the FIRST date is kept, the look is added to the list, and the card says
    "depleted 15 days - recheck in 7 days"; RECHECK_DAYS (7) after that look
    it is due again;
  * tonnes refined at it since it was marked mean it has grown back, so the
    next time it is worked out that is a new depletion, with a new first date.

Until the reports have measured it, the commander's own records can (1.204,
own_measure): every deposit marked back leaves a note with the days it had
been worked out, and with MIN_SEEN of those their middle value stands in for
the fortnight. Those days run to when it was FOUND full, so it may have been
back sooner. The last look that found it still empty is the other end, and is
kept in the same note; the two ends are said as a range.

No window code in here: everything is a function of a deposit row and a
clock, so the whole timeline can be checked day by day.
"""

import calendar
import functools
import math
import re
import time

import survey as SV

HOLD_DAYS = 14
RECHECK_DAYS = 7

# 1.204: how long a deposit takes to come back has not been measured from
# recorded sessions, so the fortnight above is a guess and is said to be one.
# Measuring it needs the commander's own sessions; once it has been done,
# put the measured days in MEASURED_HOLD_DAYS and set the flag True. Nothing
# else needs to change: hold_days() is the one place the figure is read.
REFORMATION_MEASURED = False
MEASURED_HOLD_DAYS = None
ESTIMATE_TEXT = "the time to wait is an estimate - not measured yet"
DAY = 86400.0

# How close counts as having arrived at a deposit, for "it is due a look".
ARRIVED_M = 100.0

# What a deposit reads once the time the community's reports measured has
# passed since it was worked out.
BACK_TEXT = "may be back - needs a check"

_NOTE_DATE = re.compile(r"(\d{2})/(\d{2})/(\d{4})(?:\s+(\d{2}):(\d{2}))?")


def hold_days():
    """The days after which a deposit with no community figure is due a
    look: the measured time once REFORMATION_MEASURED, else the fortnight."""
    if REFORMATION_MEASURED and MEASURED_HOLD_DAYS:
        return float(MEASURED_HOLD_DAYS)
    return float(HOLD_DAYS)


def is_estimate(regrow_days=None):
    """True while the wait before a recheck is a guess: no figure from the
    community's reports and none measured here."""
    return not regrow_days and not REFORMATION_MEASURED


# How many of your own deposits seen back make a figure (1.204).
MIN_SEEN = 3

# When the game's own updates went live (UTC). Deposits found empty before one
# were found with stock after it, sooner than they had been coming back, so a
# return that spans an update says nothing about how long a deposit takes. The
# numbered updates only, not the small fixes that follow them.
GAME_UPDATES = ("2026-10-20T07:00:00Z", "2026-12-09T07:00:00Z")


def spans_update(start, end):
    """True when a game update went live between the two times (seconds)."""
    return any(start < at < end for at in map(when_of, GAME_UPDATES) if at)


def _line_time(line):
    """The local date a note line ends with, as seconds, or None."""
    found = _NOTE_DATE.search(line)
    if not found:
        return None
    day, month, year, hour, minute = found.groups()
    try:
        return float(time.mktime((int(year), int(month), int(day),
                                  int(hour or 12), int(minute or 0), 0, 0, 0, -1)))
    except (OverflowError, ValueError):
        return None


# The lines set_active_changes(), first_tonne_changes() and
# still_depleted_changes() write, and a mark lifted by editing the amount.
_CAME_BACK = re.compile(r"Regrown(?: - the first tonne refined)? "
                        r"\((?:depleted|worked out) (\d+) d(?: ago)?"
                        r"(?:, still empty at (\d+) d)?\)")
_LOOKED = re.compile(r"Rechecked: still depleted at (\d+) days")
_LIFTED = re.compile(r"Amount .*\(was Depleted\)")


@functools.lru_cache(maxsize=4096)
def _days_back(notes, updates=()):
    """(longest seen still empty, days to found full) for each time it came
    back; the first is 0 when nobody looked. One that spans a game update is
    left out. `updates` is only there so the answer kept is for that list."""
    out, empty = [], 0
    for line in notes.splitlines():
        looked = _LOOKED.match(line)
        if looked:
            empty = max(empty, int(looked.group(1)))
        elif _LIFTED.match(line):
            empty = 0
        elif line.startswith("Regrown"):
            found = _CAME_BACK.match(line)
            if found:
                full = int(found.group(1))
                seen = max(int(found.group(2) or 0), empty if empty <= full else 0)
                at = _line_time(line[found.end():])
                # The note keeps whole days, so it may have begun a day sooner.
                refilled = at is not None and spans_update(at - (full + 1) * DAY, at)
                # Under a day is a mark put on by mistake and taken off again.
                if full >= 1 and not refilled:
                    out.append((seen, full))
            empty = 0
    return tuple(out)


def _empty_for(deposit, whole=False):
    """Whole days it had been worked out at the last look that found it still
    empty, 0 with no look. `whole` leaves out looks with a game update
    between: it may have come back then and been worked out by somebody else."""
    first = first_date(deposit)
    if first is None:
        return 0
    return max([int((at - first) // DAY) for at in looks(deposit)
                if at >= first and not (whole and spans_update(first, at))] or [0])


def own_measure(deposits, commodity=""):
    """{"count", "low", "high", "days"} from your own deposits seen back, or
    None with fewer than MIN_SEEN. The commodity's own once it has that
    many, else all of them. Returns that span a game update are left out.

    "low" and "high" are the soonest and latest found full. "empty", when
    there is one, is the longest any was seen still empty (one still worked
    out counts). Where that is no later than "low" the two bracket the time
    and "days" is "low"; otherwise "days" is the middle of those found full."""
    wanted = SV.fold(SV.canonical(commodity or "") or "")
    own, every = ([], []), ([], [])
    for row in deposits or ():
        seen = _days_back(str(row.get("notes") or ""), GAME_UPDATES)
        now_empty = _empty_for(row, whole=True) if depleted(row) and not refined_since(row) else 0
        groups = [every]
        if wanted and SV.fold(SV.canonical(row.get("commodity") or "") or "") == wanted:
            groups.append(own)
        for back, empty in groups:
            back.extend(seen)
            empty.append(now_empty)
    back, empties = own if len(own[0]) >= MIN_SEEN else every
    if len(back) < MIN_SEEN:
        return None
    days = sorted(full for _empty, full in back)
    middle = len(days) // 2
    typical = days[middle] if len(days) % 2 else (days[middle - 1] + days[middle] + 1) // 2
    out = {"count": len(days), "low": days[0], "high": days[-1], "days": typical}
    empty = max([seen for seen, _full in back] + empties)
    if empty:
        out["empty"] = empty
        if empty <= days[0]:
            out["days"] = days[0]
    return out


def stamp(epoch):
    """Seconds as the UTC stamp the records use."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def when_of(text):
    """A stored date as seconds, or None. UTC stamps, plain dates, and the
    local dd/mm/yyyy a note line carries."""
    text = str(text or "").strip()
    if not text:
        return None
    found = SV._epoch(text)
    if found:
        return float(found)
    try:
        return float(calendar.timegm(time.strptime(text[:10], "%Y-%m-%d")))
    except (ValueError, OverflowError):
        return None


def depleted(deposit):
    """True while the deposit is marked depleted."""
    return SV.is_depleted((deposit or {}).get("amount"))


def tag(deposit):
    """"DEPLETED 21 Nov" for a deposit marked depleted - the day it was first
    marked - or "DEPLETED" with no day known; "" for one that is not. What
    the map and the deposit list put beside its name until somebody says it
    is back (1.201: a tester saw only a hollow ring and could not tell why)."""
    if not depleted(deposit):
        return ""
    first = first_date(deposit)
    if first is None:
        return "DEPLETED"
    try:
        day = time.strftime("%d %b", time.localtime(first)).lstrip("0")
    except (OverflowError, OSError, ValueError):
        return "DEPLETED"
    return "DEPLETED " + day


def first_date(deposit):
    """When it was first marked depleted, as seconds, or None.

    The stored first date where there is one; otherwise the last "Mined"
    line in its notes, which is what every deposit worked out before this
    version carries."""
    stored = when_of((deposit or {}).get("depleted_at"))
    if stored:
        return stored
    found = None
    for line in str((deposit or {}).get("notes") or "").splitlines():
        if line.strip().lower().startswith("mined"):
            match = _NOTE_DATE.search(line)
            if match:
                found = match
    if not found:
        return None
    day, month, year, hour, minute = found.groups()
    try:
        return float(time.mktime((int(year), int(month), int(day),
                                  int(hour or 12), int(minute or 0), 0, 0, 0, -1)))
    except (OverflowError, ValueError):
        return None


def looks(deposit):
    """Each look that found it still depleted, oldest first, as seconds."""
    out = []
    for part in str((deposit or {}).get("rechecks") or "").split(";"):
        found = when_of(part)
        if found:
            out.append(found)
    return sorted(out)


def refined_since(deposit):
    """True if its own commodity has been refined at it since it was marked.

    Its own commodity only: a by-product refined at a neighbour is credited
    to the nearest deposit, and that must not make an empty one look grown."""
    own, _others = SV.own_tonnes(deposit or {})
    return own > 0


def standing(deposit, now=None, regrow_days=None):
    """Where a deposit is in its timeline.

    state is one of
      intact   - not marked depleted
      unknown  - depleted, but nothing says since when
      fresh    - depleted, and not yet the time to look
      look     - HOLD_DAYS or more (or RECHECK_DAYS after a look) with no
                 measured time: "recheck due"
      back     - the time the community's reports measured (`regrow_days`)
                 has passed: "may be back - needs a check"
      waiting  - looked at and still depleted, inside the days after the look
      regrown  - tonnes refined at it since it was marked

    `due` is True when a look is what it needs. `text` is the card's line.
    The mark itself is never taken off by this: only by a person, or by the
    first tonne refined.
    """
    now = time.time() if now is None else now
    out = {"state": "intact", "age_days": None, "due": False, "text": "",
           "off_in_days": None, "look_age_days": None, "looks": 0,
           "estimate": False}
    if not depleted(deposit):
        return out
    first = first_date(deposit)
    if first is None:
        out.update(state="unknown", text="depleted - since when is not known")
        return out
    age = max(0, int((now - first) // DAY))
    out["age_days"] = age
    seen = [at for at in looks(deposit) if at >= first]
    out["looks"] = len(seen)
    if refined_since(deposit):
        out.update(state="regrown", text="depleted %d d ago, but tonnes have been "
                   "refined here since - it has grown back" % age)
        return out
    if seen:
        last = seen[-1]
        at = max(0, int((last - first) // DAY))
        out["look_age_days"] = at
        left = last + RECHECK_DAYS * DAY - now
        if left <= 0:
            out.update(state="look", due=True,
                       text="confirmed depleted at %d days - recheck due" % at)
        else:
            days = int(math.ceil(left / DAY))
            out.update(state="waiting", off_in_days=days,
                       text="depleted %d days - recheck in %d days"
                       % (at, days))
        return out
    if regrow_days and (now - first) >= float(regrow_days) * DAY:
        out.update(state="back", due=True, text=BACK_TEXT)
        return out
    if not regrow_days and age >= hold_days():
        out.update(state="look", due=True, estimate=is_estimate(regrow_days),
                   text="depleted %d days - recheck due" % age)
        return out
    out.update(state="fresh", estimate=is_estimate(regrow_days),
               text="depleted today" if age == 0 else "depleted %d d ago" % age)
    return out


def card_lines(deposit, now=None, regrow_days=None):
    """The lines a deposit's card adds, [] for one that is not depleted."""
    info = standing(deposit, now, regrow_days)
    if not info["text"]:
        return []
    if info["estimate"]:
        return [info["text"], ESTIMATE_TEXT]
    return [info["text"]]


def mark_changes(deposit, now=None, regrow_days=None):
    """The fields to write when a deposit is marked depleted, and what that was.

    Returns (changes, kind). kind is
      "new"     - first depletion, or tonnes were refined since the last one:
                  the first date is now and the looks start again;
      "recheck" - it was due a look and is still empty: the first date is
                  kept and this look is added;
      "same"    - marked again before it was due a look, or inside the week
                  after a look: nothing moves.
    """
    now = time.time() if now is None else now
    first = first_date(deposit) if depleted(deposit) else None
    if first is not None and not refined_since(deposit):
        seen = [at for at in looks(deposit) if at >= first]
        # A look already made and still inside its week is not a new look.
        due = standing(deposit, now, regrow_days)["due"]
        if due:
            seen.append(now)
        return ({"amount": "Depleted", "depleted_at": stamp(first),
                 "rechecks": ";".join(stamp(at) for at in seen)},
                "recheck" if due else "same")
    return {"amount": "Depleted", "depleted_at": stamp(now), "rechecks": ""}, "new"


def still_depleted_changes(deposit, now=None, regrow_days=None):
    """What the card's "still depleted" button writes: a look, with its note."""
    now = time.time() if now is None else now
    changes, kind = mark_changes(deposit, now, regrow_days)
    if kind == "recheck":
        first = first_date(deposit)
        age = int((now - first) // DAY) if first else 0
        changes["notes"] = SV.stamp_note(
            (deposit or {}).get("notes"),
            "Rechecked: still depleted at %d days" % age)
    return changes, kind


def _still_empty(deposit):
    """", still empty at 15 d" for the note of one that has come back, or ""."""
    days = _empty_for(deposit)
    return ", still empty at %d d" % days if days else ""


def set_active_changes(deposit, now=None):
    """Regrown: the depleted mark off, the amount unread (blank) until it
    is read again, the dates cleared. The note keeps what it was."""
    info = standing(deposit, now)
    was = "" if info["age_days"] is None else \
        " (depleted %d d%s)" % (info["age_days"], _still_empty(deposit))
    return {"amount": "", "depleted_at": "", "rechecks": "",
            "notes": SV.stamp_note((deposit or {}).get("notes"),
                                   "Regrown" + was)}


def first_tonne_changes(deposit, now=None):
    """The first tonne of its own commodity refined at a deposit marked
    worked out: it has come back. The mark off, the amount unread (blank)
    until it is read again, the dates cleared, and the note says why."""
    info = standing(deposit, now)
    was = "" if info["age_days"] is None else \
        " (worked out %d d ago%s)" % (info["age_days"], _still_empty(deposit))
    return {"amount": "", "depleted_at": "", "rechecks": "",
            "notes": SV.stamp_note((deposit or {}).get("notes"),
                                   "Regrown - the first tonne refined" + was)}


def due_near(store, system, body, lat, lon, radius_m, now=None,
             within_m=ARRIVED_M, regrow_days=None):
    """The deposits on this body that need a look and are within reach of
    (lat, lon), nearest first, as (deposit, metres)."""
    try:
        lat, lon, radius = float(lat), float(lon), float(radius_m)
    except (TypeError, ValueError):
        return []
    if not radius:
        return []
    out = []
    for row in store.at(system, body):
        if not depleted(row):       # nothing to look at, so nothing to work out
            continue
        days = regrow_days(row.get("commodity")) if callable(regrow_days) else regrow_days
        if not standing(row, now, days)["due"]:
            continue
        try:
            metres = SV.surface_range_m(lat, lon, float(row["lat"]),
                                        float(row["lon"]), radius)
        except (KeyError, TypeError, ValueError):
            continue
        if metres <= within_m:
            out.append((row, metres))
    return sorted(out, key=lambda pair: pair[1])
