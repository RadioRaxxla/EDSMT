"""1.204: every build checks its libraries for known vulnerabilities before
anything is compiled, on this machine and on GitHub, and every library has
an upper bound."""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

fails = 0


def check(name, ok, extra=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  " + repr(extra)) if (extra and not ok) else ""))
    if not ok:
        fails += 1


def read(*parts):
    with io.open(os.path.join(REPO, *parts), "r", encoding="utf-8") as handle:
        return handle.read()


bat = read("BUILD.bat")
audit = bat.find("-m pip_audit -r requirements-lock.txt")
check("BUILD.bat runs the check", audit > 0)
check("before the tests and before anything is compiled",
      0 < audit < bat.find("tests\\run_all.py") < bat.find("5. Compile"))
check("and stops the build when it fails", "goto FAIL" in bat[audit:audit + 400])

yml = read(".github", "workflows", "build.yml")
jobs = yml.count("pip install --require-hashes -r requirements-lock.txt")
check("GitHub's build runs it in every job that installs the libraries",
      jobs >= 2 and yml.count("pip-audit -r requirements-lock.txt") == jobs, (jobs, yml.count("pip-audit -r")))
for at in [m.start() for m in re.finditer(r"pip-audit -r requirements-lock\.txt", yml)]:
    following = yml[at:]
    check("there too it comes before the tests", 0 < following.find("tests/run_all.py") < following.find("pyinstaller build/"))
check("the step is not allowed to fail quietly",
      "continue-on-error" not in yml[yml.find("Check the libraries"):yml.find("Check the libraries") + 300])

# One advisory with no fixed release may be skipped, by name, and only while
# the locked Pillow is the version it was looked at on: a newer lock has to
# take the skip out.
SKIPPED = {"GHSA-rr9w-vmjp-9cg9": "pillow==13.0.0"}
for where, text in (("BUILD.bat", bat), ("build.yml", yml)):
    asked = set(re.findall(r"--ignore-vuln[ =](\S+)", text))
    check("%s skips only the advisories written here" % where, asked == set(SKIPPED), asked)
for name, pin in SKIPPED.items():
    check("%s is skipped only for %s" % (name, pin), pin in read("requirements-lock.txt"))
image_maths = [f for f in os.listdir(REPO) if f.endswith(".py") and "Image" + "Math" in read(f)]
check("nothing in EDSMT uses the part of Pillow it is about", not image_maths, image_maths)

lines = [l.strip() for l in read("requirements.txt").splitlines() if l.strip() and not l.strip().startswith("#")]
check("requirements.txt names its libraries", len(lines) >= 2, lines)
for line in lines:
    spec = line.split(";")[0]
    check("an upper bound on %s" % re.split(r"[<>=]", spec)[0], "<" in spec and ">=" in spec, line)

print("Everything passed." if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
