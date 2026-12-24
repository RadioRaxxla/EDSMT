"""1.204: the journal folder on another PC's share, with made-up folders.

    python tests/test_1204_netshare.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.environ.setdefault("LOCALAPPDATA", tempfile.gettempdir())

import journal as JN  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


root = tempfile.mkdtemp(prefix="edsmt-netshare-")
home = os.path.join(root, "home")
local = os.path.join(home, "Saved Games", JN.ED_SUBPATH)
share = os.path.join(root, "gamepc", "Saved Games", JN.ED_SUBPATH)
for folder in (local, share):
    os.makedirs(folder)
with open(os.path.join(share, "Journal.2026-12-15T181552.01.log"), "w", encoding="utf-8") as handle:
    handle.write("{}\n")

find = lambda text: JN.find_journal_dir(text, home=home, platform="nt")  # noqa: E731
check("the share's folder is used when it is typed", find(share) == share, find(share))
check("quote marks from Copy as path are ignored", find('"%s"' % share) == share, find('"%s"' % share))
check("spaces round it are ignored", find("  %s  " % share) == share)
check("a share that is off falls back to this PC, not a crash",
      find(os.path.join(root, "gone")) == local)
check("the share's newest journal is read", len(JN._sorted_journals(share)) == 1)
check("a missing share has no journals and no error", JN._sorted_journals(os.path.join(root, "gone")) == []
      and JN.newest_journal(os.path.join(root, "gone")) == 0.0)
check("nothing typed is nothing", JN.clean_folder(None) == "" and JN.clean_folder('""') == "")
watcher = JN.JournalWatcher(None)
check("the reader can be pointed at the share", watcher.set_directory('"%s"' % share) and watcher.directory == share,
      watcher.directory)
with open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8") as handle:
    guide = handle.read()
check("the guide says how to use a share", "Saved Games" in guide and "share" in guide.lower() and "read-only" in guide)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
