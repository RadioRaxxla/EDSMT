"""1.202: no check writes into the commander's real folders.

On Windows the start backup goes to a fixed folder, C:\\EDTools\\Backup\\
RadioRaxxla\\EDSMT, and the support bundle goes to the real Documents folder.
run_all.py redirected the data folders but not these two, so a build on the
PC filled the real backup folder with test backups (it keeps 30, so real ones
were pushed out) and wrote a bundle into the real Documents. Both now follow
an environment variable when it is set, and run_all.py sets them.

    python3.12 tests/test_1202_realfolders.py
"""
import faulthandler
import io
import os
import sys
import tempfile
import zipfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-real1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["USERPROFILE"] = TMP
os.environ.pop("EDSMT_BACKUP_DIR", None)
os.environ.pop("EDSMT_DOCUMENTS_DIR", None)

import startbackup as SBK    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


def tree(root):
    found = []
    for base, _dirs, names in os.walk(root):
        found.extend(os.path.join(base, n) for n in names)
    return sorted(found)


print("== the backup folder ==")
default = (os.path.join("C:\\", "EDTools", "Backup", "RadioRaxxla", "EDSMT") if os.name == "nt"
           else os.path.join(os.path.expanduser("~"), "EDTools", "Backup", "RadioRaxxla", "EDSMT"))
check("without the variable it is the documented folder",
      SBK.Place().folder() == default, SBK.Place().folder())
os.environ["EDSMT_BACKUP_DIR"] = ""
check("an empty variable is the same as none", SBK.Place().folder() == default)
mine = os.path.join(TMP, "mybackups")
os.environ["EDSMT_BACKUP_DIR"] = mine
check("with the variable it is that folder", SBK.Place().folder() == mine, SBK.Place().folder())

print("== a start backup lands there and nowhere else ==")
data = os.path.join(TMP, "data")
os.makedirs(data)
with open(os.path.join(data, "deposits.json"), "w", encoding="utf-8") as fh:
    fh.write("[]")
before = set(tree(TMP))
# On a PC that has the real folder, what is in it must not change.
default_before = sorted(os.listdir(default)) if os.path.isdir(default) else None
path, wrote, problem = SBK.run(data, {"cmdr_name": "Test"})
check("it made a backup without a problem", bool(path) and problem == "", (path, problem))
check("the zip is inside the variable's folder",
      os.path.dirname(path) == mine and os.path.isfile(path) and zipfile.is_zipfile(path), path)
new = set(tree(TMP)) - before
check("it is the only new file anywhere in the home folder",
      new == {path}, sorted(new))
check("nothing was written into the default folder, and it was not made",
      (sorted(os.listdir(default)) if os.path.isdir(default) else None) == default_before, default)

print("== Documents ==")
src = read("edsmt.py")
check("documents_dir reads EDSMT_DOCUMENTS_DIR first",
      src.index('os.environ.get("EDSMT_DOCUMENTS_DIR"') < src.index("def documents_dir")
      + src[src.index("def documents_dir"):].index("if os.name"),)
import edsmt as A    # noqa: E402
os.environ.pop("EDSMT_DOCUMENTS_DIR", None)
check("without the variable it is Documents under the home folder, as before",
      A.documents_dir() == os.path.join(os.path.expanduser("~"), "Documents")
      or os.name == "nt", A.documents_dir())
os.environ["EDSMT_DOCUMENTS_DIR"] = ""
check("an empty variable is the same as none",
      A.documents_dir() == os.path.join(os.path.expanduser("~"), "Documents")
      or os.name == "nt", A.documents_dir())
docs = os.path.join(TMP, "mydocs")
os.environ["EDSMT_DOCUMENTS_DIR"] = docs
check("with the variable it is that folder", A.documents_dir() == docs, A.documents_dir())

print("== run_all.py sets both ==")
runner = read("tests", "run_all.py")
check("run_all.py sets EDSMT_BACKUP_DIR", 'os.environ["EDSMT_BACKUP_DIR"]' in runner)
check("run_all.py sets EDSMT_DOCUMENTS_DIR", 'os.environ["EDSMT_DOCUMENTS_DIR"]' in runner)
check("both sit inside the temporary folder the data folders use",
      runner.count("os.path.dirname(os.environ[\"LOCALAPPDATA\"])") >= 2)
check("run_all.py lists this check", "test_1202_realfolders.py" in runner)

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
