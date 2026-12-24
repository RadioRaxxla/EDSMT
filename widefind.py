"""Deposits across many systems (1.204).

What the Find window's "Many systems" table shows, worked out from the
community server's answer: every body - or every system - within reach of
a system you name that carries what you are after, nearest first. Each row
says what was found there, on what kind of ground, how many finds, sites
and rigs, how many of its sites are worked out, when it was last seen and
whose Powerplay system it is.

It is built from what commanders shared. A row is what was found there,
not all a body holds.

Pure logic: no Tk, no network. Every cell is (text, colour key, sort key);
the colour keys are "" (plain), "good", "warn", "bad" and "dim".
"""
import datetime as dt
import json
import math
import time
import urllib.parse

import survey as SV

# The Find window's own tag for this search; the app routes on it.
TAG = "many-systems"

HEADERS_BODY = ("System", "Body", "Distance", "Ground", "Carries", "Finds",
                "Sites", "Rigs", "Worked out", "Last seen", "Power", "State")
HEADERS_SYSTEM = ("System", "Bodies", "Distance", "Ground", "Carries", "Finds",
                  "Sites", "Rigs", "Worked out", "Last seen", "Power", "State")

# How far out, when not told, and the furthest the server goes.
DEFAULT_LY = 250
MOST_LY = 20000

# The kinds of body, as the filter names them and as the game does.
GROUNDS = (("HMC", SV.HMC), ("Metal rich", SV.RICH), ("Rocky", SV.ROCKY),
           ("Rocky ice", SV.RICE), ("Icy", SV.ICY))
GROUND_NAMES = tuple(name for name, _kind in GROUNDS)

ANY = "Any"
NO_POWER = "No power"
STATES = (ANY, "Stronghold", "Fortified", "Exploited", "Unoccupied")
GROUPS = (("Body", "body"), ("System", "system"))
MATCHES = (("Any ticked", "any"), ("All ticked", "all"))
AT_LEAST = ("1", "2", "3", "5", "10", "20")

# How many commodities a row names before it says "and n more".
CARRIES_SHOWN = 4

DEFAULT_SPEC = {"near": "", "within_ly": DEFAULT_LY, "commodities": [],
                "grounds": [], "power": ANY, "state": ANY, "group": "Body",
                "match": "Any ticked", "min_deposits": 1,
                "hide_worked": True, "verified": False}

LINK_BASE = "https://inara.cz/elite/starsystem/?search="


def spec(**changes):
    """What the filters say, as query() takes it."""
    out = dict(DEFAULT_SPEC)
    out.update({k: v for k, v in changes.items() if k in DEFAULT_SPEC})
    return out


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _whole(value):
    number = _number(value)
    return int(number) if number is not None else 0


def _key(choices, label, default):
    text = str(label or "").strip().lower()
    for name, key in choices:
        if text in (name.lower(), str(key).lower()):
            return key
    return default


def ground_classes(names):
    """The game's own class names for the kinds ticked, in the filter's order.
    A name it does not know is left out."""
    wanted = {str(n or "").strip().lower() for n in names or ()}
    return [kind for name, kind in GROUNDS
            if name.lower() in wanted or kind.lower() in wanted]


def within(value):
    """A radius the server takes: Anywhere (0 or blank) is as far as it goes."""
    number = _number(value)
    if number is None or number <= 0:
        return MOST_LY
    return int(min(max(number, 1), MOST_LY))


def query(filters):
    """The parameters the community server is asked with, less where from.
    Only what is set: every default is the server's own."""
    filters = spec(**(filters or {}))
    out = {"within_ly": within(filters["within_ly"])}
    names = [str(n).strip() for n in filters["commodities"] or () if str(n).strip()]
    if names:
        out["commodity"] = ",".join(names)
        if len(names) > 1 and _key(MATCHES, filters["match"], "any") == "all":
            out["match"] = "all"
    kinds = ground_classes(filters["grounds"])
    if kinds:
        out["ground"] = ",".join(kinds)
    power = str(filters["power"] or "").strip()
    if power and power != ANY:
        out["power"] = "none" if power == NO_POWER else power
    state = str(filters["state"] or "").strip()
    if state and state != ANY:
        out["state"] = state
    if _key(GROUPS, filters["group"], "body") == "system":
        out["group"] = "system"
    least = _whole(filters["min_deposits"])
    if least > 1:
        out["min_deposits"] = least
    if not filters["hide_worked"]:
        out["include_depleted"] = "true"
    if filters["verified"]:
        out["verified_only"] = "true"
    return out


def centre(typed, here_name="", here_pos=None):
    """Where a search is measured from: the system typed, else the position
    the game gave, else the name of the system the commander is in. None when
    there is nowhere to measure from."""
    name = " ".join(str(typed or "").split())
    if name:
        return name
    if here_pos is not None:
        try:
            triple = tuple(float(v) for v in here_pos)
        except (TypeError, ValueError):
            triple = ()
        if len(triple) == 3:
            return triple
    name = " ".join(str(here_name or "").split())
    return name or None


def parse(message):
    """The server's answer as a dict, or None when it is not one."""
    if isinstance(message, dict):
        return message
    try:
        data = json.loads(message)
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def rows(answer):
    """The rows of an answer, nearest first as the server sent them."""
    answer = answer if isinstance(answer, dict) else {}
    return [r for r in answer.get("rows") or () if isinstance(r, dict)]


def by_system(answer):
    return str((answer or {}).get("group") or "").strip().lower() == "system"


def headers(answer):
    return HEADERS_SYSTEM if by_system(answer) else HEADERS_BODY


def _epoch(stamp):
    text = str(stamp or "").strip()
    if not text:
        return None
    try:
        when = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return when.timestamp()


def _plural(count, word, many=None):
    return "%d %s" % (count, word if count == 1 else (many or word + "s"))


def carries_text(row, limit=CARRIES_SHOWN):
    """What was found there, most finds first: "Monazite 4, Bastnasite 2"."""
    found = [c for c in (row or {}).get("commodities") or () if isinstance(c, dict)]
    parts = ["%s %d" % (str(c.get("name") or "?"), _whole(c.get("deposits")))
             for c in found[:limit]]
    if len(found) > limit:
        parts.append("and %d more" % (len(found) - limit))
    return ", ".join(parts)


def seen_cell(stamp, now=None):
    at = _epoch(stamp)
    if at is None:
        return ("-", "dim", None)
    age = max(0.0, (time.time() if now is None else now) - at)
    days = int(age // 86400)
    text = "today" if days < 1 else "yesterday" if days < 2 else "%d days ago" % days
    return (text, "good" if days < 7 else "" if days <= 30 else "dim", age)


def cells(row, system_rows=False, now=None):
    """One row of cells, in headers() order."""
    row = row if isinstance(row, dict) else {}
    system = str(row.get("system") or "")
    body = str(row.get("body") or "")
    far = _number(row.get("distance_ly"))
    ground = " ".join(str(row.get("ground") or "").split())
    carried = carries_text(row)
    finds, sites, rigs = (_whole(row.get(k)) for k in ("deposits", "sites", "rigs"))
    worked = _whole(row.get("worked_out_sites"))
    if worked <= 0:
        worked_cell = ("none", "", 0)
    elif sites and worked >= sites:
        worked_cell = ("all %d" % worked if worked > 1 else "yes", "bad", worked)
    else:
        worked_cell = ("%d of %d" % (worked, sites), "warn", worked)
    power = str(row.get("power") or "").strip()
    state = str(row.get("state") or "").strip()
    second = ("%d" % _whole(row.get("bodies")), "", _whole(row.get("bodies"))) \
        if system_rows else (body, "", body.lower())
    return [
        (system, "", system.lower()),
        second,
        ("%.1f Ly" % far, "", far) if far is not None else ("-", "dim", None),
        (ground, "", ground.lower()) if ground else ("-", "dim", None),
        (carried, "", carried.lower()) if carried else ("-", "dim", None),
        ("%d" % finds, "good" if row.get("verified") else "", finds),
        ("%d" % sites, "", sites),
        ("%d" % rigs, "", rigs),
        worked_cell,
        seen_cell(row.get("last_seen"), now),
        (power, "", power.lower()) if power else ("-", "dim", None),
        (state, "", state.lower()) if state else ("-", "dim", None),
    ]


def headline(answer):
    """The sentence over the table: how many, how far out and from where -
    or why there are none."""
    if not isinstance(answer, dict):
        return "The community server sent something unreadable."
    if answer.get("missing"):
        return ("The search across many systems is not on the community server "
                "yet - it arrives with its next update.")
    if answer.get("unplaced"):
        return ("No position is known for %s yet - check the spelling, or leave "
                "the box blank to search from where you are."
                % " ".join(str(answer["unplaced"]).split()))
    found = rows(answer)
    reach = _number(answer.get("within_ly")) or DEFAULT_LY
    where = str((answer.get("centre") or {}).get("system") or "").strip()
    place = "%d Ly of %s" % (round(reach), where) if where \
        else "%d Ly of where you are" % round(reach)
    if not found:
        if answer.get("powerplay") is False and "Powerplay" in str(answer.get("note") or ""):
            return ("The community server has no Powerplay state yet, so that "
                    "filter cannot be answered. Set Power and State to Any.")
        return ("Nothing shared within %s matches those filters. Widen the "
                "distance, or tick fewer filters." % place)
    what = "system" if by_system(answer) else "body"
    count, total = len(found), _whole(answer.get("total")) or len(found)
    lead = "The nearest %d of %d" % (count, total) if total > count else "%d" % count
    many = "systems" if what == "system" else "bodies"
    words = "%s %s within %s, nearest first." % (
        lead, what if (count == 1 and total <= count) else many, place)
    finds = sum(_whole(r.get("deposits")) for r in found)
    words += " %s between them, from what commanders shared." % _plural(finds, "find")
    if answer.get("complete") is False:
        words += " The search was wider than the server reads in one go: narrow it for the rest."
    return words


def tone(answer):
    """The headline's colour key: "good" with rows to show, else "warn"."""
    if isinstance(answer, dict) and not answer.get("missing") and rows(answer):
        return "good"
    return "warn"


def system_link(system):
    """The address of a system's page, or "" for no name."""
    name = " ".join(str(system or "").split())
    if not name:
        return ""
    return LINK_BASE + urllib.parse.quote(name, safe="")


def copy_line(row):
    """A row as one line to paste: where, what and how far."""
    row = row if isinstance(row, dict) else {}
    place = str(row.get("body") or "").strip() or str(row.get("system") or "").strip()
    bits = [place]
    carried = carries_text(row)
    if carried:
        bits.append(carried)
    far = _number(row.get("distance_ly"))
    if far is not None:
        bits.append("%.1f Ly" % far)
    return " - ".join(bit for bit in bits if bit)
