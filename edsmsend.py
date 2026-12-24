"""A commander's flight log to EDSM, with their own key (1.204). Off unless
switched on, and nothing goes without a key.

What goes: where the ship jumps and docks, and what its scanners find, as the
game writes those lines. Not credits, cargo, ranks, missions, materials, chat
or anything about a find in EDSMT.

EDSM's own rules for software, followed here:

- the lines go as the game wrote them, with only the state EDSM asks for
  added (the names that begin with an underscore);
- its list of events it does not want is asked for once a session, and
  nothing on it is sent; until the list has come, nothing goes at all;
- the live game only: a legacy or a beta client sends nothing;
- in another commander's crew nothing is sent;
- lines go in batches, never more than one request in BATCH_S;
- told the name or key is wrong, or this version may not send, it stops until
  the settings change or EDSMT restarts.

Only what the game writes while EDSMT runs is sent, never an old journal. The
key goes to EDSM over HTTPS and nowhere else, and is never in a message here.
Plain functions, a Tracker the journal reader feeds, and an Outbox.
"""
import calendar
import json
import re
import time
import urllib.request

import certstore as CS
import redirects as RD

TAG = "edsm"
DISCARD_TAG = "edsm-discard"
SETTING = "edsm_enabled"
KEY_SETTING = "edsm_api_key"
URL = "https://www.edsm.net/api-journal-v1"
DISCARD_URL = URL + "/discard"
SOFTWARE = "EDSMT"
FRESH_S = 300.0
BATCH_S = 30.0
BATCH_MOST = 50
RETRY_S = 120.0
MAX_TRIES = 5
MOST = 500
NOTICE = ("Your jumps, docks and scans go to your EDSM flight log as you play, with "
          "your CMDR name. Whether others can see it is set on EDSM. No credits, "
          "cargo, finds or chat.")

SENT = frozenset(("FSDJump", "CarrierJump", "Location", "Docked", "Scan",
                  "SAAScanComplete", "FSSDiscoveryScan", "FSSAllBodiesFound"))
WHERE = ("Location", "FSDJump", "CarrierJump")
STATE = frozenset(("Fileheader", "LoadGame", "Commander", "Undocked", "Loadout",
                   "JoinACrew", "QuitACrew"))
EVENTS = SENT | STATE

STOP_WORDS = {
    201: "EDSM did not get your CMDR name",
    202: "EDSM did not get your API key",
    203: "EDSM does not know that CMDR name and API key together. Check the key in "
         "Settings > Sharing",
    204: "EDSM would not take this version of EDSMT",
    205: "EDSM would not take this version of EDSMT",
    207: "EDSM could not tell which version of the game this is",
    208: "EDSM takes the live game only"}


def _epoch(text):
    try:
        return float(calendar.timegm(time.strptime(str(text), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def live_game(version, build):
    """The live galaxy, and not a beta."""
    found = re.match(r"\s*(\d+)\.", str(version or ""))
    words = ("%s %s" % (version or "", build or "")).lower()
    return bool(found) and int(found.group(1)) >= 4 and "beta" not in words and "alpha" not in words


class Tracker:
    """Fed the events of EVENTS in order; hands back a line to send, or None."""

    def __init__(self):
        self.gameversion = self.gamebuild = self.cmdr = ""
        self.crew = False
        self.address = self.system = self.pos = None
        self.market = self.station = self.ship = None

    def see(self, event, now=None):
        name = event.get("event") if isinstance(event, dict) else None
        if name == "Fileheader":
            self.gameversion = str(event.get("gameversion") or "")
            self.gamebuild = str(event.get("build") or "")
        elif name in ("LoadGame", "Commander"):
            cmdr = str(event.get("Commander") or event.get("Name") or "")
            if cmdr and cmdr != self.cmdr:
                self.cmdr = cmdr
                self.address = self.system = self.pos = None
                self.market = self.station = self.ship = None
            if name == "LoadGame":
                self.crew = False
                self.ship = event.get("ShipID", self.ship)
        elif name == "Loadout":
            self.ship = event.get("ShipID", self.ship)
        elif name == "JoinACrew":
            self.crew = event.get("Captain") != self.cmdr
        elif name == "QuitACrew":
            self.crew = False
        elif name == "Undocked":
            self.market = self.station = None
        elif name in SENT:
            return self._line(name, event, now)
        return None

    def _line(self, name, event, now):
        if name in WHERE:
            self.address, self.system = event.get("SystemAddress"), event.get("StarSystem")
            self.pos = event.get("StarPos")
            self.market = event.get("MarketID") if event.get("Docked") else None
            self.station = event.get("StationName") if event.get("Docked") else None
        elif name == "Docked":
            self.market, self.station = event.get("MarketID"), event.get("StationName")
        now = time.time() if now is None else now
        when = _epoch(event.get("timestamp"))
        if when is None or abs(now - when) > FRESH_S or self.crew or not self.cmdr \
                or not live_game(self.gameversion, self.gamebuild):
            return None
        line = dict(event)
        # What the line belongs to: left out when a scan names a system other
        # than the last one arrived in.
        same = event.get("SystemAddress") in (None, self.address)
        line.update(_systemAddress=self.address if same else None,
                    _systemName=self.system if same else None,
                    _systemCoordinates=self.pos if same else None,
                    _marketId=self.market, _stationName=self.station, _shipId=self.ship)
        return {"cmdr": self.cmdr, "gameversion": self.gameversion,
                "gamebuild": self.gamebuild, "line": line}


class Outbox:
    """Lines waiting to go, oldest first, in batches of one commander's."""

    def __init__(self):
        self.items, self.busy = [], None
        self.discard = None            # EDSM's list, once it has come
        self.next_at = self.ask_at = 0.0
        self.tries = self.sent = 0
        self.stopped = ""

    def add(self, item):
        if not item or self.stopped or (
                self.discard is not None and item["line"].get("event") in self.discard):
            return False
        self.items.append(item)
        del self.items[:-MOST]
        return True

    def restart(self):
        """The settings changed: whatever stopped it may be put right."""
        self.stopped, self.tries, self.next_at = "", 0, 0.0

    def clear(self):
        self.items = []

    def wants_list(self, now):
        """True when EDSM's list should be asked for now."""
        if self.discard is not None or self.stopped or not self.items or now < self.ask_at:
            return False
        self.ask_at = now + RETRY_S
        return True

    def take_list(self, text):
        """EDSM's answer to that: True when it is a list."""
        try:
            found = json.loads(text or "")
        except (TypeError, ValueError):
            return False
        if not isinstance(found, list) or not found:
            return False
        self.discard = frozenset(str(name) for name in found)
        self.items = [i for i in self.items if i["line"].get("event") not in self.discard]
        return True

    def take(self, now):
        """The next batch, or None when there is none or it is not time."""
        if self.busy or self.stopped or self.discard is None or not self.items or now < self.next_at:
            return None
        first = self.items[0]
        same = ("cmdr", "gameversion", "gamebuild")
        batch = []
        while self.items and len(batch) < BATCH_MOST \
                and all(self.items[0][k] == first[k] for k in same):
            batch.append(self.items.pop(0))
        self.busy = batch
        self.next_at = now + BATCH_S
        return batch

    def result(self, code, now):
        """What came of the batch: "sent", "drop", "retry" or "stop". `code` is
        EDSM's own number, or 0 when there was no answer."""
        batch, self.busy = self.busy or [], None
        if 100 <= code < 200:
            self.sent += len(batch)
            self.tries = 0
            return "sent"
        if code in STOP_WORDS:
            self.stopped = STOP_WORDS[code]
            self.items = []
            return "stop"
        if code and code < 500:
            self.tries = 0
            return "drop"
        self.tries += 1
        if self.tries < MAX_TRIES:
            self.items = (batch + self.items)[-MOST:]
            self.next_at = now + RETRY_S * self.tries
            return "retry"
        self.tries = 0
        self.next_at = now + RETRY_S * MAX_TRIES
        return "drop"


def body_of(batch, key, version):
    """The request for one batch, as EDSM takes it."""
    first = batch[0]
    return {"commanderName": first["cmdr"], "apiKey": str(key or ""),
            "fromSoftware": SOFTWARE, "fromSoftwareVersion": str(version or ""),
            "fromGameVersion": first["gameversion"], "fromGameBuild": first["gamebuild"],
            "message": [item["line"] for item in batch]}


def _open(request, timeout=30.0):
    return urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=CS.context()), RD.KeepPost()).open(request, timeout=timeout)


def upload(body, opener=None):
    """POST one batch: EDSM's own number, 0 when there was no answer worth
    the name. Never raises, and says nothing that could hold the key."""
    request = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"), method="POST")
    request.add_header("Content-Type", "application/json")
    request.add_header("User-Agent", "%s/%s" % (SOFTWARE, body.get("fromSoftwareVersion", "")))
    try:
        with (opener or _open)(request) as reply:
            return int(json.loads(reply.read().decode("utf-8", "replace")).get("msgnum") or 0)
    except (OSError, ValueError, AttributeError, TypeError):
        return 0


def ask_discard(version, opener=None):
    """EDSM's list of events it does not want, as text. Raises OSError."""
    request = urllib.request.Request(DISCARD_URL)
    request.add_header("User-Agent", "%s/%s" % (SOFTWARE, version))
    with (opener or _open)(request) as reply:
        return reply.read().decode("utf-8", "replace")
