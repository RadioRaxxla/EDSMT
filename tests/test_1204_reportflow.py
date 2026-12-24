"""1.204: Report a problem / Suggest an idea - one press makes the support
bundle, copies a report to fill in and opens the Discord, so every report
comes with its bundle.

    python tests/test_1204_reportflow.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
import reportflow as RPF  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


BUNDLE = os.path.join("C:\\", "Users", "x", "Documents", "EDSMT support", "EDSMT-support-1.204.zip")
text = RPF.report_text("problem", "1.204", "installer", BUNDLE, system="Windows 11")
check("a problem report asks what happened, expected, and the steps",
      all(a in text for a in RPF.KINDS["problem"]["asks"]), text)
check("it gives the version, the build and the system",
      "Version: 1.204 (installer)" in text and "System: Windows 11" in text, text)
check("it names the bundle to attach, by file name only (no user folder)",
      "Support bundle attached: EDSMT-support-1.204.zip" in text and "Users" not in text, text)
idea = RPF.report_text("idea", "1.204", "onefile", BUNDLE, system="Linux (Fedora Linux 41)")
check("an idea asks for the idea and what it helps", all(a in idea for a in RPF.KINDS["idea"]["asks"]), idea)
check("an idea comes with the bundle too", "Support bundle attached" in idea, idea)
none = RPF.report_text("problem", "1.204", "", "", system="Windows 11")
check("no bundle: the report says so rather than pretend", "could not be made" in none, none)
check("the status line names the channel and the zip",
      "#bug-reports" in RPF.status_words("problem", BUNDLE)
      and "EDSMT-support-1.204.zip" in RPF.status_words("problem", BUNDLE))
check("the status line for an idea names the ideas channel", "#ideas" in RPF.status_words("idea", BUNDLE))
check("no bundle: the status line says so", "could not be made" in RPF.status_words("problem", ""))
check("Linux names its distribution", RPF.system_line("Linux", "6.8", "Fedora Linux 41") == "Linux (Fedora Linux 41)")
check("Linux without one gives the kernel", RPF.system_line("Linux", "6.8", "") == "Linux 6.8")
check("Windows gives its release", RPF.system_line("Windows", "11") == "Windows 11")
check("on this machine the system line is not empty", bool(RPF.system_line()))

# The window wires it: both buttons in About > Support, through the one bundle maker.
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("edsmt.py imports it under a name nothing else uses",
      "import reportflow as RPF" in src and len(re.findall(r"^import \S+ as RPF$", src, re.M)) == 1)
check("both buttons are made from KINDS and call send_report",
      'for kind in ("problem", "idea"):' in src and "self.send_report(k)" in src)
check("send_report makes the bundle, copies the report and opens the Discord",
      all(s in src for s in ("def send_report(self, kind):", "self.write_support_bundle()",
                             "put_on_clipboard(self, text)", "open_link(WL.DISCORD_URL)")))
check("Make a support bundle and the report share one bundle maker",
      src.count("SB.make_bundle(folder, DATA_DIR, dict(self.settings)") == 1
      and "return self.app.write_support_bundle()" in src)
for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
    check("%s carries reportflow" % spec,
          '"reportflow"' in open(os.path.join(REPO, "build", spec), encoding="utf-8").read())

print("Everything passed." if not fails else "%d FAILED" % len(fails))
raise SystemExit(1 if fails else 0)
