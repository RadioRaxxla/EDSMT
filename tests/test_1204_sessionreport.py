"""1.204: XLSX export and an HTML session report, both from the standard
library; deposits.csv gains an "updated" column.

    python tests/test_1204_sessionreport.py
"""
import os
import re
import sys
import tempfile
import zipfile
from xml.dom import minidom

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-report-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import sessionreport as SR   # noqa: E402
import survey as SV          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


headers = ["Started", "Mined", "Credits", "Note"]
rows = [["2026-12-01", "Haematite", "1,200", "a & b <c>"], ["2026-12-02", "007", "-5.5", "=SUM(A1)"]]

print("\n-- the workbook --")
path = os.path.join(TMP, "t.xlsx")
check("writes the rows", SR.write_xlsx(path, headers, rows, "Rhino: sessions") == 2)
with zipfile.ZipFile(path) as z:
    names = set(z.namelist())
    check("has the parts a workbook needs", {"[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"} <= names, names)
    parsed = all(minidom.parseString(z.read(n)) for n in names)
    sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    book = z.read("xl/workbook.xml").decode("utf-8")
check("every part is well-formed XML", parsed)
check("a number is a number", "<v>1200</v>" in sheet and "<v>-5.5</v>" in sheet)
check("007 stays text", ">007<" in sheet and "<v>007</v>" not in sheet)
check("markup is escaped", "a &amp; b &lt;c&gt;" in sheet)
check("a formula is stored as text, not a formula", "<f>" not in sheet)
check("sheet name has no colon", 'name="Rhino  sessions"' in book, book)
check("column letters", SR.column_letter(0) == "A" and SR.column_letter(26) == "AA")

print("\n-- the report --")
page = SR.html_report("EDSMT - Session report", headers, rows, [("Sessions", "2")])
check("one page", page.startswith("<!DOCTYPE html>") and page.rstrip().endswith("</html>"))
check("fetches nothing", not re.search(r"https?://|<script|<link|src=|@import|url\(", page), page[:200])
check("escaped", "a &amp; b &lt;c&gt;" in page and "<c>" not in page)
check("headers and totals shown", "<th>Mined</th>" in page and "Sessions: 2" in page)
rp = os.path.join(TMP, "r.html")
SR.write_report(rp, "T", headers, rows)
with open(rp, encoding="utf-8") as h:
    check("written as UTF-8", "<h1>T</h1>" in h.read())
check("file names", SR.xlsx_name("a/b").endswith(".xlsx") and "/" not in SR.xlsx_name("a/b")
      and SR.report_name().endswith(".html"))

print("\n-- deposits.csv 'updated' --")
check("the column exists", "updated" in SV.DEPOSIT_FIELDS)
folder = os.path.join(TMP, "survey")
os.makedirs(folder)
s = SV.Survey(folder)
d = s.add_deposit(system="Sol", body="1", location="1", commodity="Painite")
check("stamped when added", bool(d["updated"]), d)
s.update_deposit(d["id"], updated="2020-01-01T00:00:00Z")
s.update_deposit(d["id"], notes="x")
check("stamped when changed", s.deposits[0]["updated"] != "2020-01-01T00:00:00Z", s.deposits[0])
with open(os.path.join(folder, "deposits.csv"), encoding="utf-8") as h:
    check("written to the file", "updated" in h.readline())
old = os.path.join(TMP, "old")
os.makedirs(old)
with open(os.path.join(old, "deposits.csv"), "w", encoding="utf-8", newline="") as h:
    h.write("id,system,body,location,commodity\n1,Sol,2,3,Painite\n")
check("an old file reads", SV.Survey(old).deposits[0]["updated"] == "")

print("\n-- the buttons --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as h:
    src = h.read()
check("Earnings has Export XLSX and Session report", "self.export_xlsx" in src and "self.export_report" in src
      and 'text="Session report"' in src)
check("Find has Export XLSX", 'text="Export XLSX"' in src)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
