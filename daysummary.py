"""Your day on the surface in one message (1.204).

A webhook with Daily summary on is sent one message for each day you mined:
how many Rhino sessions, how long, the tonnes of each commodity and what was
sold. It goes the first time EDSMT is running after that day is over, once,
and a day with no mining sends nothing.

A day is the game's day, midnight to midnight UTC, and a session belongs to
the day it ended on.

No window code and no network: session rows in, totals out.
"""

import time

import survey as SV

# The settings key holding the last day a summary was made for.
SENT_KEY = "discord_daily_sent"
_DAY_S = 86400


def today(now=None):
    """The game's date now, as 2026-12-22."""
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() if now is None else now))


def yesterday(now=None):
    """The last whole day: the one a summary is made for."""
    return today((time.time() if now is None else now) - _DAY_S)


def day_of(row):
    """The day a session row belongs to; "" while it is still running."""
    row = row or {}
    if not str(row.get("closed") or "").strip():
        return ""
    stamp = str(row.get("ended") or row.get("closed") or row.get("started") or "").strip()
    day = stamp[:10]
    if len(day) == 10 and day[4] == "-" and day[7] == "-" \
            and day.replace("-", "").isdigit():
        return day
    return ""


def due(sent, now=None):
    """The day to summarise now, or "" when yesterday's has been done."""
    day = yesterday(now)
    return "" if str(sent or "").strip() >= day else day


def totals(sessions, day):
    """What was done on `day`: None when nothing was mined on it, else

        {"day", "sessions", "hours", "tonnes", "mined": {name: tonnes},
         "credits", "places": [system / body, ...]}
    """
    count, hours, credits = 0, 0.0, 0.0
    mined, places = {}, []
    for row in sessions or ():
        if day_of(row) != day:
            continue
        dug = SV.unpack_counts(row.get("mined") or "")
        if not dug:
            continue
        count += 1
        hours += SV.session_hours(row)
        credits += SV.earned(row)
        for name, tonnes in dug.items():
            mined[name] = mined.get(name, 0) + tonnes
        place = " / ".join(p for p in (str(row.get("system") or "").strip(),
                                       str(row.get("body") or "").strip()) if p)
        if place and place not in places:
            places.append(place)
    if not count:
        return None
    return {"day": day, "sessions": count, "hours": hours,
            "tonnes": sum(mined.values()), "mined": mined,
            "credits": int(round(credits)), "places": places}


def spent(hours):
    """2.5 hours as "2h 30m"; nothing for no time."""
    minutes = int(round(float(hours or 0) * 60))
    return "%dh %02dm" % divmod(minutes, 60) if minutes > 0 else ""
