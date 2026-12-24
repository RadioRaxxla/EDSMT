"""Twitch alerts on a page for OBS (1.204).

A follow, a sub, gifted subs, a resub, a cheer or a raid becomes a small card
on a page of its own for an OBS Browser Source, with fixed words and the
name. Each kind has a switch of its own, all off. streamout.py serves the
page on this PC only; the app hands over an AlertQueue while any switch is on.

    /alerts        the page
    /alerts.json   what it shows now

A name is letters, digits and spaces, 25 characters at most. A viewer's
message is never taken from the notification. Names of systems and bodies are
hidden by whatever the app hands in as `hide`, its streamer mode rule.
No window code.
"""
import json
import threading
import time
import uuid

import twitchlink as TW

# The kinds, in the order Settings lists them: the switch, its label there,
# the heading on the card and the words. {n} is the number, {s} its plural.
KINDS = {
    "follow": {"key": "stream_alert_follow", "label": "Follows", "card": "Follow",
               "words": "{name} has joined the crew"},
    "sub": {"key": "stream_alert_sub", "label": "Subs", "card": "Sub",
            "words": "{name} subscribed"},
    "gift": {"key": "stream_alert_gift", "label": "Gifted subs", "card": "Gifted subs",
             "words": "{name} gifted {n} sub{s}"},
    "resub": {"key": "stream_alert_resub", "label": "Resubs", "card": "Resub",
              "words": "{name} resubscribed"},
    "cheer": {"key": "stream_alert_cheer", "label": "Cheers", "card": "Cheer",
              "words": "{name} cheered {n} bit{s}"},
    "raid": {"key": "stream_alert_raid", "label": "Raids", "card": "Raid",
             "words": "{name} raided with {n}"},
}
# The name for a viewer who gave none.
NOBODY = "Someone"
NAME_MAX = 25

# How many may wait their turn behind the one showing; the oldest goes.
MAX_WAITING = 4
# The quiet between one alert and the next.
GAP_S = 1.0
# How long one stays up: longer for more words, within these.
SHOW_MIN_S, SHOW_MAX_S = 5, 14
WORDS_PER_S = 2.5


def safe_name(name):
    """A viewer's name fit to show and to say: letters, digits and single
    spaces, at most NAME_MAX. "" when nothing is left."""
    kept = "".join(c if c.isalnum() else " " for c in str(name or ""))
    return TW.clean(kept, NAME_MAX)


def words_for(kind, name, amount=None):
    """The card's words for one alert, or "" for a kind there is none of or
    a number that is missing."""
    about = KINDS.get(kind)
    if about is None:
        return ""
    number = 0
    if "{n}" in about["words"]:
        try:
            number = int(amount)
        except (TypeError, ValueError, OverflowError):
            return ""
        if number < (0 if kind == "raid" else 1):
            return ""
    return about["words"].format(name=safe_name(name) or NOBODY, n="{:,}".format(number),
                                 s="" if number == 1 else "s")


def from_event(subscription_type, event):
    """(kind, name, amount) for a Twitch EventSub notification, or None for
    one that is not an alert. Only the name and the number are read."""
    if not isinstance(event, dict):
        return None
    name = NOBODY if event.get("is_anonymous") else event.get("user_name")
    if subscription_type == "channel.follow":
        return ("follow", name, None)
    if subscription_type == "channel.subscribe":
        # A gifted sub is told by the gift's own notification.
        return None if event.get("is_gift") else ("sub", name, None)
    if subscription_type == "channel.subscription.gift":
        return ("gift", name, event.get("total"))
    if subscription_type == "channel.subscription.message":
        return ("resub", name, None)
    if subscription_type == "channel.cheer":
        return ("cheer", name, event.get("bits"))
    if subscription_type == "channel.raid":
        return ("raid", event.get("from_broadcaster_user_name"), event.get("viewers"))
    return None


def any_on(settings):
    """True when any kind of alert is switched on."""
    settings = settings or {}
    return any(settings.get(about["key"]) for about in KINDS.values())


def show_seconds(words):
    """How long to show a card: the time to say it and a little over."""
    return min(SHOW_MAX_S, max(SHOW_MIN_S, len(str(words).split()) / WORDS_PER_S + 2.5))


class AlertQueue:
    """The alerts, each with its turn. The app's thread puts them in and the
    server's threads read them. `clock` is a steady clock in seconds;
    `switched_on(setting key)` says whether a kind is wanted (none, without
    it); `hide(text)` is streamer mode's rule."""

    def __init__(self, clock=time.monotonic, switched_on=None, hide=None):
        self.clock = clock
        self.switched_on = switched_on or (lambda _key: False)
        self.hide = hide
        self.colours = {}
        # Told apart from the last run's, whose numbers started at 1 too.
        self.run = uuid.uuid4().hex[:12]
        self._items = []
        self._serial = 0
        self._lock = threading.Lock()

    def add(self, kind, name, amount=None):
        """Something happened on the channel. True when it goes on the page."""
        words = words_for(kind, name, amount)
        if not words or not self.switched_on(KINDS[kind]["key"]):
            return False
        try:
            if self.hide is not None:
                words = str(self.hide(words))
        except Exception:
            return False        # words that cannot be checked are not shown
        with self._lock:
            now = self.clock()
            self._serial += 1
            self._items.append({"id": self._serial, "kind": KINDS[kind]["card"], "text": words,
                                "start": now, "show": show_seconds(words), "said": False})
            self._schedule(now)
        return True

    def _schedule(self, now):
        """Give every alert still waiting its turn, and keep the handful."""
        begun = [a for a in self._items[:-1] if a["start"] <= now]
        waiting = [a for a in self._items if a not in begun][-MAX_WAITING:]
        free = begun[-1]["start"] + begun[-1]["show"] + GAP_S if begun else now
        for alert in waiting:
            alert["start"] = max(now, free)
            free = alert["start"] + alert["show"] + GAP_S
        self._items = begun[-2:] + waiting

    def _showing(self, now):
        return [a for a in self._items if a["start"] <= now < a["start"] + a["show"]]

    def listing(self):
        """What /alerts.json says: the alerts whose turn it is now."""
        with self._lock:
            now = self.clock()
            alerts = [{"id": a["id"], "kind": a["kind"], "text": a["text"],
                       "show_ms": int(a["show"] * 1000),
                       "left_ms": int((a["start"] + a["show"] - now) * 1000)}
                      for a in self._showing(now)]
        return {"run": self.run, "colours": dict(self.colours), "alerts": alerts}

    def due_to_speak(self):
        """The words of each alert whose turn has come, once each."""
        with self._lock:
            fresh = [a for a in self._showing(self.clock()) if not a["said"]]
            for alert in fresh:
                alert["said"] = True
            return [a["text"] for a in fresh]


# -- what the server answers -------------------------------------------------

def respond(path, queue, wear):
    """(content type, bytes) for /alerts or /alerts.json. `queue` is None
    while every switch is off; `wear` puts the page in the one look every
    stream page has (streamout.py)."""
    if path == "/alerts":
        return "text/html; charset=utf-8", wear(PAGE).encode("utf-8")
    said = queue.listing() if queue is not None else {"run": "", "colours": {}, "alerts": []}
    return "application/json; charset=utf-8", json.dumps(said).encode("utf-8")


PAGE = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EDSMT - alerts</title>
<style>
/*LOOK*/
html, body { margin: 0; padding: 0; background: transparent; overflow: hidden; }
body { font-family: var(--words);
       line-height: 1.3; color: var(--text); text-shadow: 0 0 3px #000, 0 2px 4px #000; }
#alert { box-sizing: border-box; display: inline-block; min-width: 360px; max-width: calc(100% - 24px);
         margin: 12px; padding: 14px 22px 16px; /*GLASS*/
         border-left: 6px solid var(--orange); border-radius: 4px; transition: opacity 0.5s;
         overflow-wrap: anywhere; }
#alert.gone { opacity: 0; }
#kind { font-size: 22px; font-weight: bold; color: var(--orange); letter-spacing: 1px;
        text-transform: uppercase; }
#words { font-size: 34px; }
</style>
</head>
<body>
<div id="alert" class="gone"><div id="kind"></div><div id="words"></div></div>
<script>
(function () {
  var box = document.getElementById("alert");
  var kind = document.getElementById("kind");
  var words = document.getElementById("words");
  var run = null, last = 0, until = 0;
  function wash(hex, alpha) {
    var n = parseInt(hex.slice(1), 16);
    return "rgba(" + (n >> 16 & 255) + ", " + (n >> 8 & 255) + ", " + (n & 255) + ", " + alpha + ")";
  }
  function paint(said) {
    var colours = said.colours || {}, sheet = document.documentElement.style, key;
    for (key in colours) {
      if (/^#[0-9a-f]{6}$/.test(colours[key])) { sheet.setProperty("--" + key, colours[key]); }
    }
    if (/^#[0-9a-f]{6}$/.test(colours.void || "")) { sheet.setProperty("--panel", wash(colours.void, 0.78)); }
    if (/^#[0-9a-f]{6}$/.test(colours.dim || "")) {
      sheet.setProperty("--edge", wash(colours.dim, 0.5));
      sheet.setProperty("--grid", wash(colours.dim, 0.1));
    }
    if (said.run !== run) { run = said.run; last = 0; }
    (said.alerts || []).forEach(function (alert) {
      if (alert.id <= last) { return; }
      last = alert.id;
      kind.textContent = alert.kind;
      words.textContent = alert.text;
      until = Date.now() + alert.left_ms;
    });
  }
  function ask() {
    fetch("alerts.json", { cache: "no-store" })
      .then(function (answer) { if (!answer.ok) { throw new Error(answer.status); } return answer.json(); })
      .then(paint)
      .catch(function () {})
      .then(function () { box.className = Date.now() < until ? "" : "gone"; setTimeout(ask, 500); });
  }
  ask();
}());
</script>
</body>
</html>
"""
