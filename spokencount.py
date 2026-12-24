"""How often each spoken alert is said (1.204).

The voice keeps only the last fifty lines it said. This keeps a count of
every line, and the day it was first and last said, in a small file, so
Settings can show what is said and how often. A line is counted by its id,
never by its words. Pure file work, no window.
"""
import json
import os
import threading
import time

KEEP_LINES = 400


def _day(now):
    return time.strftime("%Y-%m-%d", time.localtime(now))


class SpokenCount:
    def __init__(self, path=""):
        self.path = path
        self.lines = {}
        self._lock = threading.Lock()
        self._dirty = 0
        self.load()

    def load(self):
        self.lines = {}
        if not self.path:
            return
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return
        raw = data.get("lines") if isinstance(data, dict) else None
        if not isinstance(raw, dict):
            return
        for key, row in raw.items():
            try:
                count = int(row.get("count", 0))
            except (AttributeError, TypeError, ValueError):
                continue
            if count > 0:
                self.lines[str(key)] = {"count": count, "first": str(row.get("first", "")),
                                        "last": str(row.get("last", ""))}

    def note(self, line_id, now=None):
        """One more time `line_id` was said. Saved every few lines."""
        line_id = str(line_id or "").strip()
        if not line_id:
            return 0
        now = time.time() if now is None else now
        with self._lock:
            row = self.lines.setdefault(line_id, {"count": 0, "first": _day(now), "last": ""})
            row["count"] += 1
            row["last"] = _day(now)
            if len(self.lines) > KEEP_LINES:
                # Forget the line said least, never the one just said.
                drop = min((k for k in self.lines if k != line_id),
                           key=lambda k: self.lines[k]["count"])
                del self.lines[drop]
            self._dirty += 1
            total = row["count"]
        if self._dirty >= 10:
            self.save()
        return total

    def save(self):
        """Write the file. False when it could not be."""
        if not self.path:
            return False
        with self._lock:
            payload = {"lines": dict(self.lines)}
            self._dirty = 0
        spare = self.path + ".tmp"
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(spare, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=1)
            os.replace(spare, self.path)
        except OSError:
            return False
        return True

    def total(self):
        return sum(r["count"] for r in self.lines.values())

    def top(self, limit=10):
        """[(line_id, count, last_day)], most said first, ties by id."""
        rows = sorted(self.lines.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
        return [(k, v["count"], v["last"]) for k, v in rows[:limit]]


def summary(counter, words=None, limit=5):
    """One plain line for Settings: how many lines were said, and which most.
    `words(line_id)` gives the text to show for an id; the id when it
    returns nothing."""
    total = counter.total() if counter is not None else 0
    if not total:
        return "No alerts counted yet."
    shown = []
    for line_id, count, _last in counter.top(limit):
        text = ""
        if words is not None:
            try:
                text = words(line_id) or ""
            except Exception:
                text = ""
        shown.append("%s x%d" % ((text or line_id)[:48], count))
    return "%d alert%s said in all. Most said: %s." % (
        total, "" if total == 1 else "s", "; ".join(shown))
