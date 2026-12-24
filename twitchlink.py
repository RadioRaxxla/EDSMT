"""Twitch for EDSMT (1.204): stream markers and clips on finds, chat
commands, "live and mining" and record posts, predictions, and telling a
paid sub from Prime.

Every feature has its own switch and every switch is off. EDSMT's own
Twitch application id is built in (CLIENT_ID): it is a public application,
so the id is not a secret and there is no secret to keep. Signing in uses
Twitch's device code grant: Twitch's own page opens in the browser, the
commander approves there, and EDSMT never sees a password. The tokens live
in a file of their own in the data folder, like the install key, never in
settings.json, a log or a support bundle. Scopes are asked only for the
features that are switched on. Signing out asks Twitch to revoke the token.

All of the network sits behind two small objects a test can replace: a
transport (one call, one answer) and an IRC connection (lines in, lines
out). Nothing in this module needs a window.

Each call was built against Twitch's own pages (see DOCS), read on
21 Dec 2026.
"""
import collections
import json
import math
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

TAG = "twitch"
TOKEN_FILE = "twitch.token"
SUBS_FILE = "twitch_subs.json"
REWARDS_FILE = "twitch_rewards.json"

ID_BASE = "https://id.twitch.tv/oauth2"
API_BASE = "https://api.twitch.tv/helix"
IRC_HOST = "irc.chat.twitch.tv"
IRC_PORT = 6697          # TLS; the plain port is not used

# EDSMT's own Twitch application: a public one, so this id is all there is.
# Twitch shows its name on the page where the commander approves.
CLIENT_ID = "basp79n8atllehd24lxwpiwx2znbrd"
# Where a commander approves a sign-in when Twitch's answer names no page.
ACTIVATE_PAGE = "https://www.twitch.tv/activate"

# The page each call was built against.
DOCS = {
    "device_code": "https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/ (Device Code Grant Flow)",
    "refresh": "https://dev.twitch.tv/docs/authentication/refresh-tokens/",
    "validate": "https://dev.twitch.tv/docs/authentication/validate-tokens/",
    "revoke": "https://dev.twitch.tv/docs/authentication/revoke-tokens/",
    "get_streams": "https://dev.twitch.tv/docs/api/reference/streams (Get Streams)",
    "modify_channel": "https://dev.twitch.tv/docs/api/reference/channels (Modify Channel Information)",
    "scopes": "https://dev.twitch.tv/docs/authentication/scopes/",
    "create_stream_marker": "https://dev.twitch.tv/docs/api/reference/streams (Create Stream Marker)",
    "create_clip": "https://dev.twitch.tv/docs/api/reference/clips (Create Clip)",
    "create_prediction": "https://dev.twitch.tv/docs/api/reference/predictions (Create Prediction)",
    "end_prediction": "https://dev.twitch.tv/docs/api/reference/predictions (End Prediction)",
    "create_poll": "https://dev.twitch.tv/docs/api/reference/polls (Create Poll)",
    "end_poll": "https://dev.twitch.tv/docs/api/reference/polls (End Poll)",
    "get_games": "https://dev.twitch.tv/docs/api/reference/games (Get Games)",
    "send_chat_message": "https://dev.twitch.tv/docs/api/reference/chat (Send Chat Message)",
    "get_users": "https://dev.twitch.tv/docs/api/reference/users (Get Users)",
    "irc": "https://dev.twitch.tv/docs/chat/irc/ (connect, CAP REQ, PING/PONG, USERNOTICE tags)",
    "events": "https://dev.twitch.tv/docs/eventsub/handling-websocket-events/",
    "redemption": "https://dev.twitch.tv/docs/eventsub/eventsub-subscription-types/ (Channel Points Custom Reward Redemption Add)",
    "custom_rewards": "https://dev.twitch.tv/docs/api/reference/channel-points (Create, Get, Update and Delete Custom Reward)",
    "redemption_status": "https://dev.twitch.tv/docs/api/reference/channel-points (Update Redemption Status)",
}

# One entry for each switch: its setting, what it needs from Twitch, its name.
FEATURES = {
    "markers": {"setting": "twitch_markers", "scopes": ("channel:manage:broadcast",),
                "label": "Stream markers on finds"},
    "clips": {"setting": "twitch_clips", "scopes": ("clips:edit",),
              "label": "Clips of finds"},
    "mark_record": {"setting": "twitch_mark_record", "scopes": ("channel:manage:broadcast",),
                    "label": "Stream marker when I pass a personal record"},
    "mark_rig": {"setting": "twitch_mark_rig", "scopes": ("channel:manage:broadcast",),
                 "label": "Stream marker when a rig is lost"},
    "mark_end": {"setting": "twitch_mark_end", "scopes": ("channel:manage:broadcast",),
                 "label": "Stream marker when a session ends"},
    "clip_record": {"setting": "twitch_clip_record", "scopes": ("clips:edit",),
                    "label": "Clip when I pass a personal record"},
    "chat_commands": {"setting": "twitch_chat_commands",
                      "scopes": ("chat:read", "user:write:chat"),
                      "label": "Answer chat commands"},
    "announce": {"setting": "twitch_announce", "scopes": ("user:write:chat",),
                 "label": "Post when I go live and mining, and my records"},
    "predictions": {"setting": "twitch_predictions",
                    "scopes": ("channel:manage:predictions",),
                    "label": "Predictions from my session"},
    "polls": {"setting": "twitch_polls", "scopes": ("channel:manage:polls",),
              "label": "Polls from my session"},
    "sub_tiers": {"setting": "twitch_sub_tiers", "scopes": ("chat:read",),
                  "label": "Tell a paid sub from Prime"},
    "title": {"setting": "twitch_title", "scopes": ("channel:manage:broadcast",),
              "label": "Set my stream title from the session, when I press the button"},
    "category": {"setting": "twitch_category", "scopes": ("channel:manage:broadcast",),
                 "label": "Set my category to Elite Dangerous with the same button"},
    "rewards": {"setting": "twitch_rewards", "scopes": ("channel:manage:redemptions",),
                "label": "Channel point rewards from my session"},
}

# One thing to listen for on the commander's own channel (twitchevents.py):
# its type and version, a function giving the condition for the signed-in
# commander, the scope it needs, and the feature above it belongs to.
# Or, with no feature, the settings any one of which wants it.
Subscription = collections.namedtuple("Subscription",
                                      "type version condition scope feature settings",
                                      defaults=((),))


def own_channel(client):
    """The condition for an event on the commander's own channel."""
    return {"broadcaster_user_id": client.user_id}


REDEMPTION = Subscription("channel.channel_points_custom_reward_redemption.add", "1",
                          own_channel, "channel:manage:redemptions", "rewards")


def followed(client):
    """The condition for follows: Twitch wants the reader named as well."""
    return {"broadcaster_user_id": client.user_id, "moderator_user_id": client.user_id}


def raided(client):
    """The condition for raids arriving at the commander's channel."""
    return {"to_broadcaster_user_id": client.user_id}


# What the alerts page (streamalerts.py) and crew credit (crewcredit.py)
# listen for, each with the switches that want it. Crew credit counts no
# cheers. A raid needs no permission of its own, only a sign-in.
CREW_SETTING = "twitch_crew_credit"
FOLLOW_SCOPE = "moderator:read:followers"
SUBS_SCOPE = "channel:read:subscriptions"
ALERT_SUBSCRIPTIONS = (
    Subscription("channel.follow", "2", followed, FOLLOW_SCOPE, "",
                 ("stream_alert_follow", CREW_SETTING)),
    Subscription("channel.subscribe", "1", own_channel, SUBS_SCOPE, "",
                 ("stream_alert_sub", CREW_SETTING)),
    Subscription("channel.subscription.gift", "1", own_channel, SUBS_SCOPE, "",
                 ("stream_alert_gift", CREW_SETTING)),
    Subscription("channel.subscription.message", "1", own_channel, SUBS_SCOPE, "",
                 ("stream_alert_resub", CREW_SETTING)),
    Subscription("channel.cheer", "1", own_channel, "bits:read", "", ("stream_alert_cheer",)),
    Subscription("channel.raid", "1", raided, "", "", ("stream_alert_raid", CREW_SETTING)),
)
ALERTS_LABEL = "Twitch alerts and crew credit"
# All that is kept of one of those: a name and a number. What a viewer wrote
# with a cheer or a resub is dropped here, before anything else sees it.
ALERT_FIELDS = ("user_name", "is_anonymous", "is_gift", "total", "bits",
                "from_broadcaster_user_name", "viewers")
# Everything EDSMT can listen for. The Hub asks only for those switched on
# and signed in for, and routes each by its type.
EVENT_SUBSCRIPTIONS = [REDEMPTION] + list(ALERT_SUBSCRIPTIONS)

# The rewards EDSMT knows: a short fixed list. A reward only ever plays a
# spoken line or an effect of EDSMT's own; what a viewer types is never
# read, shown or kept.
REWARDS = (
    {"key": "hello", "title": "Celestia says hello", "setting": "twitch_reward_hello",
     "cost_setting": "twitch_reward_hello_cost", "label": "Reward: Celestia says hello",
     "prompt": "Celestia says hello on stream."},
    {"key": "sonar", "title": "Sonar ping", "setting": "twitch_reward_sonar",
     "cost_setting": "twitch_reward_sonar_cost", "label": "Reward: Sonar ping",
     "prompt": "One ping of the Rhino's sonar on stream."},
    {"key": "horn", "title": "Rhino horn", "setting": "twitch_reward_horn",
     "cost_setting": "twitch_reward_horn_cost", "label": "Reward: Rhino horn",
     "prompt": "Sounds the Rhino's horn on stream."},
)
REWARD_TITLE_MAX = 45     # Twitch's limit for a reward's title
REWARD_SCOPE = "channel:manage:redemptions"
REWARD_PATH = "/channel_points/custom_rewards"
REWARD_COST = 500         # points, until the commander types another
REWARD_COST_MAX = 1000000000   # Twitch's limit
REWARD_COOLDOWN_S = 60    # one redemption of a reward a minute, for the whole channel
REWARD_RETRY_S = 30.0     # the wait before trying Twitch again after no answer
NOT_AFFILIATE = ("Twitch only lets an affiliate or partner channel have channel point "
                 "rewards, so none were made.")


def reward_cost(settings, reward):
    """The points a reward costs: what was typed, kept inside Twitch's
    limits, or the usual cost when it is blank or not a number."""
    raw = str((settings or {}).get(reward["cost_setting"]) or "").replace(",", "").strip()
    try:
        cost = int(float(raw))
    except (TypeError, ValueError, OverflowError):
        return REWARD_COST
    return max(1, min(REWARD_COST_MAX, cost)) if cost >= 1 else REWARD_COST


def rewards_picked(settings):
    """{key: cost} for the rewards switched on, under the main switch."""
    if not feature_on(settings, "rewards"):
        return {}
    return {reward["key"]: reward_cost(settings, reward)
            for reward in REWARDS if (settings or {}).get(reward["setting"])}


class RewardBook:
    """The ids of the rewards EDSMT made on the channel, in a small file
    beside the sign-in: ids only, so EDSMT changes and removes its own
    rewards and never anybody else's."""

    def __init__(self, folder=None):
        self.path = os.path.join(folder, REWARDS_FILE) if folder else None
        self.ids = {}
        keys = set(reward["key"] for reward in REWARDS)
        if self.path:
            try:
                with open(self.path, encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    self.ids = {str(k): str(v) for k, v in data.items() if k in keys and v}
            except (OSError, ValueError, UnicodeDecodeError):
                pass

    def keep(self, key, reward_id):
        self.ids[key] = str(reward_id)
        self._save()

    def forget(self, key):
        if self.ids.pop(key, None) is not None:
            self._save()

    def _save(self):
        if not self.path:
            return
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as out:
                json.dump(self.ids, out)
        except OSError:
            pass


def reward_for(title_or_id, ids=None):
    """The entry of REWARDS a redemption is for, or None. `ids` maps a
    reward's key to the id Twitch gave it; a title is matched whatever its
    capitals."""
    wanted = str(title_or_id or "").strip()
    if not wanted:
        return None
    for reward in REWARDS:
        if (ids or {}).get(reward["key"]) == wanted or reward.get("id") == wanted:
            return reward
    for reward in REWARDS:
        if reward["title"].lower() == wanted.lower():
            return reward
    return None


def redemption(event):
    """What EDSMT keeps of a redemption: which reward, who, and what it
    cost. The viewer's own words are left behind."""
    event = event if isinstance(event, dict) else {}
    reward = event.get("reward")
    reward = reward if isinstance(reward, dict) else {}
    return {"reward_id": str(reward.get("id") or ""),
            "reward_title": clean(reward.get("title"), REWARD_TITLE_MAX),
            "user_name": clean(event.get("user_name") or event.get("user_login")),
            "redemption_id": str(event.get("id") or ""),
            "cost": _num(reward.get("cost"))}

MARKER_GAP_S = 30.0       # one marker at most this often
CLIP_GAP_S = 30.0
CLIP_SECONDS = 30.0       # Twitch's own default, 5 to 60
CHAT_GAP_S = 3.0          # between posts of ours
CHAT_BURST = (15, 30.0)   # at most 15 posts in 30 s (Twitch allows 20)
COMMAND_GAP_S = 10.0      # the same command answered at most this often
VALIDATE_EVERY_S = 3600.0  # Twitch asks apps to validate hourly
LIVE_CHECK_S = 60.0       # whether the stream is live is asked at most this often
NAME_MAX = 25             # cleaned names in a post
MARKER_MAX = 140          # Twitch's limit for a marker's text
PREDICTION_TITLE_MAX = 45
OUTCOME_MAX = 25
POLL_TITLE_MAX = 60
POLL_CHOICE_MAX = 25
ASK_WINDOW_S = 120        # how long viewers have to answer
ASK_WITHIN_S = 3600.0     # the question is about the hour after it is asked
YES, NO = "Yes", "No"
CATEGORY = "Elite Dangerous"


def same_name(one, other):
    """Two category names that differ only in case, spaces or punctuation:
    Twitch answers "Elite Dangerous" with "Elite: Dangerous"."""
    plain = [re.sub(r"[\W_]+", "", str(n or "")).casefold() for n in (one, other)]
    return bool(plain[0]) and plain[0] == plain[1]


CHAT_MAX = 500
TITLE_MAX = 140           # Twitch's limit for a stream title
# The stream title as standard. The parts in braces are filled from the
# session: {doing} {mining} {body} {system} {cmdr} {tonnes}.
TITLE_PATTERN = "Elite Dangerous | {doing} in the Rhino | CMDR {cmdr}"

NO_PREDICTION = ("Twitch would not start it: the channel needs channel points (affiliate or "
                 "partner), and only one prediction can run at a time")
NOT_SET_UP = "Twitch is not set up in this copy of EDSMT."


def approve_page(device):
    """The page to open for a sign-in: the one Twitch's answer names (it
    carries the code, so nothing has to be typed or shown), and only ever a
    page of Twitch's own over https."""
    page = str((device or {}).get("verification_uri") or "")
    try:
        parts = urllib.parse.urlparse(page)
    except ValueError:
        return ACTIVATE_PAGE
    host = (parts.hostname or "").lower()
    if parts.scheme == "https" and (host == "twitch.tv" or host.endswith(".twitch.tv")):
        return page
    return ACTIVATE_PAGE


def sign_in_words(device, opened):
    """What the status line says once Twitch has given a code. With the
    page open there is nothing to type, so the code is not shown; it is
    only when no browser could be opened."""
    if opened:
        return ("Twitch: a Twitch page has opened in your browser. Approve EDSMT there; "
                "EDSMT carries on by itself once you have.")
    return ("Twitch: open twitch.tv/activate in a browser and enter the code %s. "
            "EDSMT carries on by itself once you have approved it."
            % str((device or {}).get("user_code") or ""))


# -- which scopes the switched-on features need ---------------------------

def feature_on(settings, key):
    return bool((settings or {}).get(FEATURES[key]["setting"]))


def features_on(settings):
    return [key for key in FEATURES if feature_on(settings, key)]


def event_on(settings, sub):
    """Whether a switch that is on wants this subscription."""
    if sub.feature:
        return feature_on(settings, sub.feature)
    return any((settings or {}).get(key) for key in sub.settings)


def anything_on(settings):
    """Whether any switch that needs the Twitch sign-in is on: a feature, a
    kind of alert, or crew credit."""
    return bool(features_on(settings)) or any(event_on(settings, sub) for sub in ALERT_SUBSCRIPTIONS)


def scopes_for(settings):
    """The scopes to ask Twitch for: those of what is switched on and no
    others, sorted. Empty when every switch is off."""
    wanted = set()
    for key in features_on(settings):
        wanted.update(FEATURES[key]["scopes"])
    events = [sub for sub in ALERT_SUBSCRIPTIONS if event_on(settings, sub)]
    wanted.update(sub.scope for sub in events if sub.scope)
    if events and not wanted:
        # Raids alone need no permission, but a sign-in cannot ask for none:
        # the smallest of the others is asked for.
        wanted.add(FOLLOW_SCOPE)
    return sorted(wanted)


def missing_scopes(settings, granted):
    """Scopes the switched-on features need that the sign-in lacks."""
    have = set(granted or ())
    return [scope for scope in scopes_for(settings) if scope not in have]


# -- the token file ---------------------------------------------------------

class TokenStore:
    """The tokens, in a file of their own that only this user can read where
    the system allows it. Never in settings.json, never logged."""

    def __init__(self, folder):
        self.folder = folder
        self.path = os.path.join(folder, TOKEN_FILE)

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError, UnicodeDecodeError):
            return {}
        ok = (isinstance(data, dict) and isinstance(data.get("access_token"), str)
              and isinstance(data.get("refresh_token"), str) and data["access_token"])
        return data if ok else {}

    def save(self, data):
        if not (isinstance(data, dict) and data.get("access_token") and data.get("refresh_token")):
            return False
        temp = self.path + ".tmp"
        try:
            os.makedirs(self.folder, exist_ok=True)
            handle = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(handle, "w", encoding="utf-8") as out:
                json.dump(data, out)
            os.replace(temp, self.path)
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
            return True
        except OSError:
            return False

    def clear(self):
        """Sign out: forget the tokens here. (Twitch itself keeps the
        authorisation until it is disconnected on twitch.tv.)"""
        for path in (self.path, self.path + ".tmp"):
            try:
                os.remove(path)
            except OSError:
                pass


# -- the transport: the only thing that touches the network ----------------

class HttpTransport:
    """One request, one answer: (status, text). 0 for no connection."""

    def request(self, method, url, headers=None, body=None, timeout=15):
        req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as reply:
                return reply.status, reply.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            try:
                text = exc.read().decode("utf-8", "replace")
            except OSError:
                text = ""
            return exc.code, text
        except (urllib.error.URLError, OSError, ValueError):
            return 0, ""


def _json(text):
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


class NotSignedIn(Exception):
    """No Twitch application, no sign-in, or a scope the sign-in lacks."""


class Client:
    """Twitch's id and api servers, for one commander."""

    def __init__(self, client_id, store, transport, clock=time.time):
        self.client_id = (client_id or "").strip()
        self.store = store
        self.transport = transport
        self.clock = clock
        self.tokens = store.load() if store else {}
        self.backoff_until = 0.0

    # -- state
    @property
    def configured(self):
        return bool(self.client_id)

    @property
    def signed_in(self):
        return bool(self.tokens.get("access_token"))

    @property
    def login(self):
        return str(self.tokens.get("login") or "")

    @property
    def user_id(self):
        return str(self.tokens.get("user_id") or "")

    @property
    def scopes(self):
        return list(self.tokens.get("scopes") or [])

    def sign_out(self):
        """Forget the sign-in here and ask Twitch to revoke it
        (DOCS["revoke"]). With no connection it is still forgotten here."""
        token = self.tokens.get("access_token")
        self.tokens = {}
        if self.store:
            self.store.clear()
        if token and self.configured and self.transport:
            body = urllib.parse.urlencode({"client_id": self.client_id,
                                           "token": token}).encode("ascii")
            try:
                self.transport.request(
                    "POST", ID_BASE + "/revoke",
                    {"Content-Type": "application/x-www-form-urlencoded"}, body)
            except Exception:                  # noqa: BLE001 - signing out never fails
                pass

    # -- the device code grant (DOCS["device_code"])
    def device_start(self, scopes):
        """Ask Twitch for a code to show the commander. A dict with
        user_code, verification_uri, device_code, interval, expires_in; or
        None (no application id, no scopes, or Twitch said no)."""
        if not self.configured or not scopes:
            return None
        body = urllib.parse.urlencode({"client_id": self.client_id,
                                       "scopes": " ".join(scopes)}).encode("ascii")
        status, text = self.transport.request(
            "POST", ID_BASE + "/device",
            {"Content-Type": "application/x-www-form-urlencoded"}, body)
        data = _json(text)
        if status != 200 or not data.get("device_code") or not data.get("user_code"):
            return None
        data["scopes"] = list(scopes)
        data["started"] = self.clock()
        return data

    def device_poll(self, device):
        """One check whether the commander has entered the code. Returns
        ("ok", None), ("pending", None), ("slow", None), or ("failed",
        why). While the commander has not approved, Twitch answers 400
        with the message "authorization_pending"; a spent code answers
        "invalid device code". Anything else unknown is treated as still
        waiting until the code runs out."""
        if self.clock() - device.get("started", 0) > float(device.get("expires_in") or 1800):
            return "failed", "the code ran out"
        body = urllib.parse.urlencode({
            "client_id": self.client_id,
            "scopes": " ".join(device.get("scopes") or ()),
            "device_code": device.get("device_code", ""),
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}).encode("ascii")
        status, text = self.transport.request(
            "POST", ID_BASE + "/token",
            {"Content-Type": "application/x-www-form-urlencoded"}, body)
        data = _json(text)
        if status == 200 and data.get("access_token") and data.get("refresh_token"):
            self._take(data, device.get("scopes"))
            self.fill_identity()
            return "ok", None
        message = str(data.get("message") or "").lower()
        if "authorization_pending" in message:
            return "pending", None
        if "slow_down" in message:
            return "slow", None
        if "access_denied" in message or "denied" in message:
            return "failed", "it was declined on twitch.tv"
        if "expired" in message or "invalid device code" in message:
            return "failed", "the code ran out"
        if status == 0:
            return "pending", None
        return "pending", None

    def _take(self, data, asked=None):
        scope = data.get("scope")
        if isinstance(scope, str):
            scope = scope.split()
        keep = dict(self.tokens)
        keep.update({"access_token": data["access_token"],
                     "refresh_token": data["refresh_token"],
                     "scopes": list(scope or asked or keep.get("scopes") or []),
                     "obtained": self.clock()})
        self.tokens = keep
        if self.store:
            self.store.save(keep)

    def fill_identity(self):
        """Who signed in (Get Users with no id answers for the token's
        owner). Keeps the id and login with the tokens."""
        status, data = self._plain("GET", API_BASE + "/users")
        rows = data.get("data") if status == 200 else None
        if rows and isinstance(rows[0], dict) and rows[0].get("id"):
            self.tokens["user_id"] = str(rows[0]["id"])
            self.tokens["login"] = str(rows[0].get("login") or "").lower()
            if self.store:
                self.store.save(self.tokens)
            return True
        return False

    # -- refresh and validate
    def refresh(self):
        """A new access token from the refresh token (a public application
        sends no secret). False, and signed out, when Twitch refuses it."""
        refresh = self.tokens.get("refresh_token")
        if not refresh or not self.configured:
            return False
        body = urllib.parse.urlencode({"client_id": self.client_id,
                                       "grant_type": "refresh_token",
                                       "refresh_token": refresh}).encode("ascii")
        status, text = self.transport.request(
            "POST", ID_BASE + "/token",
            {"Content-Type": "application/x-www-form-urlencoded"}, body)
        data = _json(text)
        if status == 200 and data.get("access_token") and data.get("refresh_token"):
            self._take(data)
            return True
        if status in (400, 401):
            self.tokens = {}
            if self.store:
                self.store.clear()
        return False

    def validate(self):
        """The hourly check Twitch asks for. True while the token is good;
        a bad one is refreshed once, else the sign-in is dropped."""
        if not self.signed_in:
            return False
        status, _ = self._plain("GET", ID_BASE + "/validate", auth="OAuth", client_id=False)
        if status == 200:
            return True
        if status == 401:
            return self.refresh()
        return self.signed_in      # no connection: nothing learnt

    # -- calls
    def _plain(self, method, url, query=None, body=None, auth="Bearer", client_id=True):
        headers = {"Authorization": "%s %s" % (auth, self.tokens.get("access_token", ""))}
        if client_id:
            headers["Client-Id"] = self.client_id
        data = None
        if query:
            url += "?" + urllib.parse.urlencode(query)
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        status, text = self.transport.request(method, url, headers, data)
        return status, _json(text)

    def call(self, method, path, query=None, body=None, scope=None):
        """One Helix call as the signed-in commander. (status, data).
        Raises NotSignedIn when not signed in or the scope was never granted.
        A 401 is refreshed and tried once more; 429 pauses further calls."""
        if not self.configured:
            raise NotSignedIn(NOT_SET_UP)
        if not self.signed_in:
            raise NotSignedIn("Sign in to Twitch in Settings first.")
        if scope and scope not in self.scopes:
            raise NotSignedIn("Sign in to Twitch again to allow %s." % scope)
        now = self.clock()
        if now < self.backoff_until:
            return 429, {}
        status, data = self._plain(method, API_BASE + path, query, body)
        if status == 401 and self.refresh():
            status, data = self._plain(method, API_BASE + path, query, body)
        if status == 429:
            self.backoff_until = self.clock() + 30.0
        return status, data


# -- limits -----------------------------------------------------------------

class Gate:
    """At most one of something every `gap` seconds (and optionally no more
    than n in a window)."""

    def __init__(self, gap, burst=None):
        self.gap = gap
        self.burst = burst
        self.last = None
        self.times = []

    def allow(self, now):
        if self.last is not None and now - self.last < self.gap:
            return False
        if self.burst:
            count, window = self.burst
            self.times = [t for t in self.times if now - t < window]
            if len(self.times) >= count:
                return False
        return True

    def note(self, now):
        self.last = now
        if self.burst:
            self.times.append(now)


# -- text -------------------------------------------------------------------

_CTRL = re.compile(r"[\x00-\x1f\x7f]+")


def clean(text, limit=NAME_MAX):
    """A name fit to show in a post: no control characters, no @ or # that
    would ping or tag, one space between words, cut at `limit`."""
    text = _CTRL.sub(" ", str(text or ""))
    text = text.replace("@", "").replace("#", "")
    text = " ".join(text.split())
    return text[:limit].rstrip()


def marker_text(record):
    """What a marker says about a find. The commodity and amount only:
    never a system, body or position (a marker is on the public video)."""
    commodity = clean((record or {}).get("commodity"))
    amount = clean((record or {}).get("amount"), 12)
    rigs = clean((record or {}).get("rigs"), 6)
    bits = ["Find", commodity] if commodity else ["Find"]
    if amount:
        bits.append(amount)
    if rigs:
        bits.append("%s rigs" % rigs)
    return " ".join(bits)[:MARKER_MAX]


# -- the question put to viewers ---------------------------------------------

_QUESTION = re.compile(r"Session total at [\d,]+ t within the hour\?")


def question(target):
    """The one question EDSMT asks, for a prediction or a poll."""
    return "Session total at {:,} t within the hour?".format(int(target))


def our_question(text):
    """Whether a prediction or poll on the channel is one EDSMT asked."""
    return bool(_QUESTION.fullmatch(str(text or "").strip()))


def ask_target(goal_t, have, rate_t_hr):
    """The tonnes to ask about: the session goal while it is still ahead,
    else what this session would reach in an hour at its rate so far, in
    tens. 0 when there is neither to go by."""
    have = max(0, int(have or 0))
    if int(goal_t or 0) > have:
        return int(goal_t)
    rate = float(rate_t_hr or 0)
    if rate < 1:
        return 0
    return int(math.ceil((have + rate) / 10.0) * 10)


def answer_now(asked, session, have, now):
    """The answer to the question asked, from the session: YES once the
    tonnes were there in time (kept in `asked` as "reached"), NO once the
    hour is up without them, None while it is open or when the session it
    was about is not the one to go by."""
    if not asked or not session or asked.get("session") != session:
        return None
    if int(have or 0) >= asked["target"] and now <= asked["until"]:
        asked["reached"] = True
    if asked.get("reached"):
        return YES
    return NO if now > asked["until"] else None


class _Parts(dict):
    """A part of the pattern nobody offers stays as it was typed."""

    def __missing__(self, key):
        return "{" + key + "}"


def title_text(pattern, state):
    """A stream title from the pattern and the stream's state (what a
    stream may see: places are already as streamer mode leaves them).
    Never raises; never longer than Twitch allows."""
    state = state if isinstance(state, dict) else {}
    pattern = str(pattern or "").strip() or TITLE_PATTERN
    name = re.sub(r"(?i)^cmdr\s+", "", str(state.get("cmdr") or "").strip())
    mining = state.get("mining")
    mining = ", ".join(str(m) for m in mining) if isinstance(mining, (list, tuple)) else str(mining or "")
    parts = _Parts(doing=str(state.get("doing") or "") or "Surface mining",
                   mining=mining, body=str(state.get("body") or ""),
                   system=str(state.get("system") or ""), cmdr=name,
                   tonnes="{:,}".format(int(state.get("tonnes_total") or 0)))
    try:
        text = pattern.format_map(parts)
    except (ValueError, IndexError, KeyError, AttributeError, TypeError):
        text = pattern
    text = _CTRL.sub(" ", text)
    text = re.sub(r"(?i)\bcmdr\s+cmdr\b", "CMDR", text)
    return " ".join(text.split())[:TITLE_MAX].strip()


def live_line(cmdr):
    return "CMDR %s is live and mining." % (clean(cmdr, 40) or "a commander")


def record_line(cmdr, what):
    what = clean(what, 120)
    return ("CMDR %s: %s" % (clean(cmdr, 40) or "a commander", what)) if what else ""


# -- chat: parsing, commands, sub tiers ------------------------------------

def _unescape(value):
    return (value.replace("\\s", " ").replace("\\:", ";").replace("\\r", "\r")
            .replace("\\n", "\n").replace("\\\\", "\\"))


def parse_irc(line):
    """One IRC line as {"tags", "prefix", "command", "params", "text"}."""
    tags, prefix = {}, ""
    line = line.rstrip("\r\n")
    if line.startswith("@"):
        raw, _, line = line.partition(" ")
        for pair in raw[1:].split(";"):
            key, _, value = pair.partition("=")
            tags[key] = _unescape(value)
    if line.startswith(":"):
        prefix, _, line = line[1:].partition(" ")
    head, sep, text = line.partition(" :")
    parts = head.split()
    return {"tags": tags, "prefix": prefix, "command": parts[0] if parts else "",
            "params": parts[1:], "text": text if sep else ""}


COMMANDS = ("edsmt", "system", "ship", "rank", "session")


def chat_command(text):
    """The command named by a chat message ("!system" and so on), or None."""
    words = str(text or "").strip().split()
    if not words or not words[0].startswith("!"):
        return None
    word = words[0][1:].lower()
    return word if word in COMMANDS else None


def _num(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def answer(command, status, version=""):
    """The reply to a command, from the live status (nowstatus.build): what
    the stream card already shows, so streamer mode has hidden what it
    hides. Plain text, within a chat message."""
    status = status if isinstance(status, dict) else {}
    ship = status.get("ship") or {}
    session = status.get("session") or {}
    ranks = status.get("ranks") or {}
    if command == "system":
        where = " / ".join(x for x in (status.get("system"), status.get("body")) if x)
        text = "Currently at %s." % where if where else "Not saying where just now."
    elif command == "ship":
        name = " ".join(x for x in (ship.get("type"), ship.get("name") and '"%s"' % ship.get("name")) if x)
        text = "Flying %s." % name if name else "No ship known yet."
    elif command == "rank":
        shown = ", ".join("%s %s" % (key.capitalize(), value)
                          for key, value in ranks.items() if value)
        text = "Ranks: %s." % shown if shown else "No ranks known yet."
    elif command == "session":
        if not session.get("running"):
            text = "No mining session running."
        else:
            text = "Session: %d t mined, %s cr/h, %d min." % (
                _num(session.get("tonnes")), "{:,}".format(_num(session.get("credits_per_hour"))),
                _num(session.get("minutes")))
    elif command == "edsmt":
        text = "Mining with EDSMT%s - the surface mining tool for Elite Dangerous." % (
            " " + version if version else "")
    else:
        return ""
    return text[:CHAT_MAX]


_TIERS = {"1000": "tier1", "2000": "tier2", "3000": "tier3", "prime": "prime"}


def sub_tier(tags):
    """("login", tier) from a sub, resub or subgift notice, where tier is
    "tier1", "tier2", "tier3" or "prime"; None for any other message. Only
    this notice says which; nothing else in chat does."""
    tags = tags or {}
    kind = tags.get("msg-id")
    plan = str(tags.get("msg-param-sub-plan") or "").lower()
    tier = _TIERS.get(plan)
    if tier is None:
        return None
    if kind in ("sub", "resub"):
        who = tags.get("login")
    elif kind == "subgift":
        who = tags.get("msg-param-recipient-user-name") or tags.get("msg-param-recipient-name")
    else:
        return None
    who = str(who or "").lower()
    return (who, tier) if who else None


class SubLedger:
    """The tier last seen in a notice for each login, in a small file.
    Tier 2 and 3 are paid. Tier 1 is only a notice away from being Prime,
    so until one has been seen a login is "unknown", never assumed."""

    def __init__(self, folder=None):
        self.path = os.path.join(folder, SUBS_FILE) if folder else None
        self.seen = {}
        if self.path:
            try:
                with open(self.path, encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    self.seen = {str(k): str(v) for k, v in data.items() if v in _TIERS.values()}
            except (OSError, ValueError, UnicodeDecodeError):
                pass

    def note(self, login, tier):
        if self.seen.get(login) == tier:
            return False
        self.seen[login] = tier
        self._save()
        return True

    def tier(self, login):
        return self.seen.get(str(login).lower(), "unknown")

    def paid(self, login):
        return self.tier(login) in ("tier1", "tier2", "tier3")

    def _save(self):
        if not self.path:
            return
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as out:
                json.dump(self.seen, out)
        except OSError:
            pass


# -- IRC over TLS -----------------------------------------------------------

class IrcSocket:
    """The real connection: TLS to Twitch's chat server. Not used by tests."""

    def __init__(self, host=IRC_HOST, port=IRC_PORT):
        self.host, self.port = host, port
        self.sock = None
        self.buffer = b""

    def connect(self):
        raw = socket.create_connection((self.host, self.port), timeout=10)
        self.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=self.host)
        self.sock.settimeout(1.0)

    def send(self, line):
        self.sock.sendall(line.replace("\r", "").replace("\n", "").encode("utf-8") + b"\r\n")

    def read(self):
        """Complete lines that have arrived; [] if none within a second.
        Raises OSError when the server has closed."""
        try:
            chunk = self.sock.recv(4096)
        except (socket.timeout, ssl.SSLWantReadError):
            chunk = None
        if chunk == b"":
            raise OSError("closed")
        if chunk:
            self.buffer += chunk
        lines = []
        while b"\r\n" in self.buffer:
            line, _, self.buffer = self.buffer.partition(b"\r\n")
            lines.append(line.decode("utf-8", "replace"))
        return lines

    def close(self):
        try:
            if self.sock:
                self.sock.close()
        except OSError:
            pass
        self.sock = None


class ChatSession:
    """Reads the commander's own chat. step() does a little reading and
    returns the parsed messages; it reconnects by itself, not more than once
    every 30 s, and reports a refused login (the token needs refreshing)."""

    def __init__(self, factory, login, token_fn, clock=time.time):
        self.factory = factory
        self.login = login
        self.token_fn = token_fn
        self.clock = clock
        self.conn = None
        self.next_try = 0.0
        self.auth_failed = False

    def step(self):
        now = self.clock()
        if self.conn is None:
            if now < self.next_try:
                return []
            self.next_try = now + 30.0
            try:
                conn = self.factory()
                conn.connect()
                conn.send("PASS oauth:%s" % self.token_fn())
                conn.send("NICK %s" % self.login)
                conn.send("CAP REQ :twitch.tv/tags twitch.tv/commands")
                conn.send("JOIN #%s" % self.login)
                self.conn = conn
            except OSError:
                self.conn = None
                return []
        try:
            lines = self.conn.read()
        except OSError:
            self.close()
            return []
        out = []
        for line in lines:
            msg = parse_irc(line)
            cmd = msg["command"]
            if cmd == "PING":
                try:
                    self.conn.send("PONG :%s" % (msg["text"] or "tmi.twitch.tv"))
                except OSError:
                    self.close()
                    return out
            elif cmd == "RECONNECT":
                self.close()
                return out
            elif cmd == "NOTICE" and "authentication failed" in msg["text"].lower():
                self.auth_failed = True
                self.close()
                return out
            elif cmd in ("PRIVMSG", "USERNOTICE"):
                out.append(msg)
        return out

    def close(self):
        if self.conn is not None:
            try:
                self.conn.close()
            except OSError:
                pass
        self.conn = None


# -- the lot, as the app uses it --------------------------------------------

class Hub:
    """What the app calls. Each method does nothing unless its switch is
    on and Twitch is signed in, never raises, and answers with a small
    dict: {"ok": bool, "what": text, "detail": text} or None when it did
    not apply (switch off, too soon). `settings` is a function returning
    the current settings, so a switch takes effect at once."""

    def __init__(self, settings, client, irc_factory=IrcSocket, clock=time.time, ledger=None,
                 ws_factory=None, events_url=None, on_reward=None, book=None):
        self.settings = settings
        self.client = client
        self.irc_factory = irc_factory
        self.clock = clock
        self.ledger = ledger or SubLedger()
        self.chat = None
        self.marker_gate = Gate(MARKER_GAP_S)
        self.clip_gate = Gate(CLIP_GAP_S)
        self.chat_gate = Gate(CHAT_GAP_S, CHAT_BURST)
        self.command_gates = {}
        self._said_not_set_up = False
        self._validated = None
        self.live_announced = False
        self.prediction = None
        self.poll = None
        self._category_id = ""
        self._live = (None, False)
        self.ws_factory = ws_factory
        self.events_url = events_url
        self.on_reward = on_reward      # called with (reward, what was kept of the redemption)
        self.subscriptions = list(EVENT_SUBSCRIPTIONS)
        self.routes = {REDEMPTION.type: self._redeemed}
        for sub in ALERT_SUBSCRIPTIONS:
            self.routes[sub.type] = lambda event, name=sub.type: self._alerted(name, event)
        self._events_for = None         # who the listener was opened for
        self._rewards_for = None        # whose rewards were last listed
        self.events = None              # the listener, while something is listened for
        self.other_rewards = 0          # redemptions of rewards that are not EDSMT's
        self._scope_told = set()
        self.book = book or RewardBook()   # the rewards EDSMT made on the channel
        self.idle = set()               # features Twitch will not allow this channel
        self._rewards_done = None       # what was last put right at Twitch
        self._rewards_at = 0.0
        self._rewards_listed = False
        self._reward_costs = {}

    # -- gates
    def ready(self, feature):
        """True when the feature may act now. The first time anything is
        switched on with no application id, returns False and leaves one
        quiet line in `note` for the app to show; after that, silence."""
        if not feature_on(self.settings(), feature):
            return False
        if not self.client.configured:
            if not self._said_not_set_up:
                self._said_not_set_up = True
                self.note = NOT_SET_UP
            return False
        return self.client.signed_in

    note = ""

    def take_note(self):
        text, self.note = self.note, ""
        return text

    def _fail(self, what, exc_or_status):
        if isinstance(exc_or_status, NotSignedIn):
            return {"ok": False, "what": what, "detail": str(exc_or_status)}
        return {"ok": False, "what": what, "detail": "Twitch answered %s" % exc_or_status}

    # -- markers and clips
    def on_find(self, record):
        """A find was marked. A marker, and a clip, when switched on. A list
        of results (one for each that applied)."""
        out = []
        now = self.clock()
        try:
            if self.ready("markers") and self.marker_gate.allow(now):
                self.marker_gate.note(now)
                out.append(self.create_marker(marker_text(record)))
            if self.ready("clips") and self.clip_gate.allow(now):
                self.clip_gate.note(now)
                out.append(self.create_clip(clean(marker_text(record), 100)))
        except Exception as exc:                      # noqa: BLE001 - never raises
            out.append({"ok": False, "what": "Twitch", "detail": str(exc)})
        return out

    def create_marker(self, text):
        try:
            status, data = self.client.call(
                "POST", "/streams/markers", body={"user_id": self.client.user_id,
                                                  "description": text[:MARKER_MAX]},
                scope="channel:manage:broadcast")
        except NotSignedIn as exc:
            return self._fail("Stream marker", exc)
        if status == 200:
            return {"ok": True, "what": "Stream marker", "detail": text}
        if status == 400:
            return {"ok": False, "what": "Stream marker",
                    "detail": "not live, or a rerun (Twitch only marks a live stream)",
                    "quiet": True}
        return self._fail("Stream marker", status)

    def create_clip(self, title):
        try:
            status, data = self.client.call(
                "POST", "/clips", query={"broadcaster_id": self.client.user_id,
                                         "title": title[:100], "duration": CLIP_SECONDS},
                scope="clips:edit")
        except NotSignedIn as exc:
            return self._fail("Clip", exc)
        rows = data.get("data") or []
        if status in (200, 202) and rows:
            return {"ok": True, "what": "Clip", "detail": str(rows[0].get("edit_url") or "")}
        if status == 404:
            return {"ok": False, "what": "Clip", "detail": "not live, so nothing to clip",
                    "quiet": True}
        return self._fail("Clip", status)

    # -- chat posts (only with "announce" or "chat commands" on)
    def post(self, text, feature):
        if not text or not self.ready(feature):
            return None
        now = self.clock()
        if not self.chat_gate.allow(now):
            return None
        self.chat_gate.note(now)
        try:
            status, data = self.client.call(
                "POST", "/chat/messages",
                body={"broadcaster_id": self.client.user_id, "sender_id": self.client.user_id,
                      "message": text[:CHAT_MAX]},
                scope="user:write:chat")
        except NotSignedIn as exc:
            return self._fail("Chat post", exc)
        rows = data.get("data") or []
        if status == 200 and rows and rows[0].get("is_sent") is not False:
            return {"ok": True, "what": "Chat post", "detail": text}
        return self._fail("Chat post", status)

    def is_live(self):
        """Whether the commander's own channel is live now (DOCS["get_streams"]:
        an empty list when it is not). Asked at most once a minute; False
        when Twitch cannot be asked."""
        now = self.clock()
        at, live = self._live
        if at is not None and now - at < LIVE_CHECK_S:
            return live
        live = False
        try:
            status, data = self.client.call("GET", "/streams",
                                            query={"user_id": self.client.user_id})
            rows = data.get("data") or []
            live = status == 200 and any(isinstance(r, dict) and r.get("type") == "live"
                                         for r in rows)
        except NotSignedIn:
            live = False
        self._live = (now, live)
        return live

    def announce_live(self, cmdr, mining):
        """"CMDR X is live and mining", once for each time the session
        starts mining; again only after mining has stopped. Only while the
        channel is live: nothing is posted to an empty chat."""
        if not mining:
            self.live_announced = False
            return None
        if self.live_announced:
            return None
        if not self.ready("announce") or not self.is_live():
            return None
        result = self.post(live_line(cmdr), "announce")
        if result is not None and result.get("ok"):
            self.live_announced = True
        return result

    def on_record(self, cmdr, what):
        return self.post(record_line(cmdr, what), "announce")

    def on_moment(self, kinds, text, cmdr="", records=()):
        """Something worth finding again on the video: a record passed, a rig
        lost, a session ended - `kinds` holds which ("record", "rig", "end").
        One marker, a clip for a record and a line in chat for it, each only
        with its switch on and only while the channel is live; otherwise
        nothing is sent or said. The text never holds a place."""
        out = []
        try:
            marks = [kind for kind in kinds if self.ready("mark_" + kind)]
            clip = "record" in kinds and self.ready("clip_record")
            tell = bool(records) and self.ready("announce")
            if not (marks or clip or tell) or not self.is_live():
                return out
            now = self.clock()
            text = clean(text, MARKER_MAX)
            if marks and self.marker_gate.allow(now):
                self.marker_gate.note(now)
                out.append(self.create_marker(text))
            if clip and self.clip_gate.allow(now):
                self.clip_gate.note(now)
                out.append(self.create_clip(clean(text, 100)))
            if tell:
                told = self.on_record(cmdr, "a new record - %s" % "; ".join(records))
                if told:
                    out.append(told)
        except Exception as exc:                      # noqa: BLE001 - never raises
            out.append({"ok": False, "what": "Twitch", "detail": str(exc)})
        return out

    # -- the stream title (only ever on the commander's press)
    def set_title(self, text):
        """Set the stream title (DOCS["modify_channel"]: 204 when done)."""
        text = " ".join(str(text or "").split())[:TITLE_MAX]
        if not text or not self.ready("title"):
            return None
        try:
            status, _ = self.client.call(
                "PATCH", "/channels", query={"broadcaster_id": self.client.user_id},
                body={"title": text}, scope="channel:manage:broadcast")
        except NotSignedIn as exc:
            return self._fail("Stream title", exc)
        if status in (200, 204):
            return {"ok": True, "what": "Stream title", "detail": text}
        return self._fail("Stream title", status)

    def set_category(self, name=CATEGORY):
        """Set the stream's category, looked up by its name
        (DOCS["get_games"], DOCS["modify_channel"])."""
        if not self.ready("category"):
            return None
        what = "Stream category"
        try:
            if not self._category_id:
                status, data = self.client.call("GET", "/games", query={"name": name})
                if status != 200:
                    return self._fail(what, status)
                self._category_id = next(
                    (str(row["id"]) for row in data.get("data") or []
                     if isinstance(row, dict) and row.get("id") and same_name(row.get("name"), name)), "")
                if not self._category_id:
                    return {"ok": False, "what": what,
                            "detail": "Twitch has no category called %s" % name}
            status, _ = self.client.call(
                "PATCH", "/channels", query={"broadcaster_id": self.client.user_id},
                body={"game_id": self._category_id}, scope="channel:manage:broadcast")
        except NotSignedIn as exc:
            return self._fail(what, exc)
        if status in (200, 204):
            return {"ok": True, "what": what, "detail": name}
        return self._fail(what, status)

    # -- predictions (only ever on the commander's press)
    def start_prediction(self, title, outcomes, window_s=120):
        if not self.ready("predictions"):
            return None
        names = [clean(o, OUTCOME_MAX) for o in outcomes if clean(o, OUTCOME_MAX)][:10]
        title = clean(title, PREDICTION_TITLE_MAX)
        if len(names) < 2 or not title:
            return {"ok": False, "what": "Prediction", "detail": "needs a question and two answers"}
        window = max(1, min(1800, int(window_s)))
        try:
            status, data = self.client.call(
                "POST", "/predictions",
                body={"broadcaster_id": self.client.user_id, "title": title,
                      "outcomes": [{"title": n} for n in names], "prediction_window": window},
                scope="channel:manage:predictions")
        except NotSignedIn as exc:
            return self._fail("Prediction", exc)
        rows = data.get("data") or []
        if status == 200 and rows:
            self.prediction = {"id": rows[0].get("id"),
                               "outcomes": {o.get("title"): o.get("id")
                                            for o in rows[0].get("outcomes") or []}}
            return {"ok": True, "what": "Prediction", "detail": title}
        if status == 400:
            return {"ok": False, "what": "Prediction", "detail": NO_PREDICTION}
        return self._fail("Prediction", status)

    def _running(self, path, scope, states):
        """EDSMT's own question still open on the channel, or None: for a
        settle pressed after EDSMT was closed and opened again. One started
        by hand or by another program is never taken up."""
        status, data = self.client.call(
            "GET", path, query={"broadcaster_id": self.client.user_id, "first": 5}, scope=scope)
        for row in (data.get("data") or []) if status == 200 else []:
            if isinstance(row, dict) and row.get("status") in states and our_question(row.get("title")):
                return row
        return None

    def end_prediction(self, winner=None):
        """Resolve with the outcome titled `winner`, or cancel when it is
        None. A winner that is not one of the outcomes changes nothing."""
        if not self.ready("predictions"):
            return None
        scope = "channel:manage:predictions"
        try:
            if not self.prediction:
                row = self._running("/predictions", scope, ("ACTIVE", "LOCKED"))
                if row is None:
                    return {"ok": False, "what": "Prediction", "detail": "none of EDSMT's is running"}
                self.prediction = {"id": row.get("id"),
                                   "outcomes": {o.get("title"): o.get("id")
                                                for o in row.get("outcomes") or []}}
            body = {"broadcaster_id": self.client.user_id, "id": self.prediction["id"]}
            if winner is None:
                body["status"] = "CANCELED"
            else:
                win = self.prediction["outcomes"].get(winner)
                if not win:
                    return {"ok": False, "what": "Prediction",
                            "detail": "%s is not one of its answers" % clean(winner)}
                body.update(status="RESOLVED", winning_outcome_id=win)
            status, _ = self.client.call("PATCH", "/predictions", body=body, scope=scope)
        except NotSignedIn as exc:
            return self._fail("Prediction", exc)
        if status == 200:
            self.prediction = None
            return {"ok": True, "what": "Prediction",
                    "detail": "cancelled" if winner is None else "settled: %s" % clean(winner)}
        if status in (400, 404):
            # Settled or cancelled on Twitch's own page meanwhile.
            self.prediction = None
            return {"ok": False, "what": "Prediction", "detail": "it is no longer running"}
        return self._fail("Prediction", status)

    # -- polls (only ever on the commander's press)
    def start_poll(self, title, choices, seconds=ASK_WINDOW_S):
        """Start a poll (DOCS["create_poll"]). It ends by itself."""
        if not self.ready("polls"):
            return None
        names = [n for n in (clean(c, POLL_CHOICE_MAX) for c in choices) if n][:5]
        title = clean(title, POLL_TITLE_MAX)
        if len(names) < 2 or not title:
            return {"ok": False, "what": "Poll", "detail": "needs a question and two answers"}
        try:
            status, data = self.client.call(
                "POST", "/polls",
                body={"broadcaster_id": self.client.user_id, "title": title,
                      "choices": [{"title": n} for n in names],
                      "duration": max(15, min(1800, int(seconds)))},
                scope="channel:manage:polls")
        except NotSignedIn as exc:
            return self._fail("Poll", exc)
        rows = data.get("data") or []
        if status == 200 and rows:
            self.poll = rows[0].get("id")
            return {"ok": True, "what": "Poll", "detail": title}
        if status == 400:
            return {"ok": False, "what": "Poll",
                    "detail": "Twitch would not start it: only one poll can run at a time"}
        if status == 403:
            return {"ok": False, "what": "Poll",
                    "detail": "Twitch only lets an affiliate or partner channel run polls"}
        return self._fail("Poll", status)

    def end_poll(self):
        """End the poll early, its result still shown (DOCS["end_poll"])."""
        if not self.ready("polls"):
            return None
        scope = "channel:manage:polls"
        try:
            if not self.poll:
                row = self._running("/polls", scope, ("ACTIVE",))
                if row is None:
                    return {"ok": False, "what": "Poll", "detail": "none of EDSMT's is running"}
                self.poll = row.get("id")
            status, _ = self.client.call(
                "PATCH", "/polls", body={"broadcaster_id": self.client.user_id, "id": self.poll,
                                         "status": "TERMINATED"}, scope=scope)
        except NotSignedIn as exc:
            return self._fail("Poll", exc)
        if status == 200:
            self.poll = None
            return {"ok": True, "what": "Poll", "detail": "ended"}
        if status in (400, 404):
            self.poll = None
            return {"ok": False, "what": "Poll", "detail": "it had already ended"}
        return self._fail("Poll", status)

    # -- events on the commander's own channel (twitchevents.py)
    def wanted_events(self):
        """The subscriptions to hold now: those whose feature is switched
        on, signed in, and allowed by the sign-in's scopes."""
        out = []
        for sub in self.subscriptions:
            if not event_on(self.settings(), sub) or not self.client.configured \
                    or not self.client.signed_in or not self.client.user_id \
                    or (sub.feature and sub.feature in self.idle):
                continue
            if sub.scope and sub.scope not in self.client.scopes:
                if sub.type not in self._scope_told:
                    self._scope_told.add(sub.type)
                    self.note = "Sign in to Twitch again to allow: %s." % (
                        FEATURES[sub.feature]["label"] if sub.feature else ALERTS_LABEL)
                continue
            self._scope_told.discard(sub.type)
            out.append(sub)
        return out

    def stop_listening(self):
        if self.events is not None:
            self.events.close()
            self.events = None

    def busy(self):
        """True while a line is open or a reward is still on the channel, so
        the app keeps calling after the last switch goes off until both have
        been put away."""
        return self.events is not None or self.chat is not None or self.rewards_left()

    def listen(self):
        """One step of listening. Opens the line only while something is
        wanted and closes it when nothing is. Results for the app."""
        wanted = self.wanted_events()
        if not wanted:
            self.stop_listening()
            return []
        who = (self.client.user_id, self.client.tokens.get("obtained"),
               tuple(sub.type for sub in wanted))
        if self.events is not None and self._events_for != who:
            # A line that gave up, or was refused something, is tried afresh
            # after a new sign-in or a change of switches; one for another
            # account is never kept.
            if self.events.stopped or self.events.refused or self._events_for[0] != who[0]:
                self.stop_listening()
            else:
                self._events_for = who
        if self.events is None:
            import twitchevents
            self._events_for = who
            self.events = twitchevents.EventListener(
                self.client, self.wanted_events, self.ws_factory,
                self.events_url or twitchevents.WS_URL, self.clock)
        out = []
        for kind, event in self.events.step():
            route = self.routes.get(kind)
            result = route(event) if route else None
            if result:
                out.append(result)
        for text in self.events.take_notes():
            out.append({"ok": False, "what": "Events", "detail": text})
        return out

    def _alerted(self, name, event):
        """A follow, sub, gift, resub, cheer or raid, for the app to show
        and count: its type and only the fields ALERT_FIELDS names."""
        return {"ok": True, "what": "Alert", "detail": "",
                "alert": [name, {key: event.get(key) for key in ALERT_FIELDS if key in event}]}

    def _redeemed(self, event):
        """A reward was redeemed. One of EDSMT's is handed to `on_reward`
        and told on the status line; any other is counted and left alone."""
        kept = redemption(event)
        reward = None
        for key, reward_id in self.book.ids.items():
            if reward_id and reward_id == kept["reward_id"]:
                reward = [r for r in REWARDS if r["key"] == key][0]
        if reward is None:
            self.other_rewards += 1
            return None
        self._fulfil(kept)
        if self.on_reward is not None:
            try:
                self.on_reward(reward, kept)
            except Exception:                              # noqa: BLE001 - never raises
                pass
        return {"ok": True, "what": "Reward", "reward": reward["key"],
                # No name: the status line is kept in EDSMT's log.
                "detail": "%s was redeemed" % reward["title"]}

    def _fulfil(self, kept):
        """Tell Twitch the reward was given (DOCS["redemption_status"])."""
        if not kept["redemption_id"]:
            return False
        try:
            status, _ = self.client.call(
                "PATCH", REWARD_PATH + "/redemptions",
                query={"id": kept["redemption_id"], "broadcaster_id": self.client.user_id,
                       "reward_id": kept["reward_id"]},
                body={"status": "FULFILLED"}, scope=REWARD_SCOPE)
        except NotSignedIn:
            return False
        return status == 200

    # -- the rewards EDSMT makes on the channel (DOCS["custom_rewards"])
    def rewards_left(self):
        """True while a reward EDSMT made is still remembered, so the app
        keeps calling until it has been taken off the channel."""
        return bool(self.book.ids) and self.client.signed_in

    def manage_rewards(self):
        """Make the picked rewards, keep their cost as typed, and take off
        the channel any that are no longer picked. Only ever rewards EDSMT
        made. Does nothing once what Twitch has matches what is picked."""
        out = []
        client = self.client
        settings = self.settings()
        if not feature_on(settings, "rewards"):
            self.idle.discard("rewards")
        if not (client.configured and client.signed_in and client.user_id
                and REWARD_SCOPE in client.scopes):
            return out
        if self._rewards_for != client.user_id:
            # Another account: what is known of the last one's is no use.
            self._rewards_for = client.user_id
            self._rewards_listed, self._rewards_done = False, None
            self.idle.discard("rewards")
        picked = rewards_picked(settings)
        if not picked and not self.book.ids:
            self._rewards_done = None
            return out
        if "rewards" in self.idle:
            return out
        wanted = sorted(picked.items())
        now = self.clock()
        if wanted == self._rewards_done or now < self._rewards_at:
            return out
        try:
            done = self._sync_rewards(picked, out)
        except NotSignedIn:
            return out
        if done:
            self._rewards_done = wanted
        else:
            self._rewards_at = now + REWARD_RETRY_S
        return out

    def remove_rewards(self):
        """Take every reward EDSMT made off the channel: for signing out."""
        out = []
        try:
            if self.book.ids and self.client.signed_in and self.client.configured:
                self._sync_rewards({}, out)
        except Exception:                                  # noqa: BLE001 - never raises
            pass
        self._rewards_done = None
        return out

    def sign_out(self):
        """Sign out, first taking EDSMT's rewards off the channel and
        closing the events line."""
        self.remove_rewards()
        self.stop_listening()
        self.idle.clear()
        self._rewards_listed = False
        self.client.sign_out()

    def _not_affiliate(self, out):
        self.idle.add("rewards")
        out.append({"ok": False, "what": "Rewards", "detail": NOT_AFFILIATE})
        return True

    def _sync_rewards(self, picked, out):
        """One pass. True when there is nothing left to try."""
        call, book = self.client.call, self.book
        who = {"broadcaster_id": self.client.user_id}
        titles = dict((reward["key"], reward) for reward in REWARDS)
        if not self._rewards_listed:
            # Only the rewards this application made are listed, so a reward
            # of the commander's own with the same name is never touched.
            status, data = call("GET", REWARD_PATH,
                                query=dict(who, only_manageable_rewards="true"), scope=REWARD_SCOPE)
            if status == 403:
                return self._not_affiliate(out)
            if status != 200:
                return False
            rows = [row for row in data.get("data") or [] if isinstance(row, dict) and row.get("id")]
            ours = dict((str(row["id"]), row) for row in rows)
            for key, reward_id in list(book.ids.items()):
                if reward_id not in ours:
                    book.forget(key)
            for row in rows:
                reward = reward_for(row.get("title"))
                if reward is not None and reward["key"] not in book.ids:
                    book.keep(reward["key"], row["id"])
            self._reward_costs = dict((key, _num(ours[reward_id].get("cost")))
                                      for key, reward_id in book.ids.items())
            self._rewards_listed = True
        done = True
        for key, reward_id in list(book.ids.items()):
            if key in picked:
                continue
            status, _ = call("DELETE", REWARD_PATH, query=dict(who, id=reward_id), scope=REWARD_SCOPE)
            if status in (200, 204, 403, 404):
                book.forget(key)
                self._reward_costs.pop(key, None)
                if status in (200, 204):
                    out.append({"ok": True, "what": "Reward",
                                "detail": "%s taken off your channel" % titles[key]["title"]})
            else:
                done = False
        for key, cost in picked.items():
            reward = titles[key]
            if key not in book.ids:
                status, data = call("POST", REWARD_PATH, query=who, scope=REWARD_SCOPE, body={
                    "title": reward["title"], "cost": cost, "prompt": reward["prompt"],
                    "is_enabled": True, "is_user_input_required": False,
                    "is_global_cooldown_enabled": True,
                    "global_cooldown_seconds": REWARD_COOLDOWN_S})
                rows = data.get("data") or []
                if status == 200 and rows and isinstance(rows[0], dict) and rows[0].get("id"):
                    book.keep(key, rows[0]["id"])
                    self._reward_costs[key] = cost
                    out.append({"ok": True, "what": "Reward",
                                "detail": "%s is on your channel for %s points"
                                          % (reward["title"], "{:,}".format(cost))})
                elif status == 403:
                    return self._not_affiliate(out)
                elif status == 400:
                    out.append({"ok": False, "what": "Reward",
                                "detail": "Twitch would not make %s. A reward of that name may be "
                                          "there already, or the channel has all the rewards it "
                                          "may." % reward["title"]})
                else:
                    done = False
            elif self._reward_costs.get(key) != cost:
                status, _ = call("PATCH", REWARD_PATH, query=dict(who, id=book.ids[key]),
                                 body={"cost": cost}, scope=REWARD_SCOPE)
                if status == 200:
                    self._reward_costs[key] = cost
                elif status == 404:
                    book.forget(key)
                    done = False
                elif status not in (400, 403):
                    done = False
        return done

    # -- the regular pass: validate hourly, read chat, answer
    def tick(self, status_fn, version=""):
        """Call every few seconds from a worker. `status_fn()` gives the
        live status (nowstatus.build). Returns the results of what it did."""
        out = []
        try:
            settings = self.settings()
            if not self.client.configured:
                self.ready("chat_commands")      # leaves the one quiet note
                return out
            if not self.client.signed_in:
                self.stop_listening()
                return out
            now = self.clock()
            if self._validated is None or now - self._validated >= VALIDATE_EVERY_S:
                self._validated = now
                if not self.client.validate():
                    return out
            out.extend(self.manage_rewards())
            out.extend(self.listen())
            listening = feature_on(settings, "chat_commands") or feature_on(settings, "sub_tiers")
            if not listening:
                if self.chat is not None:
                    self.chat.close()
                    self.chat = None
                return out
            if self.chat is None:
                self.chat = ChatSession(self.irc_factory, self.client.login,
                                        lambda: self.client.tokens.get("access_token", ""),
                                        self.clock)
            for msg in self.chat.step():
                out.extend(self._handle(msg, status_fn, version))
            if self.chat.auth_failed:
                self.chat.auth_failed = False
                self.client.refresh()
        except Exception as exc:                          # noqa: BLE001 - never raises
            out.append({"ok": False, "what": "Twitch", "detail": str(exc)})
        return out

    def _handle(self, msg, status_fn, version):
        out = []
        settings = self.settings()
        if msg["command"] == "USERNOTICE" and feature_on(settings, "sub_tiers"):
            found = sub_tier(msg["tags"])
            if found:
                self.ledger.note(*found)
            return out
        if msg["command"] == "PRIVMSG" and feature_on(settings, "chat_commands"):
            command = chat_command(msg["text"])
            if command is None:
                return out
            gate = self.command_gates.setdefault(command, Gate(COMMAND_GAP_S))
            now = self.clock()
            if not gate.allow(now):
                return out
            gate.note(now)
            try:
                status = status_fn()
            except Exception:                              # noqa: BLE001
                status = {}
            reply = self.post(answer(command, status, version), "chat_commands")
            if reply is not None:
                out.append(reply)
        return out
