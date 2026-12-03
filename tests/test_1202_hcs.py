"""1.202: one label on every HCS address, and a place for a code.

Every HCS address EDSMT carries says where the click came from with one
label of its own, EDSMT. A second label anywhere in what is shipped would
split EDSMT's part between two names, so any other label fails here.

The author may be given a code of his own for the HCS store. There is a
place for it beside the link, empty until there is one: with no code the
words beside the button are as they were, and no code is made up.

    python tests/test_1202_hcs.py
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import welcome as WL  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


OURS = "EDSMT"
KEY = "sca_" + "source"
LABEL = re.compile(KEY + r"=([A-Za-z0-9_\-]+)")
KINDS = (".py", ".md", ".html", ".txt", ".json", ".iss", ".bat", ".sh", ".spec", ".cmd", ".yml", ".js", ".css")
SKIP = (".git", "__pycache__", ".venv-build", "build-out", "dist", "upload")


def labels_in(text):
    """Every label an HCS address in this text carries."""
    return LABEL.findall(text)


def others_in(text):
    return [label for label in labels_in(text) if label != OURS]


print("== the check itself ==")
check("EDSMT's own label is let through", others_in("x?a=1&%s=%s y" % (KEY, OURS)) == [])
check("another label is caught", others_in("x?a=1&%s=%s y" % (KEY, "Other_Place")) == ["Other_Place"])
check("one that only starts like ours is caught", others_in("%s=%s" % (KEY, OURS + "2")) == [OURS + "2"])
check("one with a hyphen is read whole", others_in("%s=%s" % (KEY, "RR-chat")) == ["RR-chat"])
check("text with no HCS address has none", labels_in("nothing here") == [])

print("== the tree ==")
found, seen = [], 0
for folder, dirs, files in os.walk(REPO):
    dirs[:] = [d for d in dirs if d not in SKIP]
    for name in files:
        if not name.endswith(KINDS):
            continue
        try:
            text = io.open(os.path.join(folder, name), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        where = os.path.relpath(os.path.join(folder, name), REPO)
        seen += len(labels_in(text))
        found += [(where, label) for label in others_in(text)]
check("the tree carries the label at all", seen >= 1, seen)
check("and no label but EDSMT's, anywhere in what is shipped", not found, found[:5])
check("the address the app opens is one of them", labels_in(WL.HCS_URL) == [OURS], WL.HCS_URL)
check("with the author's reference whole", "sca_ref=4748595.5BP6LlL1r0&" in WL.HCS_URL, WL.HCS_URL)

print("== a place for a code ==")
check("there is a place for it", hasattr(WL, "HCS_CODE") and callable(getattr(WL, "hcs_words", None)))
code = getattr(WL, "HCS_CODE", None)
words = getattr(WL, "hcs_words", lambda code=None: None)
check("empty: no code is made up", code == "", code)
check("with none, the words are as they were", words() == WL.HCS_WORDS, words())
check("blank is none", words("   ") == WL.HCS_WORDS, words("   "))
with_code = words("RAXXLA-TEST") or ""
check("with one, the words carry it after the disclosure",
      with_code.startswith(WL.HCS_WORDS) and with_code.endswith("RAXXLA-TEST."), with_code)
check("and still say it is an affiliate link", "affiliate link" in with_code.lower(), with_code)
check("nothing is said about what a code is worth", not re.search(r"\d\s*%|off\b|discount|save", with_code, re.I),
      with_code)
app = read("edsmt.py")
check("the welcome window shows those words", "text=WL.hcs_words()" in app)

print("== three products beside the store ==")
# Asked for by HCS on 2 December 2026: three product pages, each built from
# the product's handle with the same reference and the same label.
from urllib.parse import urlsplit  # noqa: E402

products = getattr(WL, "HCS_PRODUCTS", ())
check("there are three", len(products) == 3, len(products))
want = {"Commander Pass": "/products/commander-pass",
        "Stream Deck connector": "/products/streamdeck-connector",
        "Mobile connector": "/products/hcs-mobile-connector"}
check("named plainly", [row[0] for row in products] == list(want), [row[0] for row in products])
for row in products:
    name, address, note = (tuple(row) + ("", "", ""))[:3]
    bits = urlsplit(address)
    check("%s: the store's own page for it, over https" % name,
          bits.scheme == "https" and bits.netloc == "www.hcsvoicepacks.com" and bits.path == want.get(name), address)
    check("%s: the reference whole, then EDSMT's label, and nothing else" % name,
          bits.query == "sca_ref=4748595.5BP6LlL1r0&" + KEY + "=" + OURS and not bits.fragment, bits.query)
    check("%s: its note says what opens and that it is an affiliate link" % name,
          "HCS store" in note and "affiliate link" in note.lower(), note)
    check("%s: no price and no sale" % name,
          not re.search(r"[\u00a3$\u20ac]|\d\s*%|\bsale\b|discount|\boff\b|\bfree\b", name + " " + note, re.I), note)
check("the welcome window draws them", "in WL.HCS_PRODUCTS" in app)
if "in WL.HCS_PRODUCTS" in app:
    check("under the HCS button and its affiliate line, above Useful links",
          app.index("text=WL.hcs_words()") < app.index("in WL.HCS_PRODUCTS") < app.index('hud_header(body, "Useful links"'))
check("the guide says they are there", "Commander Pass" in read("docs", "GUIDE.md"))
check("the patch notes say so", "Commander Pass" in read("CHANGELOG.md"))

print("== run with the rest ==")
check("this file is in the list", "test_1202_hcs.py" in read("tests", "run_all.py"))

print()
print("FAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
