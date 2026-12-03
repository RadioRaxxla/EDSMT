"""How long the app's own tick takes, on a data folder and a journal folder of
your own.

Builds EDSMT headless, lets it read the journal to the end, then times N
ticks one by one and runs a profile over all of them. Also times the ten-a-
second fast tick (the compass and the scope) the same way, and prints the
costliest functions by running total and by own time.

Run it on COPIES: the app writes to its data folder and the game's folder is
only ever read, but a copy costs nothing.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tools/ticktime.py \
        --data DATA_COPY --journal JOURNAL_COPY [--ticks 120] [--live]

--live: the game as it really is while you play. Before every tick one more
line from the end of the journal is added to it (mostly the game's chatter, a
tonne refined every fifteenth) and Status.json is written
again with only its time changed, which is what the game does a few times a
second. Without it the journal and Status.json stand still, so the tick shows
what it costs when nothing at all is happening.

Nothing leaves the machine: every connection to another host is refused, and
sharing and every network feature is switched off in the settings file it
writes into the data folder.
"""
import argparse
import cProfile
import io
import json
import os
import pstats
import re
import socket
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

_real_connect = socket.socket.connect


def _refuse(self, address, *args):
    if self.family in (socket.AF_INET, socket.AF_INET6) and \
            str(address[0]) not in ("127.0.0.1", "localhost", "::1"):
        raise OSError("ticktime runs offline")
    return _real_connect(self, address, *args)


socket.socket.connect = _refuse
socket.create_connection = lambda *a, **k: (_ for _ in ()).throw(
    OSError("ticktime runs offline"))

OFF = ("community_enabled", "community_auto_share", "share_market_prices", "eddn_upload",
       "leaderboard_optin", "verify_my_finds", "auto_download_updates", "squadron_share",
       "discord_presence", "stream_enabled", "wing_enabled")


def percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return ordered[index]


def summary(label, millis):
    if not millis:
        return "%s: no ticks" % label
    return ("%s: n=%d  mean %.1f ms  median %.1f ms  95th %.1f ms  worst %.1f ms"
            % (label, len(millis), statistics.fmean(millis), statistics.median(millis),
               percentile(millis, 0.95), max(millis)))


def top(profile, key, count):
    out = io.StringIO()
    stats = pstats.Stats(profile, stream=out)
    stats.sort_stats(key).print_stats(count)
    text = out.getvalue()
    # Keep the table, drop the long path prefix to save width.
    text = text.replace(REPO + os.sep, "").replace(REPO, "")
    return text


class FileCount:
    """Which files the timed calls opened, and for what: a count by name."""

    def __init__(self):
        self.reads, self.writes = {}, {}
        self._open = None

    def start(self):
        import builtins
        self._open = builtins.open
        counter = self

        def counting(file, mode="r", *a, **k):
            if isinstance(file, (str, bytes, os.PathLike)):
                name = os.path.basename(os.fsdecode(file))
                table = counter.writes if any(c in mode for c in "wax+") else counter.reads
                table[name] = table.get(name, 0) + 1
            return counter._open(file, mode, *a, **k)

        builtins.open = counting

    def stop(self):
        import builtins
        builtins.open = self._open

    def report(self, calls):
        lines = []
        for title, table in (("read", self.reads), ("written", self.writes)):
            for name, count in sorted(table.items(), key=lambda kv: -kv[1]):
                lines.append("  %-8s %-40s %6.2f a call" % (title, name, count / float(calls)))
        return "\n".join(lines) or "  none"


class Game:
    """What the game does to the folder while you play (--live)."""

    REFINED_EVERY = 15

    def __init__(self, journal_dir):
        self.dir = journal_dir
        logs = sorted(n for n in os.listdir(journal_dir) if n.startswith("Journal") and n.endswith(".log"))
        self.log = os.path.join(journal_dir, logs[-1]) if logs else None
        self.status = os.path.join(journal_dir, "Status.json")
        self.lines = []
        if self.log:
            with open(self.log, "rb") as handle:
                self.lines = handle.read().splitlines()[-200:]
        # The game's own chatter between events that matter: what a quiet
        # minute at a rig writes. A tonne refined (a line that changes what is
        # drawn) comes every REFINED_EVERY steps, about every ten seconds.
        self.quiet = [line for line in self.lines if any(
            ('"event":"%s"' % name).encode() in line
            for name in ("Music", "ReceiveText", "Friends", "ShipTargeted", "NpcCrewPaidWage"))]
        self.refined = [line for line in self.lines if b'"event":"MiningRefined"' in line]
        self.n = 0

    def step(self, drive=False):
        self.n += 1
        pool = self.quiet or self.lines
        if self.refined and self.n % self.REFINED_EVERY == 0:
            pool = self.refined
        if self.log and pool:
            line = pool[self.n % len(pool)]
            with open(self.log, "ab") as handle:
                handle.write(line + b"\n")
        try:
            with open(self.status, "r", encoding="utf-8") as handle:
                raw = handle.read()
            stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + self.n))
            raw = re.sub(r'"timestamp":"[^"]*"', '"timestamp":"%s"' % stamp, raw, count=1)
            if drive:
                raw = re.sub(r'"Latitude":([-0-9.]+)',
                             lambda m: '"Latitude":%.6f' % (float(m.group(1)) + 0.000002), raw)
                raw = re.sub(r'"Heading":([0-9]+)',
                             lambda m: '"Heading":%d' % ((int(m.group(1)) + 3) % 360), raw)
            with open(self.status, "w", encoding="utf-8") as handle:
                handle.write(raw)
        except OSError:
            pass


def build(data_dir, journal_dir):
    os.environ.setdefault("HOME", data_dir)
    import overlay as OV
    OV.foreground_is_game = lambda: None
    import edsmt as A
    A.DATA_DIR = data_dir
    A.SETTINGS_FILE = os.path.join(data_dir, "settings.json")
    settings = {}
    if os.path.exists(A.SETTINGS_FILE):
        with open(A.SETTINGS_FILE, "r", encoding="utf-8") as handle:
            settings = json.load(handle)
    settings.update({"asked_to_share": True, "tour_done": True, "journal_dir": journal_dir,
                     "welcome_seen_version": A.APP_VERSION})
    for name in OFF:
        settings[name] = False
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump(settings, handle)
    app = A.EDSMT()
    app.geometry("1400x900+0+0")
    app.updates.check = lambda *args, **kwargs: None
    return A, app


def settle(app, seconds=6.0):
    """Let the window start: timers fire, the journal is read to the end."""
    end = time.time() + seconds
    while time.time() < end:
        app.update_idletasks()
        app.update()
        time.sleep(0.02)
    for _ in range(40):
        if not getattr(app, "_catch_up", None):
            break
        app.update()
        time.sleep(0.1)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data", required=True)
    parser.add_argument("--journal", required=True)
    parser.add_argument("--ticks", type=int, default=120)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--drive", action="store_true",
                        help="with --live: the Rhino also moves a little and turns each step")
    parser.add_argument("--top", type=int, default=30)
    parser.add_argument("--each", action="store_true", help="also list every tick's time")
    args = parser.parse_args()
    data_dir, journal_dir = os.path.abspath(args.data), os.path.abspath(args.journal)

    A, app = build(data_dir, journal_dir)
    settle(app)
    game = Game(journal_dir) if args.live else None

    real_after = app.after
    app.after = lambda *a, **k: "ticktime"       # the timed calls do not start chains
    app.after_cancel = lambda *a, **k: None
    app.tick()                                   # one to warm up, not counted
    millis, fast_millis = [], []
    opened = FileCount()
    opened.start()
    # Timed with nothing watching, then profiled: the profiler makes every
    # call dearer, so its figures say where the time goes and not how much.
    for _ in range(args.ticks):
        if game:
            game.step(args.drive)
        started = time.perf_counter()
        app.tick()
        millis.append((time.perf_counter() - started) * 1000.0)
    for _ in range(args.ticks):
        if game:
            game.step(args.drive)
        started = time.perf_counter()
        app.fast_tick()
        fast_millis.append((time.perf_counter() - started) * 1000.0)
    opened.stop()
    profile = cProfile.Profile()
    fast_profile = cProfile.Profile()
    for _ in range(args.ticks):
        if game:
            game.step(args.drive)
        profile.enable()
        app.tick()
        profile.disable()
    for _ in range(args.ticks):
        if game:
            game.step(args.drive)
        fast_profile.enable()
        app.fast_tick()
        fast_profile.disable()
    # And the window's own events between them, which Tk does after each call.
    app.after = real_after
    event_millis = []
    for _ in range(30):
        started = time.perf_counter()
        app.update()
        event_millis.append((time.perf_counter() - started) * 1000.0)

    state = app.game
    print("data: %s" % data_dir)
    print("journal: %s%s" % (journal_dir, "  (live: a line and a Status.json write before each call)" if game else ""))
    print("commander in the Rhino: %s   on a surface position: %s"
          % (getattr(state, "in_srv", None), getattr(state, "has_position", None)))
    print("")
    print(summary("tick (every 700 ms)", millis))
    print(summary("fast_tick (every 100 ms)", fast_millis))
    print(summary("window events after a call", event_millis))
    if args.each:
        print("each tick (ms): " + " ".join("%.0f" % m for m in millis))
        print("each fast_tick (ms): " + " ".join("%.0f" % m for m in fast_millis))
    busy = statistics.fmean(millis) / 700.0 + statistics.fmean(fast_millis) / 100.0
    print("share of one core, tick and fast_tick only: %.0f per cent" % (busy * 100.0))
    print("ticks over 100 ms: %d of %d   over 250 ms: %d" % (
        sum(1 for m in millis if m > 100), len(millis), sum(1 for m in millis if m > 250)))
    print("")
    print("== files opened by a tick or a fast_tick (counted over both runs, %d calls each) ==" % args.ticks)
    print(opened.report(2.0 * args.ticks))
    for title, prof in (("TICK", profile), ("FAST TICK", fast_profile)):
        print("")
        print("== %s: %d costliest by cumulative time ==" % (title, args.top))
        print(top(prof, "cumulative", args.top))
        print("== %s: %d costliest by own time ==" % (title, args.top))
        print(top(prof, "tottime", args.top))
    try:
        app.destroy()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
