"""Sessions the app missed, recovered from the older journals (1.204).

A Rhino session is only booked while EDSMT is running. A commander who mined
before installing it, or with it shut, has those sessions in the game's older
journals. Once, in the background, each older journal is read through the
same reader and the same books the live app uses, into a scratch copy; any
session found there that does not overlap one already booked is added to the
real books. Nothing already booked is ever changed.

recover() does the reading and touches no real books, so it can run on a
thread; merge() puts the rows into the books and belongs to the window's
thread. Neither raises.
"""

import os
import re
import shutil
import tempfile

import catchup as CU
import journal as JN
import survey as SV

MARK_FILE = "sessions-recovered.json"
OVERLAP_S = 60                    # a session this close to a booked one is that one
_WORTH = re.compile(rb'"event":\s*"(MiningRefined|MarketSell)"')
MAX_STEPS = 100000                # polls of one file, as a stop for a stuck reader


def done(folder):
    """True once the older journals have been read for sessions."""
    return os.path.exists(os.path.join(folder, MARK_FILE))


def mark(folder):
    try:
        with open(os.path.join(folder, MARK_FILE), "w", encoding="utf-8") as handle:
            handle.write('{"recovered": true}\n')
        return True
    except OSError:
        return False


def _notes_of(path, scratch):
    """Every note the reader makes from one journal file."""
    one = os.path.join(scratch, "one")
    shutil.rmtree(one, ignore_errors=True)
    os.makedirs(one)
    try:
        shutil.copyfile(path, os.path.join(one, os.path.basename(path)))
    except OSError:
        return []
    reader = JN.JournalWatcher(one)
    reader.no_log = True
    notes = []
    last = None
    for _ in range(MAX_STEPS):
        reader.poll()
        notes.extend(reader.drain_runs())
        here = (reader._journal, reader._pos)
        if here == last:
            break
        last = here
    reader.close()
    return notes


def recover(folder, stop=None):
    """The Rhino sessions every older journal in `folder` describes, as rows:
    closed, with tonnes. Newest journal included - merge() drops what is
    already booked. [] when there is nothing."""
    try:
        paths = JN._sorted_journals(folder)
    except Exception:
        return []
    scratch = tempfile.mkdtemp(prefix="edsmt-recover-")
    try:
        books = SV.Earnings(scratch)
        for path in paths:
            if stop is not None and stop.is_set():
                break
            try:
                if not CU.contains(path, _WORTH):
                    continue
                for note in _notes_of(path, scratch):
                    books.observe(note)
            except Exception:
                continue
        row = books.current
        if row is not None:
            books._close(row, row.get("ended") or row.get("started"), by="recovered")
        return [dict(r) for r in books.sessions
                if r.get("kind") == SV.RHINO and not books.sale_only(r)
                and sum(SV.unpack_counts(r.get("mined")).values()) > 0]
    except Exception:
        return []
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _span(row):
    start = SV._epoch(row.get("started"))
    return start, max(start, SV._epoch(row.get("ended")))


def merge(books, rows):
    """Add the recovered rows that overlap no booked session. How many."""
    added = 0
    try:
        booked = [_span(r) for r in books.sessions]
        for row in sorted(rows, key=lambda r: SV._epoch(r.get("started"))):
            start, end = _span(row)
            if not start:
                continue
            if any(start <= b_end + OVERLAP_S and b_start <= end + OVERLAP_S
                   for b_start, b_end in booked if b_start):
                continue
            row = dict(row, id=SV.new_id())
            note = "Recovered from an older journal."
            row["notes"] = (str(row.get("notes") or "") + "\n" + note).strip()
            books.sessions.append(row)
            booked.append((start, end))
            added += 1
        if added:
            books.save()
    except Exception:
        return added
    return added
