"""The Radio Raxxla player: a stream played inside EDSMT, with no window.

The player is Windows' own, run by a hidden process that ends when it is
stopped or when EDSMT goes. Only the station picked in Settings, or the
address set there, is played, and nothing plays until Play is pressed. Anywhere but Windows there is no
player. No toolkit in here; edsmt.py wires it.
"""

import os
import re

SCRIPT = "\n".join((
    "$ErrorActionPreference = 'Stop'",
    "[void][Windows.Media.Playback.MediaPlayer, Windows.Media, ContentType=WindowsRuntime]",
    "[void][Windows.Media.Core.MediaSource, Windows.Media, ContentType=WindowsRuntime]",
    "$player = [Windows.Media.Playback.MediaPlayer]::new()",
    "$player.Source = [Windows.Media.Core.MediaSource]::CreateFromUri([Uri]$env:EDSMT_STREAM)",
    "$player.Play()",
    "while (Get-Process -Id $env:EDSMT_PARENT -ErrorAction SilentlyContinue) "
    "{ Start-Sleep -Seconds 2 }",
))
# The stations, by the short name each has in its public address.
STATIONS = (("Radio Raxxla", "radio_raxxla"),
            ("Long Range - space ambient", "rr_deep_space"),
            ("Hangar - EDM, dubstep, drum & bass", "rr_hangar"),
            ("Night Jazz", "rr_night_jazz"),
            ("Lofi", "rr_lofi"),
            ("Sleep - slow and wordless", "rr_sleep"))
_LISTEN = "https://live.radioraxxla.com/listen/%s/radio.mp3"
_WEB = re.compile(r"^https?://[^\s\"']+$", re.I)


def playable(url):
    return bool(_WEB.match(str(url or "").strip()))


def address(station, own=""):
    """What to play: the commander's own address when there is one, else the
    station's. A station not known is the main one."""
    own = str(own or "").strip()
    if own:
        return own
    known = [key for _name, key in STATIONS]
    return _LISTEN % (station if station in known else known[0])


def windows_spawn(command):
    """What starts the player on Windows (`command` from the script), or None
    anywhere else."""
    if os.name != "nt":
        return None

    def spawn(url):
        import subprocess
        env = dict(os.environ, EDSMT_STREAM=url, EDSMT_PARENT=str(os.getpid()))
        return subprocess.Popen(command(SCRIPT), env=env, creationflags=0x08000000,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
    return spawn


class Radio:
    def __init__(self, spawn):
        self.spawn = spawn
        self.process = None

    @property
    def playing(self):
        process = self.process
        return process is not None and process.poll() is None

    def play(self, url):
        """Start the stream; True if the player was started. Never raises."""
        url = str(url or "").strip()
        if self.spawn is None or not playable(url):
            return False
        self.stop()
        try:
            self.process = self.spawn(url)
        except Exception:
            self.process = None
        return self.process is not None

    def stop(self):
        process, self.process = self.process, None
        if process is not None:
            try:
                process.terminate()
            except Exception:
                pass
