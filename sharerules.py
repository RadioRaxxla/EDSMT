"""What never leaves this PC, and the one function that takes it out.

Never sent: the Frontier ID, the credit balance, loans, a carrier's finances
and anything said in the game's chat. A sender that hands on whole values
from somewhere else passes them through strip() as it builds its payload.

Money a mining session earned is not an account figure and is not listed
here. Plain functions, no window and no network.
"""

# Compared in lower case with any "_" taken out, and whole: "credits" goes,
# "credits_per_hour" stays.
NEVER_KEYS = frozenset((
    # the Frontier ID
    "fid", "frontierid", "commanderfrontierid",
    # the balance and loans
    "credits", "balance", "creditbalance", "loan", "currentloan",
    # a carrier's finances
    "finance", "carrierfinance", "carrierbalance", "reservebalance",
    "availablebalance", "reservepercent", "taxrate", "bankbalance",
    # chat
    "sendtext", "receivetext", "squadronchat",
))
# A journal event of either kind is chat: the whole of it goes.
CHAT_EVENTS = ("sendtext", "receivetext")


def fold(name):
    return str(name).replace("_", "").lower()


def never(name):
    """Whether a key of this name is never sent."""
    return fold(name) in NEVER_KEYS


def _chat(value):
    return isinstance(value, dict) and fold(value.get("event")) in CHAT_EVENTS


# Said once to a copy from before the leaderboard's Powerplay switch.
POWERPLAY_OFF = ("Powerplay on the leaderboard is now off until you switch it on: Settings > "
                 "Sharing > Show my Powerplay rank and merits on the leaderboard.")


def powerplay_was_shared(saved, record):
    """Whether this PC was sending Powerplay standing or merits before there
    was a switch for it. `saved` is the settings file as read, `record` what
    powerplay.json holds. No mark of a send was ever kept, so this reads what
    sending went by: a file without the switch, the board not left, and a
    Power the journal had named."""
    saved = saved if isinstance(saved, dict) else {}
    me = record.get("me") if isinstance(record, dict) else None
    return bool(saved and "leaderboard_powerplay" not in saved
                and saved.get("leaderboard_optin", True)
                and isinstance(me, dict) and me.get("power"))


# The commander playing next, when a copy that had been sending is found
# before the journal has named anybody.
ANYBODY = "*"
CARRIERS_KEPT = 6


def shown(names, cmdr):
    """`names`, whose Powerplay the board may be showing, with cmdr on it."""
    names = [str(n) for n in names or () if str(n) != ANYBODY]
    cmdr = str(cmdr or "").strip()
    if cmdr and cmdr.lower() not in [n.lower() for n in names]:
        names.append(cmdr)
    return names


def to_hide(names, cmdr):
    """Whose Powerplay the board is to be asked to stop showing, now the
    switch is off."""
    out = shown(names, "")
    return shown(out, cmdr) if ANYBODY in (names or ()) else out


def hidden(names, cmdr):
    """`names` once the board has said it no longer shows cmdr's."""
    cmdr = str(cmdr or "").strip().lower()
    return [n for n in names or () if str(n) != ANYBODY and str(n).lower() != cmdr]


def own_carrier(event):
    """The ID of a carrier a journal event says is the commander's own or
    their squadron's, or "". The game writes these events for nobody else's;
    CarrierJump, written aboard any carrier, has no CarrierID."""
    if not str(event.get("event") or "").startswith("Carrier"):
        return ""
    return str(event.get("CarrierID") or "")


def keep_carriers(kept, seen):
    """The carriers kept, with any new ones, the newest last."""
    kept = [str(k) for k in kept or ()]
    return (kept + sorted(str(s) for s in seen or () if str(s) not in kept))[-CARRIERS_KEPT:]


def strip(value):
    """A copy of an outgoing dict or list without the never-sent keys, at any
    depth, and without chat events. The value handed in is not changed."""
    if isinstance(value, dict):
        if _chat(value):
            return {}
        return {key: strip(item) for key, item in value.items() if not never(key)}
    if isinstance(value, (list, tuple)):
        return [strip(item) for item in value if not _chat(item)]
    return value
