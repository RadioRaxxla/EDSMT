"""1.204: the data files as a documented interface.

Asked for: the files EDSMT keeps on the PC written up so another tool can
read them. docs/LOCAL-DATA.md now lists every column of deposits.csv,
locations.csv and sessions.csv, says how they change, and that they are to
be read, not written. This holds the document to the code: a column added
to a file without a line in the document fails here.

    python tests/test_1204_datafiles.py
"""
import csv
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-datafiles-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import survey as SV        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


doc = open(os.path.join(REPO, "docs", "LOCAL-DATA.md"), encoding="utf-8").read()
part = doc.split("## The files in the data folder", 1)
check("the document has a part for the files", len(part) == 2)
files = part[1] if len(part) == 2 else ""


def section(name):
    found = re.search(r"### %s\n(.*?)(?=\n### |\nThe other files|\Z)" % re.escape(name), files, re.S)
    return found.group(1) if found else ""


def columns(text):
    """The columns a table names, in order."""
    out = []
    for line in text.splitlines():
        if line.startswith("| `"):
            out += re.findall(r"`([a-z_]+)`", line.split("|")[1])
    return out


print("== every column of every file, in the file's own order ==")
for name, fields in (("deposits.csv", SV.DEPOSIT_FIELDS), ("locations.csv", SV.LOCATION_FIELDS),
                     ("sessions.csv", SV.SESSION_FIELDS)):
    named = columns(section(name))
    check("%s: every column is written up" % name, not [f for f in fields if f not in named],
          [f for f in fields if f not in named])
    check("%s: and nothing is written up that is not a column" % name,
          not [f for f in named if f not in fields], [f for f in named if f not in fields])
    check("%s: in the order the file has them" % name, named == list(fields), named[:6])

print("== what the files really are is what the document says ==")
os.makedirs(os.path.join(TMP, "data"), exist_ok=True)
survey = SV.Survey(os.path.join(TMP, "data"))
SV._write(survey.deposits_path, SV.DEPOSIT_FIELDS,
          [dict({k: "" for k in SV.DEPOSIT_FIELDS}, id="1", commodity="Platinum", system="Made Up 1")])
with open(survey.deposits_path, "rb") as handle:
    raw = handle.read()
check("UTF-8, with a header row of the column names", raw.decode("utf-8").splitlines()[0].lstrip("\ufeff").split(",")
      == list(SV.DEPOSIT_FIELDS), raw[:80])
with open(survey.deposits_path, encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.DictReader(handle))
check("one row a find, read by name", len(rows) == 1 and rows[0]["commodity"] == "Platinum")
check("the three files are where the document says: deposits, locations and sessions",
      os.path.basename(survey.deposits_path) == "deposits.csv"
      and os.path.basename(survey.locations_path) == "locations.csv"
      and os.path.basename(SV.Earnings(os.path.join(TMP, "data")).path) == "sessions.csv")
check("the document says so: CSV, UTF-8, a header row, times in UTC",
      all(w in files for w in ("CSV", "UTF-8", "header row", "UTC")))
check("that they are to be read, not written, while EDSMT runs", "read-only" in files.lower())
check("how they change: never renamed, new columns at the end, read by name",
      "never" in files and "at the end" in files and "header's names" in files)
check("that, unlike the page's data, they hold positions",
      "`lat`" in files and "positions" in files)
check("and where the folder is", "%LOCALAPPDATA%" in files)
check("the working files are named as not to be depended on", "nothing should depend on it" in files)
# The words are built from parts so that this file does not name them either.
_PRIVATE = "|".join(("EDSMT" + "-Private", "RUN" + "BOOK", "DEV" + "LOG", "BACK" + "LOG", "the " + "owner"))
check("and it names nothing private", not re.search(_PRIVATE, doc))
guide = open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
check("the guide's part on where your finds live points to it",
      "LOCAL-DATA.md" in guide.split("## Where your finds live", 1)[1][:2500])

print("\nFAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
