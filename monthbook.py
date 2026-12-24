"""Earnings by the month (1.204).

The Sessions page added up a calendar month at a time: how many sessions,
the hours, what was mined and sold, the credits kept and what that came to
an hour. A session counts in the month it started, in UTC as the journal
and the leaderboard have it, and one that runs past midnight on the last
day stays whole. A session with no readable start is counted in no month,
and the page says how many there were.

Pure: no window, no files.
"""
import journalrows as JR
import survey as SV

HEADERS = ("Month", "Sessions", "Time", "Mined", "Tonnes", "Sold", "Credits",
           "Cr/hr", "t/hr", "Merits", "Best session")
VIEWS = ("Each session", "By month")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")


def month_of(row):
    """"2026-12" for a session, or "" when its start cannot be read."""
    text = str((row or {}).get("started") or "").strip()
    if not SV._epoch(text):
        return ""
    year, month = text[:4], text[5:7]
    if not (year.isdigit() and month.isdigit() and 1 <= int(month) <= 12):
        return ""
    return "%s-%s" % (year, month)


def name_of(month):
    """"December 2026" for "2026-12"."""
    year, _dash, number = str(month).partition("-")
    try:
        return "%s %s" % (MONTHS[int(number) - 1], year)
    except (ValueError, IndexError):
        return str(month)


def months(rows, merits=None):
    """One line a month with a session in it, newest first. `merits` is asked
    for each session's merits; without it they are 0."""
    found = {}
    for row in rows or ():
        month = month_of(row)
        if not month:
            continue
        got = found.setdefault(month, {
            "month": month, "name": name_of(month), "sessions": 0, "hours": 0.0,
            "mined": {}, "sold": {}, "tonnes": 0, "earned": 0.0, "merits": 0,
            "best": 0.0, "best_day": ""})
        kept = SV.earned(row)
        got["sessions"] += 1
        got["hours"] += SV.session_hours(row)
        SV.add_counts(got["mined"], SV.unpack_counts(row.get("mined")))
        SV.add_counts(got["sold"], SV.unpack_counts(row.get("sold")))
        got["tonnes"] += JR.session_tonnes(row)[0]
        got["earned"] += kept
        got["merits"] += int(merits(row) or 0) if merits else 0
        if kept > got["best"]:
            got["best"], got["best_day"] = kept, str(row.get("started"))[:10]
    out = sorted(found.values(), key=lambda m: m["month"], reverse=True)
    for got in out:
        hours = got["hours"]
        got["cr_hr"] = got["earned"] / hours if hours > 0 else 0.0
        got["t_hr"] = got["tonnes"] / hours if hours > 0 else 0.0
    return out


def undated(rows):
    """How many sessions are in no month."""
    return sum(1 for row in rows or () if not month_of(row))


def said(rows, shown):
    """The status line: "3 month(s), 41 Rhino session(s)."."""
    text = "%d month(s), %d Rhino session(s)." % (
        len(shown), sum(m["sessions"] for m in shown))
    left = undated(rows)
    if left:
        text += " %d with no start time are left out." % left
    return text
