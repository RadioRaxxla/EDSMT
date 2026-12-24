"""1.204: the moments four Basic voice lines are for.

touchdown_hint ("Nearest mining location:"), locations_on_body ("mining
locations detected.") and rigs_cleared_relog ("Rigs from the last session
have been cleared.") and next_pin ("Next pin.") were recorded in every voice
but nothing said them.
This module only decides when each is due; the window speaks it. Pure
logic, never imports the window.
"""

# A rig marked this many seconds before the game was logged into is from the
# session before (the same slack the relog warning has always used).
RELOG_SLACK_S = 5


def from_last_session(rigs, started):
    """True when there are rigs and every one was marked before the game
    was logged into this time: clearing them is clearing the old session's.
    `started` is the epoch the game began; None or 0 says nothing is known."""
    if not rigs or not started:
        return False
    try:
        cutoff = float(started) - RELOG_SLACK_S
        return all(float(r.get("at") or 0) < cutoff for r in rigs)
    except (TypeError, ValueError, AttributeError):
        return False


def touchdown_voice(touched, count, count_told, can_say=None):
    """What to say on a touchdown, as ("line", id) and ("number", n) steps
    in order: the nearest location, then - once for each body, `count_told`
    saying it already was - how many mining locations there are.
    `can_say(n)` tells whether the voice picked can say a number: "Nearest
    mining location is number" is left out when it would stop there, and
    "mining locations on this one" is said without its number."""
    steps = []
    touched = str(touched or "").strip()
    if touched.isdigit() and (can_say is None or can_say(int(touched))):
        steps.append(("line", "touchdown_hint"))
        steps.append(("number", int(touched)))
    try:
        total = int(count or 0)
    except (TypeError, ValueError):
        total = 0
    if total > 0 and not count_told:
        if can_say is None or can_say(total):
            steps.append(("number", total))
        steps.append(("line", "locations_on_body"))
    return steps


def next_pin_due(said_key, current_key, told_key):
    """True when the pin the plan points at has moved on from the one just
    said as reached (`said_key`) and "Next pin." has not yet been said for
    the new one (`told_key` is the pin it last followed)."""
    if not said_key or not current_key or current_key == said_key:
        return False
    return current_key != told_key
