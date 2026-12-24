"""Buttons for a Stream Deck, or anything else that can open an address (1.204).

Each EDSMT action gets an address on this PC:

    http://127.0.0.1:8765/do/deposit?key=...

Opening it does what that action's key does in EDSMT - mark a deposit, a rig
down, the overlay on or off. On a Stream Deck that is the Website action
with "GET request in background" ticked, one button an address.

Nothing is sent to the game and no key is pressed: the address is answered
by EDSMT itself, on 127.0.0.1 only, and only while the switch in Settings is
on. The key in the address is made on this PC when the switch is first
turned on, so a web page that guesses the address still cannot press a
button.

Plain logic: no window and no network.
"""

import hmac
import secrets

PREFIX = "/do/"
RIGS = 6

# What a button can do, in the order they are listed, and what it is called.
# The names are the ones the keys use.
ACTIONS = ((("location", "Log location"), ("border", "Set border"),
            ("deposit", "Mark deposit"), ("update", "Update deposit"),
            ("seen", "Note the scanned commodity as seen"),
            ("rigs", "Rigs down"), ("allup", "All rigs up"))
           + tuple(("rig%d" % n, "Rig %d down" % n) for n in range(1, RIGS + 1))
           + tuple(("rig%dup" % n, "Rig %d up" % n) for n in range(1, RIGS + 1))
           + (("trace", "Rig planner"), ("pin_skip", "Rig planner: skip this pin"),
              ("centre", "Move the centre here"), ("zoom", "Scope zoom"),
              ("overlay", "Overlay on / off"), ("lock", "Lock / unlock the overlay"),
              ("sites", "My sites"), ("stop_guiding", "Stop guiding"),
              ("worked_out", "Report this signal as worked out"),
              ("deposit_out", "The deposit under me is worked out"),
              ("wp_next", "Survey waypoint: next"), ("wp_back", "Survey waypoint: back"),
              ("twitch_prediction", "Twitch: start or settle a prediction"),
              ("twitch_poll", "Twitch: start or end a poll")))

NAMES = dict(ACTIONS)
# Presses waiting for the app; more than this at once is a stuck button.
QUEUE_MAX = 20


def new_key():
    """A key for the addresses, made on this PC."""
    return secrets.token_urlsafe(12)


def url(port, action, key):
    """The address of one button."""
    return "http://127.0.0.1:%d%s%s?key=%s" % (int(port), PREFIX, action, key)


def parse(path, query, key):
    """The action an address asks for, or None: a path that is not a
    button's, an action EDSMT does not have, no key set, or the wrong key."""
    path, key = str(path or ""), str(key or "")
    if not key or not path.startswith(PREFIX):
        return None
    action = path[len(PREFIX):]
    if action not in NAMES:
        return None
    given = ""
    for part in str(query or "").split("&"):
        name, _sep, value = part.partition("=")
        if name == "key":
            given = value
    if not hmac.compare_digest(given.encode("utf-8"), key.encode("utf-8")):
        return None
    return action


def sheet(port, key):
    """Every button and its address, a line each, for the clipboard."""
    return "\n".join("%s: %s" % (label, url(port, action, key))
                     for action, label in ACTIONS)
