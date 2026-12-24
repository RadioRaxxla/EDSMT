"""A reminder that a rig probably needs recharging (1.204).

A rig that went down charged fills its 12 chunks in about six minutes, one
that was low on charge in about eight. The journal says when each rig went
down, so the time since then is all this needs: no screen is read. Once a
rig has been down for the minutes set, it is "probably" ready to recharge,
said once, and never again for that rig. A rig the journal count has
already shown as emptied was told about then and is not told twice.

Pure: no window, no files, no sound.
"""
import rigfill as RF

DEFAULT_MINUTES = 6
MIN_MINUTES = 3
MAX_MINUTES = 15
# A rig this long past its time was put down in an earlier sitting, or has
# been left: a reminder about it now would only be noise.
STALE_S = 20 * 60


def minutes(value):
    """The minutes to wait, from whatever was saved: a whole number from
    MIN_MINUTES to MAX_MINUTES, else the usual."""
    try:
        got = int(float(str(value).strip().lower().rstrip("m").strip()))
    except (TypeError, ValueError):
        return DEFAULT_MINUTES
    return got if MIN_MINUTES <= got <= MAX_MINUTES else DEFAULT_MINUTES


def key(rig):
    """What tells one rig from another across a session: the Rhino, the
    rig's number and when it went down."""
    rig = rig or {}
    return (str(rig.get("srv")), rig.get("n"), rig.get("at"))


def down_minutes(rig, now):
    """Whole minutes since a rig went down, or None when that is not known."""
    try:
        went = float((rig or {}).get("at") or 0)
    except (TypeError, ValueError):
        return None
    return int((now - went) // 60) if 0 < went <= now else None


def down_text(count):
    """"6 min", "1 h 05" from an hour on, "" for None."""
    if count is None:
        return ""
    count = int(count)
    return "%d min" % count if count < 60 else "%d h %02d" % divmod(count, 60)


def due(rigs, now, wait=DEFAULT_MINUTES, told=()):
    """The rigs down for `wait` minutes or more that have not been told
    about and that the journal count does not already show emptied, oldest
    first. `told` is the set of keys already said."""
    seconds = minutes(wait) * 60.0
    out = []
    for rig in rigs or ():
        try:
            went = float(rig.get("at") or 0)
        except (AttributeError, TypeError, ValueError):
            continue
        if went <= 0 or not seconds <= now - went <= seconds + STALE_S:
            continue
        if key(rig) in told or RF.is_full(rig) or rig.get("emptied"):
            continue
        out.append(rig)
    out.sort(key=lambda r: float(r.get("at") or 0))
    return out


def words(labels):
    """The reminder for the rigs named, worded as an estimate."""
    labels = [str(x) for x in labels if str(x)]
    if not labels:
        return ""
    if len(labels) == 1:
        return "Rig %s probably needs recharging." % labels[0]
    return "Rigs %s probably need recharging." % " and ".join(
        [", ".join(labels[:-1]), labels[-1]])
