"""A mining location added from anywhere (1.204): its system, body and number
typed, and the materials it is said to hold. No position is needed: the
location is kept as "no position yet", and logging the signal while standing
in it fills that in.

No window code: what was typed in, what to record or why not out.
"""
import re

import freemarks as FM
import survey as SV

NO_POSITION = "no position yet"
NEEDS_SYSTEM = "Which system is it in?"
NEEDS_BODY = "Which body is it on? The name as the game shows it, or just the end of it: A 1."
NEEDS_NUMBER = "The signal number is a whole number, 1 to %d."
NEEDS_POSITION = "The position is a latitude and a longitude: 21.40, -63.89. Leave it blank if you have none."
# "A 1", "3", "AB 2 c": the end of a body's name, without its system.
_SHORT = re.compile(r"^(?:[A-Z]{1,5} )?\d{1,3}(?: [a-z])*$", re.I)


def full_body(system, body):
    """The body's whole name: "A 1" in Ega is "Ega A 1". A name that is
    already whole, or a body with a name of its own, is left as typed."""
    system, body = " ".join(str(system or "").split()), " ".join(str(body or "").split())
    if system and _SHORT.match(body):
        return "%s %s" % (system, body)
    return body


def next_number(rows):
    """The lowest signal number not yet used among a body's locations."""
    used = {str(row.get("location") or "").strip() for row in rows or []}
    number = 1
    while str(number) in used:
        number += 1
    return str(number)


def read(system, body, number, names, position="", most=40):
    """What was typed, checked: {"system", "body", "number" ("" for the next
    one free), "names", "spot"}. ValueError says what is wrong or missing."""
    system = " ".join(str(system or "").split())
    if not system:
        raise ValueError(NEEDS_SYSTEM)
    body = full_body(system, body)
    if not body:
        raise ValueError(NEEDS_BODY)
    number = str(number or "").strip()
    if number and not (number.isdigit() and 1 <= int(number) <= most):
        raise ValueError(NEEDS_NUMBER % most)
    kept = []
    for part in str(names or "").split(","):
        part = part.strip()
        if not part or part.lower() == "none":
            continue
        name = SV.known_commodity(part)
        if not name:
            near = SV.matches(SV.KNOWN_COMMODITIES, part)
            if len(near) != 1:
                raise ValueError("%s is not a material EDSMT knows. Pick it from the list." % part)
            name = near[0]
        if name not in kept:
            kept.append(name)
    spot = None
    if str(position or "").strip():
        try:
            spot = FM.read_position(position)
        except ValueError:
            raise ValueError(NEEDS_POSITION)
        if abs(spot[0]) > 90 or abs(spot[1]) > 180:
            raise ValueError(NEEDS_POSITION)
    return {"system": system, "body": body, "number": str(int(number)) if number else "",
            "names": kept, "spot": spot}


def placed(row):
    """Whether a location's position is known."""
    try:
        float(row["lat"]), float(row["lon"])
    except (TypeError, ValueError, KeyError):
        return False
    return True


def record(store, asked, cmdr=""):
    """Put it in the records. (the location, "new" / "more" / "same"): an
    existing one keeps its position and gains the materials it did not have.
    A visit is not claimed: the day you were last there stays empty."""
    system, body = asked["system"], asked["body"]
    number = asked["number"] or next_number(store.locations_on(system, body))
    held = store.location(system, body, number)
    offered = store.offered(held)
    fresh = [name for name in asked["names"] if name not in offered]
    spot = asked["spot"] if not (held and placed(held)) else None
    if held is not None and not fresh and spot is None:
        return held, "same"
    row = store.set_location(system, body, number,
                             lat=spot[0] if spot else None, lon=spot[1] if spot else None,
                             commodities=(offered + fresh) or None,
                             cmdr=cmdr if held is None else "",
                             recorded=str((held or {}).get("recorded") or ""))
    return row, "new" if held is None else "more"


def words(row, what):
    """What the app says afterwards."""
    where = "Location %s on %s" % (row["location"], row["body"])
    if what == "same":
        return "%s is already in My sites with all of that." % where
    names = SV.Survey.offered(row)
    listed = ": " + ", ".join(names) if names else ""
    if what == "more":
        return "%s brought up to date%s." % (where, listed)
    if placed(row):
        return "%s added%s." % (where, listed)
    return ("%s added%s. It has no position yet: pick signal %s when you are "
            "standing in it and log it, and the position is filled in."
            % (where, listed, row["location"]))
