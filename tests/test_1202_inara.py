"""1.202: Inara "has not answered for days" - the fault was EDSMT's own address.

From his log, 28 November to 2 December: "inara.cz accepted the request and
sent nothing back", then "Inara has not answered since 28 Nov 03:58 (4d 14h).
That is Inara, not EDSMT." It was not Inara. EDSMT posted to the address
without its last slash; Inara's server began answering that address with a
redirect to the one with the slash; a redirected POST is sent again as a GET
with nothing in it, and a GET there is answered with an empty page. Checked
against the live server on 3 December: the address with the slash answers a
POST in JSON, the one without it redirects.

The rule: a request EDSMT sends is never silently changed on the way. A POST
that is redirected is sent again as a POST, with its body, to the same host
only; to another host it is refused, so a key never follows a redirect off
the site it was meant for. And EDSMT does not say whose fault a failure is
when it has not proved it.

    python tests/test_1202_inara.py
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import edonline as EDO    # noqa: E402
import outage as OT       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("== the address ==")
check("Inara's address ends with its slash", EDO.INARA_URL == "https://inara.cz/inapi/v1/", EDO.INARA_URL)

print("== a POST that is redirected keeps its body ==")
SEEN = []
OTHER = {"port": 0}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _answer(self, code, text=b"", location=None):
        self.send_response(code)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def do_GET(self):
        SEEN.append(("GET", self.path, b""))
        # As Inara does: a GET of the address is an empty page.
        self._answer(200, b"")

    def do_POST(self):
        body = self._body()
        SEEN.append(("POST", self.path, body))
        for code in (301, 302, 307, 308):
            if self.path == "/inapi/v%d" % code:
                return self._answer(code, location="/inapi/v%d/" % code)
        if self.path == "/away":
            return self._answer(302, location="http://localhost:%d/landed" % OTHER["port"])
        if self.path == "/loop":
            return self._answer(302, location="/loop")
        self._answer(200, json.dumps({"header": {"eventStatus": 200}, "bytes": len(body),
                                      "key": self.headers.get("X-Test-Key", "")}).encode())


def serve():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


one, two = serve(), serve()
OTHER["port"] = two.server_address[1]
base = "http://127.0.0.1:%d" % one.server_address[1]
payload = {"header": {"appName": "EDSMT"}, "events": [{"eventName": "x"}]}
sent = len(json.dumps(payload).encode("utf-8"))
for code in (301, 302, 307, 308):
    SEEN.clear()
    try:
        reply = EDO.post_json("%s/inapi/v%d" % (base, code), payload, headers={"X-Test-Key": "k"})
    except Exception as exc:    # noqa: BLE001
        reply = {"error": str(exc)}
    check("redirected with %d: sent again as a POST, body and headers whole" % code,
          reply.get("bytes") == sent and reply.get("key") == "k"
          and [(m, p) for m, p, _b in SEEN] == [("POST", "/inapi/v%d" % code), ("POST", "/inapi/v%d/" % code)],
          (reply, [(m, p, len(b)) for m, p, b in SEEN]))
SEEN.clear()
try:
    EDO.post_json(base + "/away", payload, headers={"X-Test-Key": "k"})
    refused = ""
except Exception as exc:    # noqa: BLE001
    refused = str(exc)
check("redirected to another host: refused, and nothing is sent there",
      refused and [(m, p) for m, p, _b in SEEN] == [("POST", "/away")], (refused, SEEN))
SEEN.clear()
try:
    EDO.post_json(base + "/loop", payload)
    looped = ""
except Exception as exc:    # noqa: BLE001
    looped = str(exc)
check("a redirect that goes round in a ring ends in an error, not for ever", bool(looped) and len(SEEN) < 30,
      (looped, len(SEEN)))
SEEN.clear()
try:
    EDO.get_json(base + "/plain")
except RuntimeError:
    pass    # the stand-in answers a GET with an empty page, as the site does
check("a GET is untouched", [(m, p) for m, p, _b in SEEN] == [("GET", "/plain")], SEEN)
check("the same host is the same name and port, never a step down from HTTPS",
      EDO.RD.same_host("https://inara.cz/inapi/v1", "https://INARA.cz:443/inapi/v1/")
      and not EDO.RD.same_host("https://inara.cz/a", "https://inara.cz.example.com/a")
      and not EDO.RD.same_host("https://inara.cz/a", "http://inara.cz/a")
      and not EDO.RD.same_host("https://inara.cz/a", "https://inara.cz:8443/a"))
import certstore as CS    # noqa: E402
again = CS.install()
check("the trust being installed again keeps the redirect rule",
      any(isinstance(h, EDO.RD.KeepPost) for h in again.handlers), [type(h).__name__ for h in again.handlers])

print("== the same for the player data network's sender, which has a trust of its own ==")
import eddnsend as ES     # noqa: E402
real_upload = ES.UPLOAD_URL
try:
    for code in (301, 308):
        SEEN.clear()
        ES.UPLOAD_URL = "%s/inapi/v%d" % (base, code)
        got, text = ES.upload({"header": {"softwareVersion": "1"}, "message": {"x": 1}})
        check("its POST redirected with %d arrives as a POST with its body" % code,
              got == 200 and [(m, p) for m, p, _b in SEEN] == [("POST", "/inapi/v%d" % code), ("POST", "/inapi/v%d/" % code)]
              and len(SEEN[-1][2]) > 10, (got, text, [(m, p, len(b)) for m, p, b in SEEN]))
    SEEN.clear()
    ES.UPLOAD_URL = base + "/away"
    got, text = ES.upload({"header": {"softwareVersion": "1"}, "message": {"x": 1}})
    check("and to another host it is not followed", got == 302 and [(m, p) for m, p, _b in SEEN] == [("POST", "/away")],
          (got, text, SEEN))
finally:
    ES.UPLOAD_URL = real_upload

print("== no blame without proof ==")
try:
    EDO._decode("", "https://inara.cz/inapi/v1/")
    said = ""
except RuntimeError as exc:
    said = str(exc)
check("an empty answer is said as what it is", "sent nothing back" in said, said)
check("and does not say whose fault it is", "not EDSMT" not in said and "That is the server" not in said, said)
source = open(os.path.join(REPO, "outage.py"), encoding="utf-8").read()
check("the outage line does not say whose fault it is either", "not EDSMT" not in source, "outage.py still says it")
down = OT.Outage("Inara", {})
down.failed("inara.cz accepted the request and sent nothing back.", 1764302280.0)
later = down.failed("the same", 1764302280.0 + 4 * 86400 + 14 * 3600)
check("it still says since when and for how long", "since" in later and "4d 14h" in later, later)

one.shutdown()
two.shutdown()
print("\n%d failure(s)" % len(fails) if fails else "\nFAILURES: 0")
sys.exit(1 if fails else 0)
