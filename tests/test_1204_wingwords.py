"""1.204: nothing says the wing link stores nothing.

The server holds a wing's live details for up to two minutes after the last
beat, then removes them. The documents and the Settings text say that, and
no longer that nothing is stored.

    python tests/test_1204_wingwords.py
"""
import ast
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(name):
    with open(os.path.join(REPO, name), encoding="utf-8") as handle:
        return re.sub(r"\s+", " ", handle.read())


OLD = re.compile(r"(?i)nothing is (stored|saved)|nothing is kept(?! for long)")


def near_wing(text):
    """Every old claim in the few hundred characters after "wing"."""
    return [text[m.start() - 80:m.end()] for m in OLD.finditer(text)
            if "wing" in text[max(0, m.start() - 700):m.start()].lower()]


for name in ("SECURITY.md", "docs/GUIDE.md", "docs/PRIVACY.md", "CHANGELOG.md"):
    check("%s does not say nothing is stored of the wing link" % name,
          not near_wing(read(name)), near_wing(read(name)))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    tree = ast.parse(handle.read())
said = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
        and isinstance(n.value, str) and "others' Rhinos and rigs" in n.value]
check("the Settings text is there", len(said) == 1, len(said))
check("and does not say nothing is kept", said and not OLD.search(said[0]), said)
for name in ("SECURITY.md", "docs/GUIDE.md", "docs/PRIVACY.md"):
    check("%s says for how long" % name, "two minutes after your last update" in read(name))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
