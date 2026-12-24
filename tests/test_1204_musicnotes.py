"""1.204: the game's music states can be noted, each once, for support.

Off by default. On, the first line of each state goes in the mining event
log; nothing else about the reader changes. Made-up journals, the real reader.

    python tests/test_1204_musicnotes.py
"""
import json
import os
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-music-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import journal as JN      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def line(second, event, **more):
    return json.dumps(dict({"timestamp": "2026-12-22T10:00:%02dZ" % second, "event": event},
                           **more)) + "\n"


TEXT = (line(0, "Fileheader", part=1, gameversion="4.4.1.1")
        + line(1, "Music", MusicTrack="NoTrack")
        + line(2, "Music", MusicTrack="Exploration")
        + line(3, "LaunchSRV", SRVType="mev_rhino", Loadout="starter", ID=9,
               PlayerControlled=True)
        + line(4, "Music", MusicTrack="Combat_Dogfight")
        + line(5, "Music", MusicTrack="Exploration")
        + line(6, "Music")
        + '{ "timestamp":"2026-12-22T10:00:07Z", "event":"Music", "MusicTrack":\n')


def run(folder, on):
    where = os.path.join(TMP, folder)
    os.makedirs(where, exist_ok=True)
    with open(os.path.join(where, "Journal.2026-12-22T100000.01.log"), "w",
              encoding="utf-8") as handle:
        handle.write(TEXT)
    JN.EVENT_LOG = os.path.join(TMP, folder + ".log")
    reader = JN.JournalWatcher(where)
    if on is not None:
        reader.music_wanted = lambda: on
    reader.poll()
    if not os.path.exists(JN.EVENT_LOG):
        return reader, []
    with open(JN.EVENT_LOG, encoding="utf-8") as handle:
        return reader, [e for e in map(json.loads, handle) if e["event"] == "Music"]


print("\n-- off --")
check("nothing is noted by a reader nobody asked", run("plain", None)[1] == [])
off, kept = run("off", False)
check("nothing is noted while the switch is off", kept == [], kept)

print("\n-- on --")
on, kept = run("on", True)
check("each state once, in the order met",
      [e["MusicTrack"] for e in kept] == ["NoTrack", "Exploration", "Combat_Dogfight"], kept)
check("with its time and the vehicle", kept and kept[0]["timestamp"] == "2026-12-22T10:00:01Z"
      and set(kept[0]) == {"event", "timestamp", "MusicTrack", "vehicle"}, kept[:1])
check("nothing else the reader keeps is different",
      (off.rhino_out, off.flags, off.last_event) == (on.rhino_out, on.flags, on.last_event))
check("a later start does not write them again", len(run("on", True)[1]) == 3)

print("\n-- the switch --")
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("off by default", '"note_music": False,' in source)
check("it has a control", 'self._switch(body, "note_music"' in source)
check("the app answers the reader from it", 'music_wanted = lambda: bool(self.settings.get("note_music"))'
      in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
