"""Help fix EDSMT: a support bundle after each session (1.202).

The rules only, with no window and no network in them; edsmt.py wires them.

A commander who switches "Help fix EDSMT" on has the app make the support
bundle (supportbundle.py) when a Rhino session ends and send it to the Radio
Raxxla team. This module says when one is due (once for a session, and at
most once in ten minutes), which of the zips this switch has made are
removed (all but the newest five; a zip made by the "Make a support bundle"
button is never touched), what the switch does to trace mode, and the words
the Settings page uses to say what is sent.
"""

import os

import supportbundle as SB

SWITCH = "tester_bundles"
# What the switch remembers in the settings file.
TRACE_BEFORE = "tester_bundles_trace_before"   # trace mode as it was, or None
LAST_AT = "tester_bundle_at"                   # when the last was started
LAST_SESSION = "tester_bundle_session"         # for which session
TRACE = "trace_files"

PREFIX = "EDSMT-session-support"               # the name of a zip made by the switch
MAX_BYTES = 8 * 1024 * 1024                    # what the team's server takes
GAP_S = 600.0                                  # ten minutes between two
KEEP = 5                                       # zips kept that this switch made

SENT = "Sent to the Radio Raxxla team after each Rhino session: "
SWITCH_OFF_WORDS = "Turn it off at any time and nothing more is sent."


def session_id(row):
    """The id of a closed Rhino session row, or "" for anything else."""
    if not isinstance(row, dict) or row.get("kind") != "rhino":
        return ""
    return str(row.get("id") or row.get("started") or "").strip()


def due(settings, sid, now, force=False):
    """Whether a bundle is to be made for this session at `now` (seconds).

    Never when the switch is off, never twice for one session, never within
    ten minutes of the last. `force` is the "Send one now" button: it still
    answers to nothing but the commander."""
    if force:
        return True
    settings = settings or {}
    if not settings.get(SWITCH) or not sid:
        return False
    if str(settings.get(LAST_SESSION) or "") == sid:
        return False
    try:
        last = float(settings.get(LAST_AT) or 0)
    except (TypeError, ValueError):
        last = 0.0
    # A clock set back counts as inside the gap, not outside it.
    return not (last and now - last < GAP_S)


def mark(settings, sid, now):
    """Note that one was started for this session, before it is made, so a
    failure is never tried again."""
    settings[LAST_SESSION] = sid
    settings[LAST_AT] = float(now)


def switch_changed(on, trace_now, before):
    """(trace mode, what to remember) after the switch is turned on or off.

    On: trace mode is on, and what it was is remembered the first time.
    Off: trace mode goes back to what it was, if it was remembered; a switch
    that never turned it on leaves it as the commander has it."""
    if on:
        return True, (bool(trace_now) if before is None else bool(before))
    if before is None:
        return bool(trace_now), None
    return bool(before), None


def zips_made_here(names):
    return sorted(n for n in names
                  if n.startswith(PREFIX + "-") and n.lower().endswith(".zip"))


def old_zips(names, keep=KEEP):
    """Of the file names in a folder, the ones this switch made that are not
    among the newest `keep` (the time is in the name). Others are never in it."""
    mine = zips_made_here(names)
    return mine[:max(0, len(mine) - keep)]


def prune(folder, keep=KEEP):
    """Remove the old zips this switch made from `folder`; the ones removed."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    gone = []
    for name in old_zips(names, keep):
        try:
            os.remove(os.path.join(folder, name))
            gone.append(name)
        except OSError:
            pass
    return gone


def too_big(size):
    return int(size) > MAX_BYTES


def words_sent():
    """What is sent, in plain words, from supportbundle.py's own list."""
    return "; ".join(SB.MEMBER_WORDS[name] for name in SB.MEMBER_NAMES)


def words_never():
    return ", ".join(SB.NEVER_WORDS)


def explanation():
    """The text under the switch."""
    return ("%s%s. Never sent: %s. Turning it on also turns trace mode on, so "
            "the bundle holds what the game wrote while you mined; turning it "
            "off puts trace mode back as you had it. %s"
            % (SENT, words_sent(), words_never(), SWITCH_OFF_WORDS))


def sent_line():
    return "Support bundle sent. Thank you."


def kept_line(folder):
    return ("The support bundle could not be sent; it is kept in %s to send by hand."
            % folder)


def big_line(folder):
    return ("The support bundle is over 8 MB so it was not sent; it is kept in %s "
            "to send by hand." % folder)
