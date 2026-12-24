"""Two PCs: the game and EDSMT on one, OBS on the other (1.204).

The pages for OBS (streamout.py) are served to the PC EDSMT runs on and
nowhere else. A commander who streams from a second PC switches on "Let OBS
on my streaming PC open these pages"; the same pages are then answered to
other devices on the home network too, and to nobody outside it.

    /obs   the set-up page to open on the streaming PC: every page there is,
           with its address and size. A link dragged from it into OBS becomes
           a Browser Source of the right size.

What this file decides: which addresses the switch opens, which numbers this
PC has on the network and which one to offer, and what Settings says about
whether the other PC has got through.

Pure logic and the standard library: no Tk, and nothing is sent anywhere.
"""
import html
import ipaddress
import socket
import urllib.parse

import cardlook as CL

SETUP_PATH = "/obs"
# Every page a Browser Source can be given: address, name, what it is, and
# the size to give it. The set-up page lists them in this order.
SOURCES = (
    ("/overlay", "Overlay", "Your session, top left on a clear background, to sit over the game.", 1920, 1080),
    ("/strip", "Strip", "One line across the top of the scene.", 1920, 100),
    ("/panel", "Panel", "Everything in one panel for a side of the scene.", 530, 720),
    ("/bar", "Bar", "A bar along the bottom of the scene, with bigger figures.", 1920, 1080),
    ("/scope", "Scope", "The overlay's scope, with the session's figures under it.", 530, 920),
    ("/cards", "Cards", "The Earnings cards you switched on, in a row that wraps.", 1920, 300),
    ("/viewer", "Viewer card", "A small card for a corner of the stream.", 480, 480),
    ("/hologram", "Hologram", "The hologram of the voice that is speaking.", 600, 600),
    ("/alerts", "Twitch alerts", "A card for each alert you switched on. Blank the rest of the time.", 800, 200),
)
# What those pages ask for once they are open.
DATA_PATHS = ("/state.json", "/hologram.json", "/alerts.json", "/card.png")
PAGE_PATHS = tuple(source[0] for source in SOURCES) + (SETUP_PATH,)
# A page asks once a second or more; quiet for longer than this is gone.
SHOWING_S = 10.0


# -- which addresses the switch opens ------------------------------------------

def path_ok(path):
    """True for an address OBS on the streaming PC may be given: the pages,
    what they ask for, and the hologram's films and signs. Never a Stream
    Deck button: those press things in the app."""
    path = str(path or "")
    return path in PAGE_PATHS or path in DATA_PATHS or path.startswith("/hologram/")


# -- this PC's numbers on the network ------------------------------------------

def _rank(address, usual):
    """The likeliest home network number first: 192.168.x, then the one the
    system would use itself, then the rest; a number made up by a card with
    no network, and the one a virtual machine program makes, last."""
    ip = ipaddress.ip_address(address)
    if ip.is_link_local or address.startswith("192.168.56."):
        return 4
    if address.startswith("192.168."):
        return 0 if address == usual else 1
    return 2 if address == usual else 3


def pick(found, usual=""):
    """The home network numbers in `found`, best first, each once."""
    kept = []
    for address in found:
        try:
            ip = ipaddress.ip_address(str(address).strip())
        except ValueError:
            continue
        if (ip.version == 4 and (ip.is_private or ip.is_link_local) and not ip.is_loopback
                and not ip.is_unspecified and str(ip) not in kept):
            kept.append(str(ip))
    return sorted(kept, key=lambda address: _rank(address, usual))


def addresses():
    """This PC's numbers on its networks, best first. Nothing is sent: the
    system is asked what it has and which one it would use."""
    found, usual = [], ""
    for target in ("192.0.2.1", "192.168.255.254", "10.255.255.254"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.connect((target, 9))
                found.append(probe.getsockname()[0])
                usual = usual or found[-1]
        except OSError:
            continue
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass                    # a PC that does not know its own name
    return pick(found, usual)


def chosen(wanted, found):
    """The number to put in an address: the one picked in Settings while
    this PC still has it, else the best of `found`, else ""."""
    wanted = str(wanted or "").strip()
    return wanted if wanted in found else (found[0] if found else "")


# -- has the other PC got through? ---------------------------------------------

class Visits:
    """Which other PC last opened a page. A phone on the second screen asks
    for the same figures, so a device that opened that page is not one."""

    def __init__(self):
        self._phones = set()
        self.last = None        # (address, when)

    def note(self, address, path, now):
        address = str(address)
        if path == "/screen":
            self._phones.add(address)
        elif path in PAGE_PATHS:
            self._phones.discard(address)
        if path_ok(path) and address not in self._phones:
            self.last = (address, float(now))


def status(on, running, last, now, setup_url):
    """What Settings says under the switch: (words, good) - good None while
    there is nothing to say either way."""
    if not on:
        return "", None
    if not setup_url:
        return ("This PC has no home network address. Is it connected to your network?", False)
    if not running:
        return "Save first. Then open %s on the streaming PC." % setup_url, None
    if last is None:
        return ("No other PC has opened a page yet. Open %s on the streaming PC. If it does "
                "not load there, allow EDSMT through this PC's firewall." % setup_url, False)
    address, when = last
    ago = max(0.0, float(now) - when)
    if ago <= SHOWING_S:
        return "Connected: %s is showing your pages." % address, True
    minutes = int(ago // 60)
    return ("%s last asked for a page %s ago." % (
        address, "%d min" % minutes if minutes else "%d seconds" % ago), None)


# -- the set-up page -----------------------------------------------------------

def drag_link(path, name, width, height):
    """The link OBS reads when it is dragged in: it takes the name and the
    size from it and leaves them out of the source's address."""
    return path + "?" + urllib.parse.urlencode(
        {"layer-name": "EDSMT " + name, "layer-width": width, "layer-height": height},
        quote_via=urllib.parse.quote)


_STYLE = """
* { box-sizing: border-box; }
body { margin: 0; padding: 28px; background: var(--void); color: var(--text);
       font: 600 20px/1.35 var(--words); }
main { max-width: 980px; margin: 0 auto; }
h1 { margin: 0 0 4px; font-size: 34px; color: var(--orange); }
p { margin: 6px 0 16px; color: var(--dim); }
.row { display: grid; grid-template-columns: 170px 1fr auto auto; gap: 6px 16px; align-items: center;
       padding: 12px 16px; margin: 0 0 10px; border-radius: 6px; /*GLASS*/ }
.row a.drag { color: var(--void); background: var(--orange); border-radius: 4px; padding: 8px 12px;
              text-align: center; text-decoration: none; font-weight: 700; cursor: grab; }
.what { min-width: 0; }
.address { display: block; font: 400 16px/1.4 var(--figures); color: var(--dim); overflow-wrap: anywhere; }
.size { font: 400 17px/1.2 var(--figures); white-space: nowrap; }
button { font: 700 17px/1.2 var(--words); color: var(--text); background: transparent; cursor: pointer;
         border: 1px solid var(--dim); border-radius: 4px; padding: 8px 14px; min-width: 92px; }
button:hover, button:focus-visible { border-color: var(--orange); }
@media (max-width: 720px) { .row { grid-template-columns: 1fr auto; } .what { grid-column: 1 / -1; } }
"""

_SCRIPT = """
(function () {
  Array.prototype.forEach.call(document.querySelectorAll(".row"), function (row) {
    var at = window.location.origin + row.getAttribute("data-path");
    var line = row.querySelector(".address"), button = row.querySelector("button");
    line.textContent = at;
    button.addEventListener("click", function () {
      // A page on a home network has no clipboard of its own to write to, so
      // the address is picked out and copied as a person would.
      var range = document.createRange(), picked = window.getSelection(), done = false;
      range.selectNodeContents(line); picked.removeAllRanges(); picked.addRange(range);
      try { done = document.execCommand("copy"); } catch (e) { done = false; }
      button.textContent = done ? "Copied" : "Ctrl+C";
      if (done) { picked.removeAllRanges(); }
      setTimeout(function () { button.textContent = "Copy"; }, 2500);
    });
  });
}());
"""


def setup_page():
    """The set-up page, whole."""
    rows = "\n".join(
        '<div class="row" data-path="%s"><a class="drag" href="%s">%s</a>'
        '<div class="what">%s<span class="address">%s</span></div>'
        '<span class="size">%d x %d</span><button type="button">Copy</button></div>'
        % (path, html.escape(drag_link(path, name, width, height), quote=True), html.escape(name),
           html.escape(note), path, width, height)
        for path, name, note, width, height in SOURCES)
    return """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EDSMT - pages for OBS</title>
<style>
%s%s</style>
</head>
<body>
<main>
<h1>EDSMT pages for OBS</h1>
<p>Drag an orange name into the OBS window and say yes: it becomes a Browser Source of the right size.
Or press Copy, add a Browser Source in OBS, and paste the address with the size shown.</p>
%s
</main>
<script>%s</script>
</body>
</html>
""" % (CL.CSS, _STYLE.replace("/*GLASS*/", CL.GLASS), rows, _SCRIPT)


SETUP_PAGE = setup_page()
