"""Write requirements-lock.txt: every library a build installs, pinned to one
version with the SHA-256 of every file published for it (1.204).

    python tools/make_lock.py

Needs the network and a recent pip. It resolves once for 64-bit Windows and
once for 64-bit Linux, stops if the two would use different versions, and
writes the list. Run the tests and the audit afterwards.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "requirements-lock.txt")
PYTHON = "3.12"
# What is installed beside requirements.txt to build and check a release.
# pefile and pywin32-ctypes are what the build tool needs on Windows only.
TOOLS = ["pyinstaller>=6.0,<7", "pip-audit>=2.7,<3", "pefile", "pywin32-ctypes"]
TARGETS = {
    "windows": ["win_amd64"],
    "linux": ["manylinux_2_28_x86_64", "manylinux_2_17_x86_64", "manylinux2014_x86_64"],
}
ONLY_ON = {
    "pefile": 'sys_platform == "win32"',
    "pywin32-ctypes": 'sys_platform == "win32"',
    "python-xlib": 'sys_platform == "linux"',
    "six": 'sys_platform == "linux"',
}
HEAD = """# Every library a build installs, pinned to one version with the SHA-256 of
# every file published for it, so pip refuses anything else (1.204).
# Install with:  pip install --require-hashes -r requirements-lock.txt
# It covers Windows and Linux, Python 3.11 and newer, and the build tools.
# requirements.txt says what EDSMT asks for; this says exactly what is used.
# To renew it: python tools/make_lock.py, then run the tests and the audit.
"""


def asked_for():
    """The lines of requirements.txt, without their platform markers."""
    with open(os.path.join(REPO, "requirements.txt"), "r", encoding="utf-8") as handle:
        lines = [line.split(";")[0].strip() for line in handle]
    return [line for line in lines if line and not line.startswith("#")]


def resolve(platforms, wanted, work):
    report = os.path.join(work, platforms[0] + ".json")
    command = [sys.executable, "-m", "pip", "install", "--quiet", "--dry-run",
               "--ignore-installed", "--report", report, "--python-version", PYTHON,
               "--implementation", "cp", "--only-binary=:all:",
               "--target", os.path.join(work, platforms[0])]
    for platform in platforms:
        command += ["--platform", platform]
    subprocess.check_call(command + wanted)
    with open(report, "r", encoding="utf-8") as handle:
        rows = json.load(handle)["install"]
    return {re.sub(r"[-_.]+", "-", row["metadata"]["name"]).lower(): row["metadata"]["version"]
            for row in rows}


def checksums(name, version):
    url = "https://pypi.org/pypi/%s/%s/json" % (name, version)
    with urllib.request.urlopen(url, timeout=60) as reply:
        files = json.load(reply)["urls"]
    return sorted({item["digests"]["sha256"] for item in files})


def main():
    wanted = asked_for() + TOOLS
    with tempfile.TemporaryDirectory() as work:
        found = {label: resolve(tags, wanted, work) for label, tags in TARGETS.items()}
    pins = {}
    for label, rows in found.items():
        for name, version in rows.items():
            if name == "pip":
                continue            # the installer itself is not installed by the list
            if pins.setdefault(name, version) != version:
                sys.exit("Windows and Linux would use different versions of %s: %s and %s. "
                         "Narrow its bounds and run again." % (name, pins[name], version))
    out = [HEAD]
    for name in sorted(pins):
        hashes = checksums(name, pins[name])
        if not hashes:
            sys.exit("No files are published for %s %s." % (name, pins[name]))
        mark = " ; " + ONLY_ON[name] if name in ONLY_ON else ""
        out.append("%s==%s%s \\" % (name, pins[name], mark))
        out.append(" \\\n".join("    --hash=sha256:" + item for item in hashes))
    with open(OUT, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(out) + "\n")
    print("Wrote %s: %d libraries." % (OUT, len(pins)))


if __name__ == "__main__":
    main()
