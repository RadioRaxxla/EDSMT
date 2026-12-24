"""Narrow a list of finds by what is left in them (1.204).

One choice, the same words in Find and in My sites:

    Any amount        nothing is hidden by this
    High only         High
    Medium or more    Medium and High
    Low only          Low
    Worked out only   the ones reported stripped, and nothing else

A find nobody has put an amount on cannot be judged, so the three amount
choices keep it: a filter narrows what is known, it does not hide what is
not. "Worked out only" is the other way round - it lists only what is known
to be gone.

No window code: an amount and a flag in, yes or no out.
"""

import survey as SV

ANY = "Any amount"
HIGH = "High only"
MEDIUM_UP = "Medium or more"
LOW = "Low only"
WORKED_OUT = "Worked out only"

CHOICES = (ANY, HIGH, MEDIUM_UP, LOW, WORKED_OUT)

# The lowest and highest place on SV's own scale each amount choice allows.
_RANGE = {HIGH: (3, 3), MEDIUM_UP: (2, 3), LOW: (1, 1)}

NONE_MATCH = "None of these is %s. Set Amount back to Any amount to see them all."


def choice(value):
    """A stored or typed value as one of CHOICES; Any amount when it is not."""
    text = str(value or "").strip().lower()
    for name in CHOICES:
        if name.lower() == text:
            return name
    return ANY


def narrows(value):
    """True when the choice hides anything at all."""
    return choice(value) != ANY


def wants_worked_out(value):
    """True when the choice lists the worked-out finds, so whatever hides
    them has to stand aside."""
    return choice(value) == WORKED_OUT


def keeps(amount, worked_out, value):
    """Does the choice keep a find with this amount and worked-out flag?"""
    picked = choice(value)
    if picked == ANY:
        return True
    gone = bool(worked_out) or SV.is_depleted(amount)
    if picked == WORKED_OUT:
        return gone
    if gone:
        return False
    rank = SV.amount_rank(str(amount or "").strip())
    if rank < 0:
        return True
    low, high = _RANGE[picked]
    return low <= rank <= high


def keeps_find(row, value):
    """keeps() for a Find row: "amount" and "worked_out"."""
    row = row or {}
    return keeps(row.get("amount"), row.get("worked_out"), value)


def keeps_deposit(row, value):
    """keeps() for one of a site's deposits: "amount" and "depleted"."""
    row = row or {}
    return keeps(row.get("amount"), row.get("depleted"), value)


def none_match(value):
    """What an emptied list says."""
    words = {HIGH: "High", MEDIUM_UP: "Medium or High", LOW: "Low",
             WORKED_OUT: "worked out"}.get(choice(value), "")
    return NONE_MATCH % words if words else ""
