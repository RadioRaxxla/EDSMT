"""1.204: a second screen for a phone or tablet on the home network.

Asked for: the running session on another device - its figures and the map
picture, to read and nothing more. It is off until the commander switches it
on; until then the page is served to this PC only. Switched on, it answers
other devices on the home network only, with three read-only addresses and
nothing else.

Every commander, system and figure here is made up.

    python tests/test_1204_secondscreen.py
"""
import os
import re
import socket
import sys
import tempfile
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-secondscreen-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import streamout as SO     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def get(port, path, method="GET", host="127.0.0.1"):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), method=method,
                                 headers={"Host": host})
    try:
        with urllib.request.urlopen(req, timeout=5) as answer:
            return answer.status, dict(answer.headers), answer.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


print("== off until switched on ==")
check("the second screen is a choice that starts off", hasattr(SO, "LAN_HOST") and SO.LAN_HOST == "0.0.0.0")
server = SO.StreamServer(port=0)
check("a new server has the second screen off", getattr(server, "lan", None) is False)
port = free_port()
server.follow(True, port)
check("with it off, the server listens on this PC only", server.address() == ("127.0.0.1", port), server.address())
server.stop()

print("== who may be answered ==")
check("a home network address may", all(SO.lan_client_ok(a) for a in ("192.168.1.20", "10.0.0.7", "172.16.4.9")))
check("so may this PC", SO.lan_client_ok("127.0.0.1"))
check("an address on the open internet may not", not any(SO.lan_client_ok(a) for a in ("8.8.8.8", "8.8.4.4")))
check("nor may nonsense", not any(SO.lan_client_ok(a) for a in ("", "abc", "999.1.1.1", None)))
check("a page is asked for by a number on the home network",
      SO.lan_host_ok("192.168.1.5:8765") and SO.lan_host_ok("10.0.0.2")
      and not SO.lan_host_ok("evil.example:8765") and not SO.lan_host_ok("8.8.8.8:8765") and not SO.lan_host_ok(""))
check("only three addresses are shown to another device",
      set(SO.LAN_PATHS) == {"/screen", "/state.json", "/map.png"}, SO.LAN_PATHS)
check("the address to type on the phone is built from this PC's number",
      SO.second_screen_url("192.168.1.5", 8765) == "http://192.168.1.5:8765/screen")
check("this PC's own home network number is found, or none", SO.lan_address() == "" or SO.lan_client_ok(SO.lan_address()))

print("== switched on ==")
server = SO.StreamServer(port=0)
port = free_port()
said = server.follow(True, port, lan=True)
check("it listens on the home network", server.address() == ("0.0.0.0", port) and server.lan, server.address())
check("and says so", "home network" in said, said)
server.publish(SO.stream_state(cmdr="Bea Quarry", system="Made Up 1", body="Made Up 1 A 2",
                               mined={"Platinum": 96, "Gold": 54}, seconds=4360, running=True,
                               cr_hr=39900000, merits=1240, rigs_down=4, version="1.204"))
try:
    status, headers, page = get(port, "/screen")
    page = page.decode("utf-8")
    check("/screen is a page", status == 200 and headers.get("Content-Type", "").startswith("text/html"), status)
    check("it fits a phone", 'name="viewport"' in page and "width=device-width" in page)
    # The type is this server's own: a url( may only be one of the font files
    # it hands out itself. Those are taken out, and nothing else may be left.
    fonts = re.findall(r'url\("/font/([a-z-]+\.ttf)"\) format\("truetype"\)', page)
    rest = re.sub(r'url\("/font/([a-z-]+\.ttf)"\) format\("truetype"\)',
                  lambda found: "" if found.group(1) in SO.CL.FONT_FILES else found.group(0), page)
    check("it asks for nothing outside this server",
          not re.search(r"https?:|//[a-z0-9]|@import|url\(|<link|<iframe", rest, re.I),
          re.findall(r"https?:|//[a-z0-9]|@import|url\(|<link|<iframe", rest, re.I)[:5])
    check("its type is this server's own, each file served from here",
          fonts and all(get(port, "/font/" + name)[0] == 200
                        and get(port, "/font/" + name)[1].get("Content-Type") == "font/ttf"
                        and get(port, "/font/" + name)[2][:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true")
                        for name in fonts), fonts)
    check("and no other file can be had that way",
          all(get(port, path)[0] in (403, 404) for path in (
              "/font/nothing.ttf", "/font/../edsmt.py", "/font/%2e%2e/edsmt.py", "/font/", "/font/Rajdhani-Bold.ttf")))
    policy = headers.get("Content-Security-Policy", "")
    check("the browser is told type comes from here only", "font-src 'self'" in policy
          and not re.search(r"https?:|\*|data:", policy), policy)
    check("it is read-only: no form, no button, no input, no sending",
          not re.search(r"<form|<button|<input|<textarea|<select|method\s*:\s*[\"']?(POST|PUT|DELETE)|XMLHttpRequest|WebSocket", page, re.I))
    check("it writes what it is sent as text, never as markup",
          "innerHTML" not in page and "textContent" in page)
    check("it shows the figures and the map", all(w in page for w in ("state.json", "map.png", "s.tonnes_total", "s.cr_hr",
                                                                  "session.clock", "s.merits", "s.nearest")))
    check("it has a solid background, not the clear one the OBS pages have",
          not re.search(r"background\s*:\s*transparent", page))
    check("it names no position on a body", not re.search(r"\b(lat|lon)\b", page))
    check("the browser is told it may fetch from here only",
          "default-src 'none'" in headers.get("Content-Security-Policy", ""))
    check("the state is served", get(port, "/state.json")[0] == 200)
    check("no map picture yet: not found", get(port, "/map.png")[0] == 404)
    server.publish_map(b"\x89PNG\r\n\x1a\nmade-up")
    status, headers, data = get(port, "/map.png")
    check("the map picture, once there is one", status == 200 and data.startswith(b"\x89PNG")
          and headers.get("Content-Type") == "image/png", (status, headers))
    check("nothing can be sent to it", all(get(port, "/screen", m)[0] == 405 for m in ("POST", "PUT", "DELETE")))
    check("a made-up name for this PC is refused", get(port, "/screen", host="evil.example")[0] == 403)
    check("this PC's own pages are still there", get(port, "/strip")[0] == 200 and get(port, "/overlay")[0] == 200)
finally:
    server.stop()

print("== another device sees the three addresses and nothing else ==")
check("an outside page is refused to another device", not SO.lan_path_ok("/card.png") and not SO.lan_path_ok("/hologram")
      and not SO.lan_path_ok("/strip") and not SO.lan_path_ok("/hologram.json"))
check("the three are allowed", all(SO.lan_path_ok(p) for p in SO.LAN_PATHS))

print("== and presses no button ==")
server = SO.StreamServer(port=0)
port = free_port()
server.follow(True, port, lan=True)
server.deck_key = "k" * 24
button = SO.DK.url(port, sorted(SO.DK.NAMES)[0], server.deck_key).split(str(port), 1)[1]
here = SO._Handler._from_here
try:
    check("a button's address works from this PC", get(port, button)[0] == 200 and len(server.take_presses()) == 1, button)
    SO._Handler._from_here = lambda self: False
    check("from another device it is refused, key or no key", get(port, button)[0] == 403)
    check("and nothing is pressed", server.take_presses() == [])
    check("that device still has the page", get(port, "/screen")[0] == 200)
    check("and not the OBS pages or the card", all(get(port, p)[0] == 403 for p in ("/overlay", "/panel", "/scope", "/card.png")))
finally:
    SO._Handler._from_here = here
    server.stop()

print("== switched off again ==")
server = SO.StreamServer(port=0)
port = free_port()
server.follow(True, port, lan=True)
said = server.follow(True, port, lan=False)
check("the server comes back to this PC only", server.address() == ("127.0.0.1", port) and not server.lan, server.address())
check("and says so", "this PC only" in said, said)
server.stop()

print("== the app ==")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("a setting, off to start with", re.search(r'"stream_lan":\s*False', src) is not None)
check("with a tip", '"stream_lan":' in src.split("SETTING_TIPS = {", 1)[1])
check("and a switch beside the OBS page's", '"stream_lan"' in src.split("class SettingsWindow", 1)[1])
window = src.split("class SettingsWindow", 1)[1]
check("beside it a button for the hologram-only address too",
      "Copy hologram-only address" in window and "copy_second_screen_address(hologram=True)" in window
      and "SO.second_screen_hologram_url" in window)
check("which is the page's own address with the hologram asked for alone",
      SO.second_screen_hologram_url("192.168.1.20", 8765) == "http://192.168.1.20:8765/screen?hologram=full")
guide = open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
check("the guide says how to have the hologram alone", "?hologram=full" in guide)
check("the app hands the switch to the server, and only while the page itself is on",
      re.search(r'lan=bool\(settings\.get\("stream_enabled"\)\s+and settings\.get\("stream_lan"\)\)', src) is not None)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
