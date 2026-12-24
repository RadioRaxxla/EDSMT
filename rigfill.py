"""What each rig has given, counted from the journal (1.2).

The journal has no rig event. It writes one MiningRefined a tonne, and only
as the Rhino gathers what a rig has cut: a full rig's come in one run, about
a second apart, RIG_GIVES_T of them three times in four and RIG_HOLDS_T the
rest (1.204, counted over real sessions). A tonne refined of a rig's commodity, in the Rhino that
put the rig down, after it went down, on that body, is put against that rig.
The count is exact when only one of that Rhino's rigs is on that commodity.
When several are, the tonne goes to the rig nearest where it was refined (to
the one with the fewest when that is not known) and those counts are marked
as estimates. A rig at RIG_GIVES_T has been emptied; it takes the odd one more
within the same run, and a tonne REFILL_S or longer after its last is the start
of its next load.

Pure: no window, no files, no sound.
"""
import survey as SV

RIG_HOLDS_T = 12
RIG_GIVES_T = 11
REFILL_S = 60.0


def _fold(name):
    return SV.fold(SV.canonical(name) or name) if name else ""


def _same_rhino(rig, srv):
    return srv is None or rig.get("srv") is None or str(rig.get("srv")) == str(srv)


def count(rig):
    """The tonnes put against a rig so far."""
    try:
        return max(0, int((rig or {}).get("t") or 0))
    except (TypeError, ValueError):
        return 0


def is_full(rig):
    """True once a full rig's tonnes have come out of it."""
    return count(rig) >= RIG_GIVES_T


def _next_load(rig, when):
    """True when a tonne now would be the first of another load."""
    try:
        last = float((rig or {}).get("last") or 0)
    except (TypeError, ValueError):
        return False
    return bool(is_full(rig) and last and when and when - last >= REFILL_S)


def text(rig):
    """"8/11", or "~8/11" when the count is an estimate; "12/12" for a rig
    that gave one more."""
    gave = count(rig)
    return "%s%d/%d" % ("~" if (rig or {}).get("guess") else "", gave, max(gave, RIG_GIVES_T))


def _gathered(rig, when):
    """Note a tonne in the rig's gatherings: [first, last, tonnes] each, a
    new one after REFILL_S with nothing (for rigloads.py)."""
    if not when:
        return
    runs = rig.get("gathered")
    if not isinstance(runs, list):
        runs = rig["gathered"] = []
    if runs and when - runs[-1][1] < REFILL_S:
        runs[-1][1], runs[-1][2] = max(when, runs[-1][1]), runs[-1][2] + 1
    else:
        runs.append([when, when, 1])
        del runs[:-60]


def _away(rig, note):
    try:
        radius = float(note.get("radius_m") or 0) or 0.0
        if radius <= 0:
            return None
        return SV.surface_range_m(float(note["lat"]), float(note["lon"]),
                                  float(rig["lat"]), float(rig["lon"]), radius)
    except (KeyError, TypeError, ValueError):
        return None


def credit(rigs, note):
    """Put one refined tonne (the reader's "Refined" note: commodity, when,
    srv_id, lat, lon, radius_m, in_srv) against a rig in `rigs` - the app's
    rig records (n, lat, lon, at, commodity, srv) - adding one to its "t".
    The rig credited, or None."""
    if not isinstance(note, dict) or note.get("in_srv") is False:
        return None
    what = _fold(note.get("commodity"))
    if not what:
        return None
    when = SV._epoch(note.get("when"))
    srv = note.get("srv_id")
    picks = []
    for rig in rigs or ():
        if not isinstance(rig, dict) or _fold(rig.get("commodity")) != what:
            continue
        if not _same_rhino(rig, srv):
            continue
        try:
            put_down = float(rig.get("at") or 0)
        except (TypeError, ValueError):
            put_down = 0.0
        if when and put_down and put_down > when + 1:
            continue
        picks.append(rig)
    if not picks:
        return None
    open_ = [rig for rig in picks if count(rig) < RIG_HOLDS_T or _next_load(rig, when)]
    if not open_:
        # Over what one load can be, so not counted on it, but still gathered.
        _gathered(min(picks, key=lambda rig: _away(rig, note) or 0.0), when)
        return None
    if len(picks) > 1:
        for rig in picks:
            rig["guess"] = True

    def nearest(rig):
        away = _away(rig, note)
        return (away is None, away if away is not None else 0.0,
                is_full(rig), count(rig), rig.get("n") or 0)

    rig = min(open_, key=nearest)
    rig["t"] = 1 if _next_load(rig, when) else count(rig) + 1
    if when:
        rig["last"] = when
    _gathered(rig, when)
    if is_full(rig):
        rig["emptied"] = True       # at least once since it went down
    return rig
