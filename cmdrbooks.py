"""One book per commander (1.204).

Two commanders can share one PC and one journal folder. Each gets a book of
their own - finds, sessions and swept ground - picked by the CMDR name the
journal gives (Commander / LoadGame), never by anything typed.

The book written before this existed stays where it is and belongs to one
commander: whoever its sessions name most, or, when they name nobody, the
first commander the journal names. Every other commander's book is a folder
of its own under "commanders". The first time one is opened, the rows in the
first book that name that commander go into it. A zip of the first book is
made before whose book it is gets written down and before any row is moved, and a row
is written to its new book before it leaves the old one, so a stop half way
leaves a row in two places and never in none.

No window code here: edsmt.py asks folder_for() and opens the books there.
"""

import hashlib
import json
import os
import re
import shutil
import time
import zipfile

import coverage as CV
import survey as SV

INDEX_FILE = "commanders.json"
SUB = SV.COMMANDERS_FOLDER
BACKUP_SUB = "backups"
SESSIONS, DEPOSITS, LOCATIONS = "sessions.csv", "deposits.csv", "locations.csv"
SEEN = "sessions-seen.json"
BOOK_FILES = (SESSIONS, SEEN, SV.STATS_FILE, DEPOSITS, LOCATIONS)
COVERAGE = "coverage"


def _key(name):
    return str(name or "").strip().lower()


def slug(name):
    """A folder name for a commander: readable, and never two the same."""
    plain = re.sub(r"[^a-z0-9]+", "-", _key(name)).strip("-")[:40] or "cmdr"
    return "%s-%s" % (plain, hashlib.sha1(_key(name).encode("utf-8")).hexdigest()[:8])


def _load(data_dir):
    try:
        with open(os.path.join(data_dir, INDEX_FILE), "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data_dir, data):
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, INDEX_FILE)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1, sort_keys=True, ensure_ascii=False)
    os.replace(temp, path)


def owner(data_dir):
    """The commander the first book belongs to, or "" before anybody."""
    return str(_load(data_dir).get("owner") or "")


def commanders(data_dir):
    """Every commander with a book, the first book's owner first."""
    data = _load(data_dir)
    books = data.get("books")
    out = [str(data["owner"])] if data.get("owner") else []
    return out + sorted(books if isinstance(books, dict) else {})


def named_most(data_dir):
    """The commander most of the first book's sessions name, or "".

    The sessions only: a find can carry the name of whoever it was imported
    from, who may never have played on this PC."""
    counts = {}
    for row in SV._read(os.path.join(data_dir, SESSIONS), SV.SESSION_FIELDS):
        who = str(row.get("cmdr") or "").strip()
        if who:
            counts[who] = counts.get(who, 0) + 1
    return max(sorted(counts), key=lambda n: counts[n]) if counts else ""


def backup(data_dir):
    """Zip the first book as it stands into backups/. The path, or "" when
    there was nothing to keep. Raises OSError when it cannot be written."""
    found = [(os.path.join(data_dir, n), n) for n in BOOK_FILES]
    swept = os.path.join(data_dir, COVERAGE)
    if os.path.isdir(swept):
        found += [(os.path.join(swept, n), COVERAGE + "/" + n) for n in sorted(os.listdir(swept))]
    found = [(path, name) for path, name in found if os.path.isfile(path)]
    if not found:
        return ""
    folder = os.path.join(data_dir, BACKUP_SUB)
    os.makedirs(folder, exist_ok=True)
    stem = os.path.join(folder, "EDSMT-before-commanders-%s" % time.strftime("%Y%m%d-%H%M%S"))
    target, n = stem + ".zip", 1
    while os.path.exists(target):
        n += 1
        target = "%s-%d.zip" % (stem, n)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path, name in found:
            bundle.write(path, name)
    return target


def _site(row):
    return _key(row.get("system")), _key(row.get("body")), _key(row.get("location"))


def _write(path, fields, rows):
    if not SV._write(path, fields, rows):
        raise OSError("could not write %s" % path)


def _seed(data_dir, folder, name):
    """Fill a commander's new book from the rows in the first book that name
    them. Raises OSError when a file cannot be written."""
    who = _key(name)

    def split(file_name, fields):
        path = os.path.join(data_dir, file_name)
        rows = SV._read(path, fields)
        return path, rows, [r for r in rows if _key(r.get("cmdr")) == who]

    s_path, s_rows, s_mine = split(SESSIONS, SV.SESSION_FIELDS)
    d_path, d_rows, d_mine = split(DEPOSITS, SV.DEPOSIT_FIELDS)
    l_path, l_rows, l_named = split(LOCATIONS, SV.LOCATION_FIELDS)
    # A signal is wanted by everybody with a deposit in it, whoever logged it.
    mine_at = {_site(r) for r in d_mine}
    kept_at = {_site(r) for r in d_rows if _key(r.get("cmdr")) != who}
    l_mine = [r for r in l_rows if _key(r.get("cmdr")) == who or _site(r) in mine_at]
    l_kept = [r for r in l_rows if _key(r.get("cmdr")) != who or _site(r) in kept_at]
    if s_mine or d_mine or l_named:
        backup(data_dir)
    os.makedirs(folder, exist_ok=True)
    # The new book first, whole; only then is anything taken out of the old.
    for file_name, fields, rows in ((SESSIONS, SV.SESSION_FIELDS, s_mine),
                                    (DEPOSITS, SV.DEPOSIT_FIELDS, d_mine),
                                    (LOCATIONS, SV.LOCATION_FIELDS, l_mine)):
        if rows:
            _write(os.path.join(folder, file_name), fields, rows)
    # How far the journals have been booked, so nothing is booked twice.
    seen = os.path.join(data_dir, SEEN)
    if os.path.isfile(seen):
        shutil.copyfile(seen, os.path.join(folder, SEEN))
    # Swept ground names nobody: both keep it where both have been.
    old, new = CV.CoverageBook(data_dir), CV.CoverageBook(folder)
    for system, body in {(r.get("system"), r.get("body")) for r in d_mine + l_mine}:
        path = old.path_for(system, body)
        if os.path.isfile(path):
            os.makedirs(new.folder, exist_ok=True)
            shutil.copyfile(path, new.path_for(system, body))
    for path, fields, rows, kept in (
            (s_path, SV.SESSION_FIELDS, s_rows, [r for r in s_rows if _key(r.get("cmdr")) != who]),
            (d_path, SV.DEPOSIT_FIELDS, d_rows, [r for r in d_rows if _key(r.get("cmdr")) != who]),
            (l_path, SV.LOCATION_FIELDS, l_rows, l_kept)):
        if len(kept) != len(rows):
            _write(path, fields, kept)


def folder_for(data_dir, cmdr):
    """Where `cmdr`'s book lives, making it the first time. The first book's
    folder for its owner, and for nobody at all; one under commanders/ for
    everybody else. Raises OSError when a book cannot be made or backed up,
    with nothing taken out of the first one."""
    name = str(cmdr or "").strip()
    if not name:
        return data_dir
    data = _load(data_dir)
    if not data.get("owner"):
        first = named_most(data_dir) or name
        backup(data_dir)
        data["owner"] = first
        _save(data_dir, data)
    if _key(data["owner"]) == _key(name):
        return data_dir
    folder = os.path.join(data_dir, SUB, slug(name))
    books = data.get("books")
    if not isinstance(books, dict):
        books = data["books"] = {}
    if any(_key(known) == _key(name) for known in books):
        return folder
    if not any(os.path.isfile(os.path.join(folder, n)) for n in BOOK_FILES):
        _seed(data_dir, folder, name)
    books[name] = SUB + "/" + slug(name)
    _save(data_dir, data)
    return folder
