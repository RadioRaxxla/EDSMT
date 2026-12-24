"""Places where you have come under fire (1.204).

The journal does not say who is about on a surface. It does say when you are
being shot at, so the body is noted then and mentioned once the next time you
are there. Nothing is claimed about who did it. Pure file work, no window.
"""
import json
import os
import time

KEEP_PLACES = 500


def hostile(event, srv_out):
    """True when the journal says you or your ship are being shot at while
    your SRV is out."""
    if not srv_out or not isinstance(event, dict) or event.get("event") != "UnderAttack":
        return False
    return str(event.get("Target") or "") in ("You", "Mothership")


SRV_FLAG = 1 << 26              # Status.json Flags: in the SRV


def see(places, event, watcher, srv_out):
    """One fresh journal event: the body is noted if it says you are under
    fire. `watcher` is the journal reader (its system, body and flags)."""
    if places is not None and hostile(event, srv_out or getattr(watcher, "flags", 0) & SRV_FLAG):
        places.note(watcher.system, watcher.body, event.get("timestamp"))


def back(places, watcher):
    """The line to say for the body the reader has you at, or ""."""
    if places is None or watcher is None:
        return ""
    return places.arrive(getattr(watcher, "system", ""), getattr(watcher, "body", ""))


def _key(system, body):
    system, body = str(system or "").strip(), str(body or "").strip()
    return "%s|%s" % (system.lower(), body.lower()) if system and body else ""


def _day(when):
    try:
        t = time.strptime(str(when)[:10], "%Y-%m-%d")
    except ValueError:
        return ""
    return "%d %s" % (t.tm_mday, time.strftime("%B %Y", t))


class Places:
    def __init__(self, path=""):
        self.path = path
        self.places = {}
        self._said = set()        # said, or happened, since the app started
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            self.places = {str(k): str(v) for k, v in data["places"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def note(self, system, body, when):
        """You are under fire here. False when the body is not known."""
        key = _key(system, body)
        if not key:
            return False
        self._said.add(key)       # no reminder of what is happening now
        day = str(when or "")[:10]
        if self.places.get(key) == day:
            return True
        self.places.pop(key, None)
        self.places[key] = day
        while len(self.places) > KEEP_PLACES:
            del self.places[next(iter(self.places))]
        try:
            with open(self.path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump({"places": self.places}, handle)
            os.replace(self.path + ".tmp", self.path)
        except OSError:
            pass
        return True

    def arrive(self, system, body):
        """The line to say on being at this body, or "". Once for each place."""
        key = _key(system, body)
        if not key or key in self._said or key not in self.places:
            return ""
        self._said.add(key)
        day = _day(self.places[key])
        return "You have come under fire on this body before%s. Keep watch." \
            % (" (%s)" % day if day else "")
