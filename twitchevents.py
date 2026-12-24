"""Twitch events for EDSMT (1.204): listening for what happens on the
commander's own channel, such as a channel point reward being redeemed.

Twitch sends these down one connection that EDSMT opens and only ever
listens on. Two small objects do the work, and neither needs a window:

EventSession reads one message at a time and says what to do about it. It
does no reading or sending of its own, so a test can feed it anything.

EventListener owns the connection (wsclient.py), asks Twitch for each
thing to listen for through the signed-in Client, and hands back what
arrived. step() does a little and returns, so the app's worker can call
it every few seconds. It never sends anything down the connection: the
service closes one that talks to it.

Built against Twitch's own pages (see DOCS), read on 22 Dec 2026.
"""
import collections
import json
import time

import wsclient
from twitchlink import NotSignedIn, Subscription, own_channel   # noqa: F401

DOCS = {
    "connection": "https://dev.twitch.tv/docs/eventsub/handling-websocket-events/",
    "subscribe": "https://dev.twitch.tv/docs/api/reference/#create-eventsub-subscription",
    "types": "https://dev.twitch.tv/docs/eventsub/eventsub-subscription-types/",
}

KEEPALIVE_ASKED_S = 30          # how often a quiet line says it is still there
WS_URL = "wss://eventsub.wss.twitch.tv/ws?keepalive_timeout_seconds=%d" % KEEPALIVE_ASKED_S
SUBSCRIBE_PATH = "/eventsub/subscriptions"

WELCOME_WAIT_S = 10.0   # a new connection says hello, and must be used, inside this
DEAD_MARGIN_S = 5.0     # grace on top of the keepalive before a line is called dead
SEEN_MAX = 500          # how many message ids are remembered, to drop repeats
RETRY_FIRST_S = 5.0     # the wait before connecting again, doubled each time
RETRY_MAX_S = 300.0
ASK_AGAIN_S = 2.0       # the wait before asking again after no answer
CONNECT_WAIT_S = 10.0
READ_WAIT_S = 0.5       # how long one read waits when nothing is there
READS_A_STEP = 20       # messages read in one step, at most
WELCOME_READS = 6       # empty reads allowed in the step that opens a connection

KINDS = ("session_welcome", "session_keepalive", "notification",
         "session_reconnect", "revocation")

CLOSE_WORDS = {
    4001: "Twitch closed the events line because something was sent down it (4001).",
    4003: "Twitch closed the events line because nothing was being listened for (4003).",
}

class Seen:
    """The last few message ids, so a message sent twice is acted on once."""

    def __init__(self, limit=SEEN_MAX):
        self.order = collections.deque()
        self.ids = set()
        self.limit = limit

    def first(self, message_id):
        """True the first time an id is shown, False after."""
        if message_id in self.ids:
            return False
        self.ids.add(message_id)
        self.order.append(message_id)
        while len(self.order) > self.limit:
            self.ids.discard(self.order.popleft())
        return True

    def __len__(self):
        return len(self.order)


class EventSession:
    """One connection's conversation. feed() takes a message and returns
    what the caller should do, as a list of:

        ("subscribe", session_id)        the hello: ask for what to hear, inside 10 s
        ("event", type, event)           something happened
        ("reconnect", address)           open this address; subscriptions carry over
        ("revoked", type, status)        Twitch has stopped sending this type

    Anything it does not understand gives an empty list and never raises."""

    def __init__(self, clock=time.time, seen=None):
        self.clock = clock
        self.seen = seen if seen is not None else Seen()
        self.session_id = ""
        self.keepalive = WELCOME_WAIT_S
        self.welcomed_at = None
        self.last = clock()

    def feed(self, message):
        if isinstance(message, (bytes, bytearray)):
            message = bytes(message).decode("utf-8", "replace")
        if isinstance(message, str):
            try:
                message = json.loads(message)
            except ValueError:
                return []
        if not isinstance(message, dict):
            return []
        meta, payload = message.get("metadata"), message.get("payload")
        meta = meta if isinstance(meta, dict) else {}
        payload = payload if isinstance(payload, dict) else {}
        kind = meta.get("message_type")
        if kind not in KINDS:
            return []
        now = self.clock()
        self.last = now
        session = payload.get("session")
        session = session if isinstance(session, dict) else {}
        subscription = payload.get("subscription")
        subscription = subscription if isinstance(subscription, dict) else {}
        if kind == "session_welcome":
            session_id = session.get("id")
            if not isinstance(session_id, str) or not session_id:
                return []
            self.session_id = session_id
            self.welcomed_at = now
            try:
                seconds = float(session.get("keepalive_timeout_seconds") or 0)
            except (TypeError, ValueError):
                seconds = 0.0
            if seconds > 0:
                self.keepalive = seconds
            return [("subscribe", session_id)]
        if kind == "session_keepalive":
            return []
        if kind == "session_reconnect":
            address = session.get("reconnect_url")
            return [("reconnect", address)] if isinstance(address, str) and address else []
        message_id = meta.get("message_id")
        if isinstance(message_id, str) and message_id and not self.seen.first(message_id):
            return []
        if kind == "revocation":
            return [("revoked", str(subscription.get("type") or ""),
                     str(subscription.get("status") or ""))]
        event = payload.get("event")
        name = meta.get("subscription_type") or subscription.get("type")
        if not isinstance(event, dict) or not isinstance(name, str) or not name:
            return []
        return [("event", name, event)]

    def dead(self, now=None):
        """True when nothing has arrived for longer than the line's keepalive
        and a little more: the connection is lost, whatever it looks like."""
        now = self.clock() if now is None else now
        return now - self.last > self.keepalive + DEAD_MARGIN_S

    def subscribe_overdue(self, now=None):
        """True once the 10 s after the hello have gone."""
        if self.welcomed_at is None:
            return False
        now = self.clock() if now is None else now
        return now - self.welcomed_at > WELCOME_WAIT_S


def same_service(base, address):
    """Whether an address Twitch names to move to is one to trust: the same
    kind of connection, and the same host or another of Twitch's own."""
    try:
        here, there = wsclient.split_url(base), wsclient.split_url(address)
    except wsclient.WsError:
        return False
    if here[0] != there[0]:
        return False
    if here[1] == there[1]:
        return True
    return here[1].endswith(".twitch.tv") and there[1].endswith(".twitch.tv")


def _open_client(address):
    return wsclient.WsClient(address, timeout=CONNECT_WAIT_S)


class EventListener:
    """Keeps one connection open and listens. `wanted` is a function giving
    the Subscriptions to hold now, so a switch takes effect at the next
    step. step() returns [(type, event), ...]; take_notes() gives the plain
    lines worth telling the commander. `stopped` is why it gave up, when
    Twitch refuses the sign-in or everything asked for."""

    def __init__(self, client, wanted, ws_factory=None, url=WS_URL, clock=time.time,
                 read_wait=READ_WAIT_S):
        self.client = client
        self.wanted = wanted
        self.ws_factory = ws_factory or _open_client
        self.url = url
        self.clock = clock
        self.read_wait = read_wait
        self.seen = Seen()
        self.ws = None
        self.session = None
        self.fresh = None            # the connection being moved to
        self.fresh_session = None
        self.held = {}               # type -> Twitch's id for the subscription
        self.refused = {}            # type -> why Twitch will not send it
        self.ask_at = {}             # type -> when to ask again
        self.wait = RETRY_FIRST_S
        self.next_try = 0.0
        self.stopped = ""
        self.notes = []
        self.connects = 0

    # -- what the caller sees ----------------------------------------------

    @property
    def listening(self):
        return self.ws is not None and bool(self.held)

    def take_notes(self):
        notes, self.notes = self.notes, []
        return notes

    def step(self):
        """A little work: connect if it is time, read what has arrived, ask
        for what is wanted. Never raises."""
        events = []
        if self.stopped:
            return events
        try:
            self._step(events)
        except Exception as exc:                 # noqa: BLE001 - never raises
            self.notes.append("The Twitch events line had a problem (%s)." % type(exc).__name__)
            self._lost()
        return events

    def close(self):
        """Hang up. Twitch forgets what was asked for with the connection."""
        for ws in (self.ws, self.fresh):
            self._hang_up(ws)
        self.ws = self.session = self.fresh = self.fresh_session = None
        self.held = {}

    # -- the steps -----------------------------------------------------------

    def _step(self, events):
        if self.ws is None:
            if self.clock() < self.next_try:
                return
            if not self._open():
                return
        if self.fresh is not None:
            self._handover(events)
        self._read(events)
        if self.ws is None or self.stopped:
            return
        now = self.clock()
        if self.session.dead(now):
            self._lost()
            return
        self._subscriptions(now)

    def _connect(self, address):
        ws = self.ws_factory(address)
        ws.connect()
        sock = getattr(ws, "sock", None)
        if sock is not None:
            sock.settimeout(self.read_wait)
        self.connects += 1
        return ws

    def _open(self):
        try:
            self.ws = self._connect(self.url)
        except (wsclient.WsError, OSError):
            self.ws = None
            self._later()
            return False
        self.session = EventSession(self.clock, self.seen)
        self.held = {}
        self.ask_at = {}
        return True

    def _later(self):
        self.next_try = self.clock() + self.wait
        self.wait = min(self.wait * 2, RETRY_MAX_S)

    @staticmethod
    def _hang_up(ws):
        if ws is not None:
            try:
                ws.close()
            except (wsclient.WsError, OSError):
                pass

    def _lost(self):
        """The line is gone or no use: hang up and try the ordinary address
        again after a wait that grows."""
        self.close()
        self._later()

    def _stop(self, why):
        self.close()
        self.stopped = why
        self.notes.append(why)

    def _read(self, events):
        empty = 0
        for _ in range(READS_A_STEP + WELCOME_READS):
            try:
                text = self.ws.read()
            except wsclient.WsClosed as exc:
                self._closed(exc.code)
                return
            except (wsclient.WsError, OSError):
                self._lost()
                return
            if text is None:
                empty += 1
                if self.session.session_id or empty >= WELCOME_READS:
                    return
                continue
            for action in self.session.feed(text):
                self._act(action, events)
                if self.ws is None or self.stopped:
                    return

    def _closed(self, code):
        words = CLOSE_WORDS.get(code)
        if words:
            self.notes.append(words)
        self.ws = None
        if self.fresh is not None:
            # The old line went before the new one said hello: carry on there.
            self.ws, self.session = self.fresh, self.fresh_session
            self.fresh = self.fresh_session = None
            return
        self._lost()

    def _act(self, action, events):
        kind = action[0]
        if kind == "subscribe":
            self._subscriptions(self.clock())
        elif kind == "event":
            events.append((action[1], action[2]))
        elif kind == "reconnect":
            self._move(action[1])
        elif kind == "revoked":
            self.held.pop(action[1], None)
            self.refused[action[1]] = action[2] or "revoked"
            self.notes.append("Twitch has stopped sending %s (%s)." % (action[1], action[2] or "revoked"))

    # -- moving to a new address when Twitch asks ---------------------------

    def _move(self, address):
        if self.fresh is not None or not same_service(self.url, address):
            return
        try:
            self.fresh = self._connect(address)
        except (wsclient.WsError, OSError):
            self.fresh = None
            return
        self.fresh_session = EventSession(self.clock, self.seen)

    def _handover(self, events):
        """Read the new line until it says hello, then close the old one.
        What was asked for carries over, so nothing is asked again."""
        for _ in range(READS_A_STEP):
            try:
                text = self.fresh.read()
            except (wsclient.WsError, OSError):
                self._hang_up(self.fresh)
                self.fresh = self.fresh_session = None
                return
            if text is None:
                break
            for action in self.fresh_session.feed(text):
                if action[0] == "event":
                    events.append((action[1], action[2]))
                elif action[0] == "subscribe":
                    self._hang_up(self.ws)
                    self.ws, self.session = self.fresh, self.fresh_session
                    self.fresh = self.fresh_session = None
                    return
        if self.fresh_session.dead():
            self._hang_up(self.fresh)
            self.fresh = self.fresh_session = None

    # -- asking Twitch for what to hear -------------------------------------

    def _subscriptions(self, now):
        if not self.session or not self.session.session_id:
            return
        wanted = list(self.wanted() or ())
        names = set(sub.type for sub in wanted)
        for name in [n for n in self.held if n not in names]:
            self._unsubscribe(name)
        for sub in wanted:
            if sub.type in self.held or sub.type in self.refused:
                continue
            if now < self.ask_at.get(sub.type, 0.0):
                continue
            self._subscribe(sub, now)
            if self.stopped:
                return
        if self.held:
            return
        if not [sub for sub in wanted if sub.type not in self.refused]:
            self._stop("Twitch events: nothing is being listened for, so the line is closed.")
        elif self.session.subscribe_overdue(now):
            self._lost()

    def _subscribe(self, sub, now):
        body = {"type": sub.type, "version": sub.version,
                "condition": sub.condition(self.client),
                "transport": {"method": "websocket", "session_id": self.session.session_id}}
        try:
            status, data = self.client.call("POST", SUBSCRIBE_PATH, body=body, scope=sub.scope)
        except NotSignedIn as exc:
            if not self.client.signed_in:
                self._stop(str(exc))
            else:
                self.refused[sub.type] = "scope"
                self.notes.append(str(exc))
            return
        if status in (200, 202, 409):
            rows = data.get("data") if isinstance(data, dict) else None
            row = rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else {}
            self.held[sub.type] = str(row.get("id") or "")
            self.wait = RETRY_FIRST_S
        elif status == 401:
            self._stop("Twitch refused the sign-in for events. Sign in to Twitch again in Settings.")
        elif status in (400, 403):
            self.refused[sub.type] = str(status)
            self.notes.append("Twitch answered %d when asked to send %s, so that is left out."
                              % (status, sub.type))
        else:
            self.ask_at[sub.type] = now + ASK_AGAIN_S

    def _unsubscribe(self, name):
        sub_id = self.held.pop(name, "")
        if not sub_id:
            return
        try:
            self.client.call("DELETE", SUBSCRIBE_PATH, query={"id": sub_id})
        except NotSignedIn:
            pass
