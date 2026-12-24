"""1.204: a Radio Raxxla player, crash reports sent only by choice, a system's
page in the browser, and notes for a VR headset overlay.

    python tests/test_1204_extras.py
"""
import json
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-extras-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import radioplay as RP        # noqa: E402
import crashreport as CR      # noqa: E402
import systemlink as SL       # noqa: E402
import headsetnote as HN      # noqa: E402
import edsmt as APP           # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the radio --")


class Proc:
    def __init__(self):
        self.ended = False

    def poll(self):
        return 0 if self.ended else None

    def terminate(self):
        self.ended = True


made = []


def spawn(url):
    made.append((url, Proc()))
    return made[-1][1]


radio = RP.Radio(spawn)
check("no address, nothing starts", radio.play("") is False and not made)
check("only web addresses are played", radio.play("file:///c:/x.mp3") is False
      and radio.play("http://a b") is False and not made)
check("an address starts it", radio.play("https://example.org/live") and radio.playing)
check("every station has an address the player takes",
      len(RP.STATIONS) == 6 and len({RP.address(key) for _n, key in RP.STATIONS}) == 6
      and all(RP.playable(RP.address(key)) for _n, key in RP.STATIONS))
check("a station not known, or none, is the main one",
      RP.address("gone") == RP.address(None) == RP.address("radio_raxxla"))
check("an address of the commander's own wins", RP.address("rr_lofi", " https://example.org/x ")
      == "https://example.org/x")
radio.play("https://example.org/live2")
check("never two at once", made[0][1].ended and len(made) == 2)
radio.stop()
check("stop ends it", made[1][1].ended and not radio.playing)
check("the address is not written into the script", "example.org" not in RP.SCRIPT
      and "EDSMT_STREAM" in RP.SCRIPT)
check("the script stops with EDSMT", "EDSMT_PARENT" in RP.SCRIPT)
check("no player where there is none", RP.Radio(None).play("https://example.org/live") is False)

print("\n-- the crash report --")
PRIVATE = "Jameson"
try:
    def deep(who):
        raise ValueError("C:/Users/" + who + "/notes for " + who)
    deep(PRIVATE)
except ValueError as exc:
    text = CR.report_text(exc, "1.204", "test")
check("it names the fault and the line", "ValueError" in text and "deep" in text, text)
check("no message, no folder, no name", PRIVATE not in text and HERE not in text
      and REPO not in text, text)
folder = os.path.join(TMP, "data")
sig = CR.signature(text)
check("asked once for a fault", CR.should_ask(folder, sig) and not CR.should_ask(folder, sig))
check("a different fault is asked about", CR.should_ask(folder, sig + "x"))
sent = []


def send(path):
    with zipfile.ZipFile(path) as zipped:
        sent.append((zipped.namelist(), zipped.read("crash.txt").decode("utf-8")))
    return True


asked = []
exc2 = KeyError("x")
CR.offer(os.path.join(TMP, "d2"), exc2, "1.204", "test", lambda: asked.append(1) or False, send)
check("said no: nothing sent", asked == [1] and not sent)
CR.offer(os.path.join(TMP, "d2"), exc2, "1.204", "test", lambda: asked.append(1) or True, send)
check("and never asked twice", asked == [1] and not sent, asked)
ok = CR.offer(os.path.join(TMP, "d3"), exc2, "1.204", "test", lambda: True, send)
check("said yes: one file, the report only", ok and sent and sent[0][0] == ["crash.txt"], sent)
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
crash_part = source.split("def report_crash(exc):")[1]
check("the crash box offers it", "CRP.offer(" in crash_part)

print("\n-- a system's page --")
url = SL.page_url(APP.DEFAULT_SETTINGS["system_page_url"], "Col 285 Sector A-B+1")
check("the standard address carries the name", url.startswith("https://") and "Col+285" in url and "%2B1" in url, url)
check("nothing for no system", SL.page_url(APP.DEFAULT_SETTINGS["system_page_url"], "") == "")
check("an address without {system}, or not a web one, is refused",
      SL.page_url("https://example.org/", "Sol") == "" and SL.page_url("file:///{system}", "Sol") == "")


class Game:
    running, system, body = True, "Sol", ""


class App:
    open_system_page = APP.EDSMT.open_system_page
    game = Game()
    settings = dict(APP.DEFAULT_SETTINGS)
    hidden = False

    def __init__(self):
        self.said = []

    def streamer_names(self):
        return self.hidden

    def say(self, text, colour=None):
        self.said.append(text)


opened = []
old, APP.open_link = APP.open_link, lambda u: opened.append(u) or True
app = App()
app.open_system_page()
check("the current system is opened", opened and "Sol" in opened[0], (opened, app.said))
app.hidden = True
app.open_system_page()
check("not while streamer mode hides names", len(opened) == 1)
APP.open_link = old
check("it is in the Help menu", "self.open_system_page()" in source)

print("\n-- notes for a headset overlay --")
packets = []


class Sock:
    def sendto(self, data, where):
        packets.append((data, where))

    def close(self):
        pass


check("sent to this PC only", HN.send("Rig 1 down", "3 left", lambda *a: Sock())
      and packets[0][1] == ("127.0.0.1", HN.PORT), packets)
body = json.loads(packets[0][0].decode("utf-8"))
check("with the title and the words", body["title"] == "Rig 1 down" and body["content"] == "3 left"
      and body["sourceApp"] == "EDSMT", body)
check("nothing without a title", HN.send("", "x", lambda *a: Sock()) is False)
check("off as standard", APP.DEFAULT_SETTINGS.get("headset_notes") is False)


class Flash:
    flash = APP.EDSMT.flash
    overlay = None
    def __init__(self):
        self.settings = {"headset_notes": False}

    def hide_names(self, text):
        return text


got = []
old_send, APP.HN.send = APP.HN.send, lambda title, detail: got.append(title)
f = Flash()
f.flash("Signal logged")
check("off: nothing leaves", not got, got)
f.settings = {"headset_notes": True}
f.flash("Signal logged")
check("on: the same words as the flash, overlay or not", got == ["Signal logged"], got)
APP.HN.send = old_send

print("\n-- settings --")
for key in ("radio_stream_url", "radio_station", "system_page_url", "headset_notes"):
    check("%s has a default, a tip and a control" % key,
          key in APP.DEFAULT_SETTINGS and key in APP.SETTING_TIPS and '"%s"' % key in source)
check("no address of the commander's own as standard", APP.DEFAULT_SETTINGS["radio_stream_url"] == "")
check("the main station is the standard one", APP.DEFAULT_SETTINGS["radio_station"] == RP.STATIONS[0][1])
sent = []


class Tuner:
    settings = {"radio_station": "rr_lofi", "radio_stream_url": ""}
    say = staticmethod(lambda words, colour=None: words)

    class _radio:
        playing, spawn = False, staticmethod(lambda url: None)
        play = staticmethod(lambda url: sent.append(url) or True)


APP.EDSMT.toggle_radio(Tuner)
Tuner.settings = {"radio_station": "rr_lofi", "radio_stream_url": "https://example.org/x"}
APP.EDSMT.toggle_radio(Tuner)
check("Help plays the station picked, or the commander's own address",
      sent == [RP.address("rr_lofi"), "https://example.org/x"], sent)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
