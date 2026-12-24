"""1.204: no voice recordings in the public tree, once they are withdrawn.

The recordings are in two folders: voice/ (one folder for each voice) and
sounds/ (the two spoken rig warnings). While they still belong to the tree
this check says it is skipped and passes. Set EDSMT_RECORDINGS_WITHDRAWN=1
and it fails on any recording left in the tree.

    python tests/test_1204_norecordings.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
TMP = tempfile.mkdtemp(prefix="edsmt-norecordings-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")

SWITCH = "EDSMT_RECORDINGS_WITHDRAWN"
FOLDERS = ("voice", "sounds")
# Recorded sound as it can ship: plain audio, or sealed in a voice pack.
SOUND = (".wav", ".mp3", ".ogg", ".oga", ".opus", ".flac", ".m4a", ".aac", ".wma", ".rrv")
# Not part of the tree when there is no git to ask: build output, local
# environments and a commander's own data (where a downloaded pack lands).
NOT_TREE = (".git", ".venv", ".venv-build", "venv", "env", "dist", "upload", "work", "data")

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def tree_files(root):
    """The files of the tree at `root`: what git tracks, or every file in a
    copy with no repository of its own."""
    if os.path.exists(os.path.join(root, ".git")):
        try:
            out = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, check=True)
            return [p for p in out.stdout.decode("utf-8").split("\0")
                    if p and os.path.isfile(os.path.join(root, p))]
        except (OSError, subprocess.CalledProcessError):
            pass
    found = []
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = [s for s in subfolders if s not in NOT_TREE]
        found += [os.path.relpath(os.path.join(folder, n), root).replace(os.sep, "/") for n in names]
    return found


def recordings(files):
    """Every sound file, in the two folders or anywhere else."""
    return sorted(p for p in files if p.lower().endswith(SOUND))


print("== the search finds what it should ==")
made = os.path.join(TMP, "tree")
for path in ("voice/celestia/arrived.wav", "voice/on_air/srv/online.RRV", "sounds/rig-warning.wav",
             "docs/extra.mp3", "voice/README.txt", "data/packs/own.wav"):
    full = os.path.join(made, *path.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as handle:
        handle.write(b"x")
got = recordings(tree_files(made))
check("recordings in either folder and elsewhere, not text or a commander's own data",
      got == ["docs/extra.mp3", "sounds/rig-warning.wav", "voice/celestia/arrived.wav",
              "voice/on_air/srv/online.RRV"], got)

print("== the public tree ==")
if os.environ.get(SWITCH) != "1":
    print("  SKIPPED  the recordings are not withdrawn yet (set %s=1 to check)" % SWITCH)
else:
    left = recordings(tree_files(REPO))
    for name in FOLDERS:
        inside = [p for p in left if p.startswith(name + "/")]
        check("no voice recording in %s/" % name, not inside,
              "%d left, first %s" % (len(inside), inside[:3]))
    other = [p for p in left if not p.startswith(tuple(n + "/" for n in FOLDERS))]
    check("nor anywhere else in the tree", not other, other[:5])

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
