"""1.204: every library a build installs is pinned to one version with its
checksums, and the build refuses anything else.

    python tests/test_1204_hashlock.py
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    try:
        with io.open(os.path.join(REPO, *parts), "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def numbers(text):
    return tuple(int(n) for n in re.findall(r"\d+", text))[:3]


lock = read("requirements-lock.txt")
joined = lock.replace("\\\n", " ")
entries = {}
for line in joined.splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    found = re.match(r"^([A-Za-z0-9_.-]+)==([^\s;]+)", line)
    check("pinned to one version: %s" % line.split()[0], bool(found), line[:60])
    if found:
        entries[norm(found.group(1))] = (found.group(2), line)
check("the lock lists the libraries", len(entries) > 5, len(entries))
for name, (version, line) in sorted(entries.items()):
    if not re.search(r"--hash=sha256:[0-9a-f]{64}", line):
        check("a checksum for %s" % name, False, line[:60])
check("every entry has its checksums", bool(entries) and all("--hash=sha256:" in v[1] for v in entries.values()))

for line in read("requirements.txt").splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    spec = line.split(";")[0].strip()
    name = norm(re.split(r"[<>=]", spec)[0])
    low = re.search(r">=([\d.]+)", spec).group(1)
    high = re.search(r"<([\d.]+)", spec).group(1)
    pinned = entries.get(name, ("0", ""))[0]
    check("%s is locked inside what requirements.txt allows" % name,
          numbers(low) <= numbers(pinned) and numbers(pinned) < numbers(high), pinned)
for name in ("pyinstaller", "pip-audit", "pefile", "pywin32-ctypes"):
    check("the build tool %s is locked too" % name, name in entries)

install = "--require-hashes -r requirements-lock.txt"
audit = "-r requirements-lock.txt --require-hashes --disable-pip"
bat = read("BUILD.bat")
check("BUILD.bat installs from the lock, checksums required", install in bat)
check("and audits the lock", audit in bat)
check("and installs nothing unpinned", not re.search(r'pip install (?!--require-hashes)', bat))
check("the lock is made for Python 3.11 and newer, and BUILD.bat says so",
      "(3,11)" in bat and "3.11 or newer" in bat)
yml = read(".github", "workflows", "build.yml")
check("GitHub's two builds install from the lock", yml.count(install) == 2, yml.count(install))
check("and audit it", yml.count(audit) == 2, yml.count(audit))
check("and install nothing unpinned", not re.search(r"pip install (?!--require-hashes)", yml))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
