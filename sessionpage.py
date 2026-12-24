"""A Rhino session as one web page (1.204): the figures the session card
shows, as a file that opens in any browser, to keep or to share.

Pure: it takes what sessioncard.card_facts made and returns the page's text.
The page is one file with its style inside it - nothing is fetched and no
script runs. It says where the session was (system and body) and never a
position on the body, so a deposit cannot be found from it.
"""
import html
import time

import cardlook as CL
import mapimage as MI
import streamout as SO

_TILES = (("Mined", "mined"), ("Credits", "credits"), ("Credits an hour", "rate"),
          ("Merits", "merits"), ("Time mined", "time"))

# The one look every card has (cardlook.py): its type by name - a saved page
# has no server to hand the font files out, so a PC without them falls back
# to its own - its dark glass with a faint grid, its thin edge, its amber bar.
_STYLE = """body { margin: 0; padding: 32px 20px; background: %(void)s; color: %(text)s;
       font-family: %(words)s; font-size: 19px;
       background-image: linear-gradient(%(grid)s 1px, transparent 1px),
                         linear-gradient(90deg, %(grid)s 1px, transparent 1px);
       background-size: 48px 48px; border-top: 4px solid %(orange)s; }
main { max-width: 760px; margin: 0 auto; }
.kind { color: %(dim)s; font-size: 16px; font-weight: 600; letter-spacing: 2px; }
h1 { margin: 0 0 4px; font-size: 40px; color: %(text)s; letter-spacing: 1px; }
.where { color: %(amber)s; font-size: 22px; }
.when { color: %(dim)s; margin-bottom: 22px; }
.tiles { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 26px; }
.tile { flex: 1 1 130px; padding: 12px 14px; border: 1px solid %(edge)s; border-radius: 6px;
        border-top: 3px solid %(orange)s; background: %(panel)s; }
.tile b { display: block; font-size: 30px; font-weight: 400; color: %(amber)s;
          font-family: %(figures)s; }
.tile span { color: %(dim)s; font-size: 14px; letter-spacing: 1px; text-transform: uppercase; }
table { width: 100%%; border-collapse: collapse; }
th { color: %(orange)s; font-size: 15px; letter-spacing: 2px; text-transform: uppercase; }
th, td { text-align: left; padding: 6px 4px; border-bottom: 1px solid %(edge)s; }
td.n, th.n { text-align: right; }
td.n { font-family: %(figures)s; }
footer { margin-top: 28px; color: %(dim)s; font-size: 14px; }"""


def _number(value):
    try:
        return "{:,}".format(int(round(float(value))))
    except (TypeError, ValueError):
        return "0"


def figures(facts):
    """The tiles as (label, figure) pairs, leaving out what the session
    does not have (no merits, no credits)."""
    facts = facts or {}
    out = []
    if facts.get("tonnes_total"):
        out.append(("Mined", "%s t" % _number(facts["tonnes_total"])))
    if facts.get("credits"):
        out.append(("Credits" + (" (estimated)" if facts.get("credits_estimated") else ""),
                    _number(facts["credits"])))
    if facts.get("cr_hr"):
        out.append(("Credits an hour", _number(facts["cr_hr"])))
    if facts.get("merits"):
        out.append(("Merits" + (" (estimated)" if facts.get("merits_estimated") else ""),
                    _number(facts["merits"])))
    if facts.get("time_mined"):
        out.append(("Time mined", str(facts["time_mined"])))
    return out


def report_html(facts, version="", colours=None):
    """The page for a session, from card_facts. Every word that came from
    the game is escaped."""
    facts = facts or {}
    palette = CL.web_colours()
    for key, value in (colours or {}).items():
        if key in palette and isinstance(value, str) and SO._HEX.fullmatch(value):
            palette[key] = value
    palette.update(words=CL.WORDS_STACK, figures=CL.FIGURES_STACK, edge=CL.hex_of(CL.EDGE),
                   grid="rgba(146, 158, 178, 0.06)", panel="rgba(11, 19, 34, 0.78)")
    esc = html.escape
    where = " / ".join(part for part in (facts.get("system"), facts.get("body")) if part)
    when = "  ".join(part for part in (facts.get("date"), facts.get("span")) if part)
    tiles = "".join('<div class="tile"><b>%s</b><span>%s</span></div>' % (esc(fig), esc(label))
                    for label, fig in figures(facts))
    rows = "".join('<tr><td>%s</td><td class="n">%s t</td></tr>'
                   % (esc(str(name)), _number(count)) for name, count in facts.get("tonnes") or ())
    table = ("<table><tr><th>Commodity</th><th class=\"n\">Tonnes</th></tr>%s</table>" % rows) if rows else ""
    made = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    cmdr = esc(str(facts.get("cmdr") or "Commander"))
    return ('<!doctype html>\n<html lang="en-GB"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Rhino session - %s</title><style>%s</style></head><body><main>'
            '<div class="kind">EDSMT RHINO SESSION</div><h1>%s</h1><div class="where">%s</div><div class="when">%s</div>'
            '<div class="tiles">%s</div>%s'
            '<footer>Made by EDSMT %s on %s.</footer></main></body></html>\n'
            % (cmdr, _STYLE % palette, cmdr, esc(where or "Rhino session"), esc(when),
               tiles, table, esc(str(version or "")), made))


def page_name(row):
    """report_<system>_<body>_<yyyymmdd-hhmm>.html, safe on Windows."""
    import survey as SV
    row = row or {}
    first = SV._epoch(row.get("started"))
    moment = time.gmtime(first or time.time())
    return "report_%s_%s_%s.html" % (MI._clean(row.get("system")), MI._clean(row.get("body")),
                                     time.strftime("%Y%m%d-%H%M", moment))
