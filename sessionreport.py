"""A table as an XLSX workbook, and the sessions as one HTML report (1.204).

Both are written with the standard library alone. The workbook is a zip of
a few small XML parts that Excel and other spreadsheet programs open; the
report is one HTML page with its style inside it, so it fetches nothing and
can be mailed or posted as a single file. Pure file work, no window.
"""
import html
import re
import time
import zipfile
from xml.sax.saxutils import escape

_BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _clean(text):
    """Text that is safe inside an XML part: control characters dropped."""
    return _BAD_XML.sub("", "" if text is None else str(text))


def column_letter(index):
    """0 -> A, 25 -> Z, 26 -> AA."""
    out = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        out = chr(65 + rest) + out
    return out


def _number(text):
    """The cell as a number, or None when it is text. Leading zeros and
    signs that are part of a name (a body number such as 007) stay text."""
    text = str(text).strip().replace(",", "")
    if not re.fullmatch(r"-?(0|[1-9]\d{0,14})(\.\d{1,10})?", text):
        return None
    return text


def _cell(ref, value):
    number = _number(value) if value not in (None, "") else None
    if number is not None:
        return '<c r="%s"><v>%s</v></c>' % (ref, number)
    return '<c r="%s" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (
        ref, escape(_clean(value)))


def sheet_xml(headers, rows):
    lines = []
    for r, row in enumerate([list(headers)] + [list(x) for x in rows], start=1):
        cells = "".join(
            (_cell("%s%d" % (column_letter(c), r), v) if r > 1 else
             '<c r="%s%d" t="inlineStr" s="1"><is><t>%s</t></is></c>'
             % (column_letter(c), r, escape(_clean(v))))
            for c, v in enumerate(row))
        lines.append('<row r="%d">%s</row>' % (r, cells))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
            'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            '<sheetData>%s</sheetData></worksheet>' % "".join(lines))


def write_xlsx(path, headers, rows, sheet_name="EDSMT"):
    """Write the workbook. Returns the number of rows; raises OSError."""
    name = re.sub(r"[\\/?*\[\]:]", " ", str(sheet_name))[:31].strip() or "EDSMT"
    parts = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '</Types>'),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="%s" sheetId="1" r:id="rId1"/></sheets></workbook>' % escape(name, {'"': "&quot;"})),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>'),
        "xl/styles.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            '</styleSheet>'),
        "xl/worksheets/sheet1.xml": sheet_xml(headers, rows),
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for part, text in parts.items():
            archive.writestr(part, text)
    return len(rows)


def xlsx_name(what, now=None):
    """EDSMT <what> - 2026-11-18 1005.xlsx, safe on Windows."""
    stamp = time.strftime("%Y-%m-%d %H%M", time.localtime(now or time.time()))
    clean = "".join(c for c in str(what) if c not in '\\/:*?"<>|').strip() or "table"
    return "EDSMT %s - %s.xlsx" % (clean, stamp)


def report_name(what="Session report", now=None):
    return xlsx_name(what, now)[:-5] + ".html"


_STYLE = (
    "body{background:#0b0e14;color:#e6e6e6;font:14px/1.5 Segoe UI,Arial,sans-serif;margin:24px}"
    "h1{color:#ff8c1a;font-size:22px;margin:0 0 4px}p.sub{color:#9aa4b2;margin:0 0 16px}"
    "table{border-collapse:collapse;width:100%}th,td{padding:6px 10px;text-align:left;"
    "border-bottom:1px solid #263041}th{color:#ff8c1a;position:sticky;top:0;background:#0b0e14}"
    "tr:nth-child(even) td{background:#10151f}td.n{text-align:right;font-variant-numeric:tabular-nums}"
    "p.foot{color:#6b7686;margin-top:16px;font-size:12px}")


def html_report(title, headers, rows, totals=None, now=None):
    """One self-contained HTML page: the table, with `totals` (a list of
    (label, text)) as a line above it. Nothing is fetched from outside."""
    stamp = time.strftime("%d %b %Y %H:%M", time.localtime(now or time.time()))
    head = "".join("<th>%s</th>" % html.escape(_clean(h)) for h in headers)
    body = []
    for row in rows:
        cells = []
        for value in row:
            cls = ' class="n"' if _number(value) is not None else ""
            cells.append("<td%s>%s</td>" % (cls, html.escape(_clean(value))))
        body.append("<tr>%s</tr>" % "".join(cells))
    summary = ""
    if totals:
        summary = '<p class="sub">%s</p>' % html.escape(
            "  |  ".join("%s: %s" % (a, b) for a, b in totals))
    return (
        '<!DOCTYPE html>\n<html lang="en-GB"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>%s</title><style>%s</style></head><body>"
        "<h1>%s</h1><p class=\"sub\">Written by EDSMT on %s - %d row(s)</p>%s"
        "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>"
        '<p class="foot">Elite Dangerous surface mining, from the journal files.</p>'
        "</body></html>\n" % (html.escape(title), _STYLE, html.escape(title),
                              stamp, len(rows), summary, head, "".join(body)))


def write_report(path, title, headers, rows, totals=None):
    text = html_report(title, headers, rows, totals)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    return len(rows)
