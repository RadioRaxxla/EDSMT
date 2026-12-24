"""Public rules: the commit-msg hook, and the tone of the public documents.

Run on its own: python tests/test_public_rules.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failures = []


def check(label, ok):
    print(("ok    " if ok else "FAIL  ") + label)
    if not ok:
        failures.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


# The hook that refuses attribution lines is present, and does not spell the
# banned words out in one piece (so the repository itself never holds them).
hook = read("hooks", "commit-msg")
check("hook file exists and is not empty", len(hook) > 100)
check("hook names no attribution word in one piece",
      not re.search("|".join(("co-" + "authored-by", "cla" + "ude-session")), hook, re.I))
check("hook install note exists",
      os.path.exists(os.path.join(ROOT, "hooks", "INSTALL.txt")))

# The changelog names no tester and thanks nobody by name.
log = read("CHANGELOG.md")
check("changelog thanks nobody by name", not re.search(r"Thanks to [A-Z]", log))

# SECURITY.md says what Discord linking sends.
security = read("SECURITY.md")
check("security note covers Discord linking", "Discord" in security)

print("Everything passed." if not failures else "%d failed" % len(failures))
sys.exit(1 if failures else 0)
