"""A tonnes table from the commander's own worked-out deposits (1.204).

What deposits of each Amount and Density gave, counted from the records each
time it is asked for. Each working out already files its tonnes (the
`cycles` column); `cycle_reads` keeps beside it what had been read of the
deposit, "2026-11-01=40|High|Medium|4" being tonnes, the Amount it was found
at, its Density and its rigs. A working out from before that column takes
its Amount from the dated lines in the deposit's notes, and says "not read"
when they do not have one.

Pure: no window, no files.
"""
import re

import survey as SV

HEADERS = ("Amount", "Density", "Rigs", "Worked out", "Least", "Typical", "Most")
NOT_READ = "not read"

_CHANGE = re.compile(r"^Amount (.+?) \(was (.+?)\) \d\d/\d\d/\d{4}")
_GAVE = re.compile(r"^Mined out after (\d+)t\b")


def _level(word):
    """A tier that says how much was there; "" for Depleted and anything else."""
    for tier in SV.AMOUNT_TIERS:
        if SV.fold(tier) == SV.fold(word) and not SV.is_depleted(tier):
            return tier
    return ""


def _found_at(lines, now=""):
    """The first Amount read among these note lines, else `now`."""
    for line in lines:
        match = _CHANGE.match(line)
        if match:
            level = _level(match.group(2)) or _level(match.group(1))
            if level:
                return level
    return _level(now)


def _stretches(notes):
    """(the note lines since the one before, the line that ends them) for each
    time the deposit was marked mined or grown back, then the open stretch
    with "" for its end."""
    out, lines = [], []
    for line in str(notes or "").splitlines():
        line = line.strip()
        if line.startswith(("Mined ", "Regrown")):
            out.append((lines, line))
            lines = []
        else:
            lines.append(line)
    out.append((lines, ""))
    return out


def _parts(text):
    return [part.strip() for part in str(text or "").split(";") if part.strip()]


def add_read(deposit, cycles):
    """The `cycle_reads` to save with `cycles`, whose last entry is the
    working out being filed now. `deposit` is the row as it was before."""
    newest = _parts(cycles)[-1]
    found = _found_at(_stretches(deposit.get("notes"))[-1][0], deposit.get("amount"))
    entry = "%s|%s|%s|%s" % (newest, found, deposit.get("density") or "",
                             deposit.get("rigs") or "")
    return ";".join(_parts(deposit.get("cycle_reads")) + [entry])


def worked(deposit):
    """(tonnes, Amount found at, Density, rigs) for each working out."""
    reads = {}
    for part in _parts(deposit.get("cycle_reads")):
        fields = part.split("|")
        if len(fields) == 4:
            reads.setdefault(fields[0], []).append(fields[1:])
    # Older workings out: the Amount from the notes, newest matched first.
    told = {}
    for lines, end in _stretches(deposit.get("notes")):
        match = _GAVE.match(end)
        if match:
            told.setdefault(int(match.group(1)), []).append(_found_at(lines))
    out = []
    for part in reversed(_parts(deposit.get("cycles"))):
        try:
            tonnes = int(part.rpartition("=")[2])
        except ValueError:
            continue
        if tonnes <= 0:
            continue
        noted = told[tonnes].pop() if told.get(tonnes) else ""
        kept = reads[part].pop() if reads.get(part) else \
            [noted, deposit.get("density") or "", deposit.get("rigs") or ""]
        out.append((tonnes, kept[0], kept[1], kept[2]))
    # Marked Depleted by hand, with its tonnes never filed as a working out.
    if not out and SV.is_depleted(deposit.get("amount")):
        own = SV.own_tonnes(deposit)[0]
        if own > 0:
            out.append((own, _found_at(_stretches(deposit.get("notes"))[0][0]),
                        deposit.get("density") or "", deposit.get("rigs") or ""))
    return out[::-1]


def _rigs(value):
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return 0
    return max(0, number)


def _typical(values):
    middle = len(values) // 2
    if len(values) % 2:
        return values[middle]
    return (values[middle - 1] + values[middle] + 1) // 2


def table(deposits):
    """One line for each Amount and Density something was worked out at,
    richest first, the unread ones last."""
    groups = {}
    for row in deposits or []:
        for tonnes, amount, density, rigs in worked(row):
            key = (_level(amount), str(density or "").strip().capitalize())
            group = groups.setdefault(key, ([], []))
            group[0].append(tonnes)
            if _rigs(rigs):
                group[1].append(_rigs(rigs))

    def order(key):
        return (-SV.amount_rank(key[0]), -SV.density_rank(key[1]), key)

    out = []
    for key in sorted(groups, key=order):
        tonnes, rigs = sorted(groups[key][0]), groups[key][1]
        span = "" if not rigs else str(min(rigs)) if min(rigs) == max(rigs) \
            else "%d-%d" % (min(rigs), max(rigs))
        out.append({"amount": key[0], "density": key[1], "rigs": span,
                    "times": len(tonnes), "low": tonnes[0],
                    "typical": _typical(tonnes), "high": tonnes[-1]})
    return out


def cells(row):
    """A line of table() as (text, tone, what it sorts by), in HEADERS order."""
    return [(row["amount"] or NOT_READ, None, SV.amount_rank(row["amount"])),
            (row["density"] or NOT_READ, None, SV.density_rank(row["density"])),
            (row["rigs"] or "-", None, _rigs(row["rigs"].split("-")[0])),
            (str(row["times"]), None, row["times"]),
            ("%dt" % row["low"], None, row["low"]),
            ("%dt" % row["typical"], None, row["typical"]),
            ("%dt" % row["high"], None, row["high"])]
