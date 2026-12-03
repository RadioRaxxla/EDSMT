"""Rig keys for two Rhinos (1.202): which Rhino a key is for, and what to say
when a rig is the other Rhino's.

A ship can carry two Rhinos and each puts down six rigs. The first Rhino is
A, the second B. The A keys (rig 1 to 6 down and up) act on Rhino A's rigs and
the B keys on Rhino B's, whichever Rhino is being driven. A Rhino cannot
collect the other's rigs - that is the game - so a list of rigs to pick up
puts the Rhino's own first and says so against the other's, and marking one of
the other's up asks for a second press.

Pure logic, no toolkit: edsmt.py wires it.
"""

SLOTS = 6
FIRST = "A"
SECOND = "B"
LETTERS = (FIRST, SECOND)
CONFIRM_S = 8


def action(letter, n, up=False):
    """The hotkey action for a rig: "rig3" (A) or "rigB3" (B), "rig3up" or
    "rigB3up" for collected. A keeps the names it has always had."""
    return "rig%s%d%s" % ("" if letter == FIRST else letter, int(n),
                          "up" if up else "")


def setting(letter, n, up=False):
    return "hotkey_" + action(letter, n, up)


def actions(letter, up=False):
    return tuple(action(letter, n, up) for n in range(1, SLOTS + 1))


def setting_names():
    """Every setting that is for the second Rhino, down then up."""
    return (tuple(setting(SECOND, n) for n in range(1, SLOTS + 1))
            + tuple(setting(SECOND, n, up=True) for n in range(1, SLOTS + 1)))


def default_key(letter, n, up=False):
    """A: Alt+4 to Alt+9 down, Ctrl+Alt (AltGr) with the same number up. B:
    the same with Shift added."""
    base = "CTRL+ALT+%d" if up else "ALT+%d"
    key = base % (int(n) + 3)
    return key if letter == FIRST else "SHIFT+" + key


def order_of(journal_ids, rig_owners, current):
    """The Rhinos in the order they were first driven, as strings: the
    journal's own order, then any that only the rigs name, then the one being
    driven. The first is A, the second B."""
    order = []
    for rid in list(journal_ids or []) + list(rig_owners or []) + [current]:
        if rid is None:
            continue
        rid = str(rid)
        if rid not in order:
            order.append(rid)
    return order


def rhino_for(letter, order, current):
    """(known, id) for a letter. A Rhino the journal has not named is not
    known; the first Rhino with none named at all is "whichever", the way it
    always was, so one Rhino and no IDs behaves as before."""
    index = LETTERS.index(letter)
    if index < len(order):
        return True, order[index]
    if index == 0:
        return True, None if current is None else str(current)
    return False, None


def letter_of(rhino, order):
    """"A" or "B" for a Rhino's ID, or "?"."""
    try:
        return "ABCDEFGH"[order.index(None if rhino is None else str(rhino))]
    except (ValueError, IndexError):
        return "?"


def own(rig_srv, current):
    """Whether a rig is this Rhino's. Not knowing either side means yes."""
    return current is None or rig_srv is None or str(rig_srv) == str(current)


def other_words(letter):
    return "Rhino %s's - only Rhino %s can collect it" % (letter, letter)


def pickup_order(rigs, current):
    """This Rhino's own rigs first, then the other's, each in the order they
    came."""
    mine = [r for r in rigs if own(r.get("srv"), current)]
    return mine + [r for r in rigs if not own(r.get("srv"), current)]


class SecondPress:
    """Asks for a second press of the same key inside CONFIRM_S."""

    def __init__(self, seconds=CONFIRM_S):
        self.seconds = seconds
        self._what = None
        self._at = 0.0

    def again(self, what, now):
        """True when `what` was asked a moment ago (and forgets it); else
        remembers it and returns False."""
        if self._what == what and 0 <= now - self._at <= self.seconds:
            self._what, self._at = None, 0.0
            return True
        self._what, self._at = what, now
        return False
