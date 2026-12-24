"""1.204: every place in EDSMT that offers to report a problem or an idea
makes the support bundle: Help, the welcome window and Settings share one
press.

    python tests/test_1204_reportroutes.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-reportroutes-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backups")
os.environ["HOME"] = TMP

import edonline as EDO     # noqa: E402
import reportflow as RPF   # noqa: E402
import welcome as WL       # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


opened, folders, copied = [], [], []
APP.open_link = lambda url: opened.append(url) or True
APP.SB.open_folder = folders.append
APP.put_on_clipboard = lambda _widget, text: copied.append(text)
APP.documents_dir = lambda: os.path.join(TMP, "documents")


class App:
    write_support_bundle = getattr(APP.EDSMT, "write_support_bundle", None)
    send_report = getattr(APP.EDSMT, "send_report", None)

    def __init__(self):
        self.settings, self.said = {}, []

    def say(self, text, colour=None):
        self.said.append(text)


print("\n-- the one press --")
for kind in RPF.KINDS:
    app = App()
    del opened[:], folders[:], copied[:]
    if App.send_report is not None:
        app.send_report(kind)
    zips = [path for path in folders if os.path.isfile(path)]
    check("%s: a bundle is made and its folder opened" % kind, len(zips) == 1, folders)
    check("%s: the report copied names it" % kind,
          bool(zips) and len(copied) == 1 and os.path.basename(zips[0]) in copied[0], copied)
    check("%s: the Discord is opened" % kind, opened == [WL.DISCORD_URL], opened)
    check("%s: the status line says to attach it" % kind,
          bool(app.said) and "attach" in app.said[-1], app.said)

app = App()
app.write_support_bundle = lambda: ("", "disk full")
if App.send_report is not None:
    app.send_report("problem")
check("no bundle could be made: it says so", bool(app.said) and "could not be made" in app.said[-1], app.said)

print("\n-- the welcome window --")
targets = {label: target for label, target, _note in WL.USEFUL_LINKS}
check("Report a problem is not a plain link", targets.get("Report a problem") == WL.REPORT, targets)
asked = []


class Welcome:
    follow = APP.WelcomeWindow.follow
    app = type("A", (), {"send_report": staticmethod(asked.append)})()


del opened[:]
Welcome().follow(getattr(WL, "REPORT", "report"))
check("it makes the bundle like the others", asked == ["problem"] and opened == [], (asked, opened))

print("\n-- Help and Settings --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
menu = source[source.index("self.help_menu = tk.Menu("):source.index("self.btn_help = ")]
for kind in RPF.KINDS:
    check("Help has %s" % RPF.KINDS[kind]["button"],
          '(RPF.KINDS["%s"]["button"], lambda: self.send_report("%s"))' % (kind, kind) in menu)
check("Settings uses the same press", "self.app.send_report(kind)" in source)
check("nothing in the app opens the issues page without a bundle", "WL.ISSUES_URL" not in source
      and WL.ISSUES_URL not in targets.values())
check("a fault at the server's end is reported the same way", "Report a problem" in EDO.CHALLENGE_SAYS,
      EDO.CHALLENGE_SAYS)

print("\n-- the forms on the project's page --")
for name in ("bug_report.yml", "feature_request.yml"):
    with open(os.path.join(REPO, ".github", "ISSUE_TEMPLATE", name), encoding="utf-8") as handle:
        form = handle.read()
    check("%s asks for the support bundle" % name, "id: support-bundle" in form)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
