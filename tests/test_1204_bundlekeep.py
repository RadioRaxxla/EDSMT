"""1.204 (row 813): a support bundle carries no user name, and the zips the
session switch made here are removed after 90 days."""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import supportbundle as SB  # noqa: E402
import testerbundle as TB  # noqa: E402

FAILURES = []


def check(ok, what, extra=""):
    print(("  PASS  " if ok else "  FAIL  ") + what + ("" if ok else "   <-- %s" % (extra,)))
    if not ok:
        FAILURES.append(what)


print("== a user folder is taken out wherever it stands ==")
home = r"C:\Users\Someone"
text = (r"opened C:\Users\Someone\Saved Games\x.log and D:\Users\Another\Documents\y.log "
        r"and C:/Users/Third/AppData/z and /home/fourth/.config/w and /Users/fifth/Library/v")
out = SB.scrub(text, home=home)
check(r"C:\Users\Someone" not in out and "Someone" not in out, "the home folder is shortened")
check("Another" not in out and "Third" not in out, "so is another drive's or another account's folder")
check("fourth" not in out and "fifth" not in out, "and a Linux or Mac home")
check(out.count("~") == 5, "each becomes ~", out)
check(r"C:\Users\Public\Documents" in SB.scrub(r"C:\Users\Public\Documents", home=home),
      "the shared Public folder is not a person's name")

print("== the account's own name ==")
out = SB.scrub("saved by sunnyday on sunnyday-pc, 4 sunnydays", home=None, account="sunnyday")
check("sunnyday " not in out and "[user]" in out, "the sign-in name is taken out where it stands alone", out)
check("sunnydays" in out, "and not out of a longer word", out)
check(SB.scrub("the user clicked", account="") == "the user clicked", "no account name, nothing taken out")
check(SB.account_name() == "" or len(SB.account_name()) >= 4, "a short or common account name is never used")

print("== the zips made here are removed after 90 days ==")
now = time.mktime(time.strptime("2026-12-16 12:00:00", "%Y-%m-%d %H:%M:%S")) - time.timezone
check(TB.KEEP_DAYS == 90, "the limit is 90 days")
fresh = "EDSMT-session-support-1.204-20261201-100000.zip"
edge = "EDSMT-session-support-1.204-20260920-120000.zip"      # 87 days
old = "EDSMT-session-support-1.203-20260901-100000.zip"       # 106 days
manual = "EDSMT-support-1.204-20250101-100000.zip"            # the commander's own
names = [fresh, edge, old, manual, "notes.txt", "EDSMT-session-support-1.204.zip"]
check(TB.made_at(old) is not None and TB.made_at("notes.txt") is None, "the time is read from the name")
check(TB.expired_zips(names, now) == [old], "only the old one of ours is expired", TB.expired_zips(names, now))
check(manual not in TB.expired_zips(names, now), "the commander's own manual bundle is never touched")

folder = tempfile.mkdtemp()
for n in names:
    open(os.path.join(folder, n), "w", encoding="utf-8").close()
gone = TB.prune(folder, now=now)
left = sorted(os.listdir(folder))
check(gone == [old], "prune removes it", gone)
check(old not in left and fresh in left and edge in left and manual in left and "notes.txt" in left,
      "and nothing else", left)

print()
print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
