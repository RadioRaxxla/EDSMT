"""1.202: the hologram - a face that speaks with its voice, or a signal ring.

Asked for as "her face appears and moves while she speaks". Seven still
pictures of a mouth were tried first and turned down as too static, so a
voice's face is a film of it saying a recording, and comes with the voice's
pack. A cyan ring for the voices with no film was turned down too ("elite is
not blue", "more elite dangerous themed"): what stands for a voice with no
film is drawn after the game's own things - a target hologram, the scanner's
disc, a comms portrait - in the overlay's own colours, in a box like the
game's comms panel, and the app adds a hologram's light to it and to a film.

The rules checked here, on the plain logic (hologram.py), with made-up
films, sounds and packs - never a real face, which is not in this tree:

  - a film is found by its recording's name, and runs exactly as long as
    its recording: the frame for a moment is found from how far through the
    recording the player is;
  - a line joined from several recordings shows each one's film in its turn,
    and a line with a part that has no film is a ring, never half a face;
  - loudness is read from the very sound that is played;
  - the picture comes up when a line is handed to the player, the film moves
    only once the player says the sound has started - a comm sound's lead-in
    allowed for - and stands at its end once the line is over;
  - it stays a moment after the last line and then goes; two lines close
    together never dip to nothing between them;
  - a player that never answers cannot hold the picture up;
  - nothing at all is asked of the window while no voice speaks;
  - a film's frames are made ready away from the window, which is answered
    at once; a film that will not open is the ring, never a fault;
  - it shows whenever a voice speaks, or only with the overlay, as set;
  - nothing it draws is in the overlay's telemetry colour: all of it is in
    the instrument colour every card wears, which follows the game's HUD;
  - no picture or film of a face is in this tree.

    python tests/test_1202_hologram.py
"""
import io
import json
import math
import os
import struct
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
# The app is loaded further down: its data goes in a folder of this check's
# own, never in the real one.
TMP = tempfile.mkdtemp(prefix="edsmt-holo-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import hologram as HG      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def tone(parts, rate=22050):
    """A wave file's bytes: `parts` is [(seconds, loudness 0..1)]."""
    frames = bytearray()
    at = 0
    for seconds, loud in parts:
        for _ in range(int(rate * seconds)):
            frames += struct.pack("<h", int(32000 * loud * math.sin(at * 2 * math.pi * 220 / rate)))
            at += 1
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))
    return out.getvalue()


def near(a, b, by=0.02):
    return a is not None and abs(a - b) <= by


print("== which film goes with which recording ==")
check("a recording's name is its path inside the voice's own folder, seal off",
      HG.recording_name("C:\\x\\voice\\Celestia\\Chatty\\Online-2.wav.rrv", "celestia") == "chatty/online-2.wav"
      and HG.recording_name("/d/voice/celestia/arrived.wav", "celestia") == "arrived.wav"
      and HG.recording_name("/elsewhere/arrived.wav", "celestia") == "arrived.wav")
LIB = os.path.join(TMP, "lib")
EMPTY = os.path.join(TMP, "empty")
os.makedirs(os.path.join(LIB, "voice", "celestia", HG.FOLDER, "chatty"))
os.makedirs(os.path.join(EMPTY, "voice", "celestia", HG.FOLDER))
for inside in ("arrived.avif", os.path.join("chatty", "Online-2.avif.rrv"), "notes.txt", "arrived.png"):
    with open(os.path.join(LIB, "voice", "celestia", HG.FOLDER, inside), "wb") as handle:
        handle.write(b"x")
book = HG.films([None, os.path.join(TMP, "nowhere"), EMPTY, LIB], "celestia")
check("a voice's films are found under its hologram folder, each by its recording's name, sealed or not",
      sorted(book) == ["arrived.wav", "chatty/online-2.wav"] and book["chatty/online-2.wav"].endswith(".avif.rrv"), book)
check("anything there that is not a film is passed over", len(book) == 2)
check("a voice with no films has none, and no fault", HG.films([LIB], "ship_computer") == {} and HG.films([], "celestia") == {}
      and HG.films(None, None) == {})
check("a recording's film is found by its name", HG.film_for(book, "/d/voice/celestia/chatty/online-2.wav.rrv", "celestia")
      == ("chatty/online-2.wav", book["chatty/online-2.wav"]))
check("a recording made for a place has the film of the plain one",
      HG.film_for(book, "/d/voice/celestia/srv/arrived.wav", "celestia") == ("arrived.wav", book["arrived.wav"]))
check("a recording with no film has none", HG.film_for(book, "/d/voice/celestia/other.wav", "celestia") is None
      and HG.film_for({}, "/d/voice/celestia/arrived.wav", "celestia") is None)

print("== a line's films, each in its turn ==")
ONE, TWO = ("one.wav", "/p/one.avif"), ("two.wav", "/p/two.avif")
whole = HG.plan([ONE], [(50, 200, 300)])
check("one recording played whole: its film from its first frame to its last",
      whole == [HG.Part(0, 300, "one.wav", "/p/one.avif", 0, 300)], whole)
check("how far through the film: its start before the words, in step with them, its end after",
      HG.where(whole, -40) == ("/p/one.avif", 0.0) and HG.where(whole, 150) == ("/p/one.avif", 0.5)
      and HG.where(whole, 9999) == ("/p/one.avif", 1.0), [HG.where(whole, ms) for ms in (-40, 150, 9999)])
both = HG.plan([ONE, TWO], [(50, 200, 300), (20, 100, 150)], gap_ms=130)
check("recordings joined: each one's film where its sound now lies, begun where its sound begins",
      both == [HG.Part(0, 200, "one.wav", "/p/one.avif", 50, 300), HG.Part(330, 430, "two.wav", "/p/two.avif", 20, 150)], both)
check("the first film stands at the start of its sound before the words", HG.where(both, -1)[0] == "/p/one.avif"
      and near(HG.where(both, -1)[1], 50 / 300.0))
check("and moves with them", near(HG.where(both, 100)[1], 150 / 300.0))
check("between two recordings the one just said stands at the end of its sound",
      HG.where(both, 260)[0] == "/p/one.avif" and near(HG.where(both, 260)[1], 250 / 300.0))
check("then the next one's film takes over", HG.where(both, 380)[0] == "/p/two.avif" and near(HG.where(both, 380)[1], 70 / 150.0))
check("and stays at the end of its sound after the last word", near(HG.where(both, float("inf"))[1], 120 / 150.0)
      and HG.where(both, float("inf"))[0] == "/p/two.avif")
for label, found_, spans_, gap in (("a part with no film", [ONE, None], [(0, 9, 9), (0, 9, 9)], 130),
                                   ("no measure of the recordings", [ONE], None, None),
                                   ("a measure for another number of recordings", [ONE, TWO], [(0, 9, 9)], 130),
                                   ("a recording of no length", [ONE], [(0, 0, 0)], None),
                                   ("a measure that is not one", [ONE], [("a", "b")], None),
                                   ("two recordings said to be one played whole", [ONE, TWO], [(0, 9, 9), (0, 9, 9)], None),
                                   ("nothing", [], [], None)):
    check("%s: no films for the line, and no fault" % label, HG.plan(found_, spans_, gap) is None)
check("a line with no films is nowhere in one", HG.where(None, 100) is None and HG.where([], 100) is None)

print("== loudness, from the sound that is played ==")
sound = tone([(0.2, 0.0), (0.2, 1.0), (0.2, 0.25), (0.2, 0.0)])
found, length = HG.levels(sound)
check("a recording's length is read from it", abs(length - 800) <= 2, length)
check("one figure for each step of the recording", abs(len(found) - 800 // HG.LEVEL_STEP_MS) <= 1, len(found))
check("silence is nothing, the loudest moment is full", HG.level_at(found, 100) == 0.0 and HG.level_at(found, 300) > 0.95,
      (HG.level_at(found, 100), HG.level_at(found, 300)))
check("a quieter moment is between the two", 0.2 < HG.level_at(found, 500) < 0.8, HG.level_at(found, 500))
check("before the start and after the end there is no loudness", HG.level_at(found, -5) == 0.0 and HG.level_at(found, 5000) == 0.0)
quiet, _length = HG.levels(tone([(0.2, 0.0), (0.2, 0.05)]))
check("a quiet recording moves as much as a loud one", HG.level_at(quiet, 300) > 0.95, HG.level_at(quiet, 300))
for label, data in (("nothing", None), ("not a wave file", b"RIFFnope"), ("empty", b"")):
    check("%s has no loudness and no fault" % label, HG.levels(data) == (b"", 0), HG.levels(data))
check("the light is never out while it is shown, and full at the loudest",
      HG.pulse(0.0) == HG.PULSE_LOW and HG.pulse(1.0) == 1.0 and HG.PULSE_LOW < HG.pulse(0.5) < 1.0 and HG.pulse(7) == 1.0)

print("== the hologram's own light ==")
check("rows of the picture are dimmed in bands: three rows apart at the least, wider apart on a large screen",
      HG.scan_period(254) == 3 and HG.scan_period(508) == 6 and HG.scan_period(40) == 3 and HG.scan_period(0) == 3,
      [HG.scan_period(h) for h in (254, 508, 40, 0)])
check("one row in three at the usual size, starting where the phase says", HG.scan_rows(9, 0) == [0, 3, 6]
      and HG.scan_rows(9, 1) == [1, 4, 7], (HG.scan_rows(9, 0), HG.scan_rows(9, 1)))
check("thicker bands in a large picture", HG.scan_rows(508, 0)[:4] == [0, 1, 6, 7], HG.scan_rows(508, 0)[:4])
phases = [HG.scan_phase(index, 254) for index in range(8)]
check("the bands move down a row every few frames and come round again", phases == [0, 0, 1, 1, 2, 2, 0, 0], phases)
check("a bright line crosses the picture now and then, top to bottom",
      HG.sweep(0.0) == 0.0 and 0.4 < HG.sweep(HG.SWEEP_S / 2) < 0.6 and HG.sweep(HG.SWEEP_S + 0.1) is None
      and HG.sweep(HG.SWEEP_EVERY_S + 0.01) is not None and HG.sweep(-3) == 0.0)
shimmer = [HG.flicker(n / 200.0) for n in range(0, 2400)]
check("the light is never quite steady, and never out", HG.FLICKER_LOW <= min(shimmer) and max(shimmer) <= 1.0
      and len(set(round(v, 3) for v in shimmer)) > 10, (min(shimmer), max(shimmer)))
dips = sum(1 for a, b in zip(shimmer, shimmer[1:]) if b < 0.9 <= a)
check("now and then it dips for a moment, a few times in twelve seconds", 2 <= dips <= 12 and
      sum(1 for v in shimmer if v < 0.9) < len(shimmer) * 0.05, dips)
check("coming up it is drawn in from the top; going, it sinks away from the top; up, it is all there",
      HG.reveal(0.25, True) == (0.0, 0.25) and HG.reveal(0.25, False) == (0.75, 1.0) and HG.reveal(1.0, True) == (0.0, 1.0)
      and HG.reveal(1.0, False) == (0.0, 1.0) and HG.reveal(-1, True) == (0.0, 0.0) and HG.reveal(9, False) == (0.0, 1.0))
check("it is at full light by the time it is half drawn in", HG.shine(0.0) == 0.0 and HG.shine(0.25) == 0.5
      and HG.shine(0.5) == 1.0 and HG.shine(1.0) == 1.0 and HG.shine(None) == 0.0)
check("it shows whenever a voice speaks unless it is set to the overlay only",
      HG.clean_when(HG.WHEN_OVERLAY) == HG.WHEN_OVERLAY and HG.clean_when(HG.WHEN_VOICE) == HG.WHEN_VOICE
      and HG.clean_when(None) == HG.WHEN_VOICE and HG.clean_when("sometimes") == HG.WHEN_VOICE
      and sorted(value for _label, value in HG.WHEN) == [HG.WHEN_OVERLAY, HG.WHEN_VOICE])

print("== what is shown, moment by moment ==")
FRAME = HG.FRAME_MS / 1000.0
LAT = HG.LATENCY_MS / 1000.0
FILM = "/p/line.avif"


def run(timeline, start, seconds):
    """Look at the timeline every frame; the views, with their times."""
    out, now = [], start
    while now < start + seconds - 1e-9:
        out.append((round(now - start, 3), timeline.view(now)))
        now += FRAME
    return out


tl = HG.Timeline()
tl.films = {"celestia": {"line.wav": FILM}}
check("with nothing said there is nothing to show", tl.view(100.0) == HG.NOTHING and not tl.busy(100.0))
check("the speaker is told a voice has a film of a recording, so it measures only those",
      tl.films_for("celestia", ["/d/voice/celestia/line.wav.rrv"]) == [("line.wav", FILM)]
      and tl.films_for("celestia", ["/d/voice/celestia/line.wav", "/d/voice/celestia/other.wav"]) is None
      and tl.films_for("ship_computer", ["/d/voice/ship_computer/line.wav"]) is None
      and tl.films_for("celestia", []) is None and tl.films_for(None, ["x.wav"]) is None)
line = tl.line("celestia", sound, ["/d/voice/celestia/line.wav.rrv"], spans=[(200, 400, 800)])
check("a line knows its length, its loudness and its film", line.ms == length and line.levels == found
      and line.film == [HG.Part(0, 800, "line.wav", FILM, 0, 800)], line.film)
tl.sent(line, 100.0)
check("a line handed to the player is something to show", tl.busy(100.0))
view = tl.view(100.0)
check("the picture starts to come up at once, at the start of its film, with no sound yet",
      view.theme == "celestia" and 0.0 < view.alpha < 1.0 and view.film == (FILM, 0.0) and not view.speaking and view.rising, view)
views = run(tl, 100.0 + FRAME, 0.5)
check("it comes up smoothly to full", all(a[1].alpha <= b[1].alpha for a, b in zip(views, views[1:])) and views[-1][1].alpha == 1.0,
      [round(v.alpha, 2) for _t, v in views])
check("the film does not move before the player says the sound has started",
      all(v.film == (FILM, 0.0) and not v.speaking for _t, v in views))
check("how long it has been up is counted from when it came up", near(views[-1][1].age, views[-1][0] + FRAME, 0.01), views[-1][1].age)
tl.started(101.0)
check("nor in the moment between the player starting and the sound being heard", not tl.view(101.0 + LAT / 2).speaking)
moving = [tl.view(101.0 + LAT + ms / 1000.0).film for ms in (0, 200, 400, 790)]
check("then the film keeps step with the recording, from the moment the sound is heard",
      all(film[0] == FILM for film in moving) and all(near(film[1], part, 0.005) for film, part in zip(moving, (0.0, 0.25, 0.5, 0.9875))),
      moving)
check("and the light follows the loudness of the sound",
      tl.view(101.0 + LAT + 0.1).level == 0.0 and tl.view(101.0 + LAT + 0.3).level > 0.9 and tl.view(101.0 + LAT + 0.3).speaking)
tl.ended(101.9)
held = tl.view(101.9 + HG.HOLD_S * 0.5)
check("after the line the face stays a moment, at the end of its film", held.alpha == 1.0 and held.film == (FILM, 1.0)
      and held.rising and not held.speaking and tl.busy(101.9 + HG.HOLD_S * 0.5), held)
views = run(tl, 101.9 + HG.HOLD_S, HG.FADE_OUT_S + 0.2)
check("then goes smoothly to nothing", all(a[1].alpha >= b[1].alpha for a, b in zip(views, views[1:])) and views[-1][1] == HG.NOTHING,
      [round(v.alpha, 2) for _t, v in views])
check("and is known to be going, so it sinks away", any(0.0 < v.alpha < 1.0 and not v.rising for _t, v in views))
check("and with nothing left to show the window is asked nothing more", not tl.busy(103.5))

tl = HG.Timeline()
tl.films = {"celestia": {"line.wav": FILM}}
tl.sent(tl.line("celestia", sound, ["/d/voice/celestia/line.wav"], lead_ms=140, spans=[(0, 800, 800)]), 10.0)
tl.started(10.0)
check("a comm sound's lead-in is allowed for: the film begins that much later",
      tl.view(10.0 + LAT + 0.1).film == (FILM, 0.0) and near(tl.view(10.0 + LAT + 0.14 + 0.2).film[1], 0.25, 0.005),
      (tl.view(10.0 + LAT + 0.1).film, tl.view(10.0 + LAT + 0.14 + 0.2).film))
check("while the loudness is that of the sound as played", tl.view(10.0 + LAT + 0.3).level > 0.9)

tl = HG.Timeline()
tl.films = {"celestia": {"one.wav": "/p/one.avif", "two.wav": "/p/two.avif"}}
joined = tl.line("celestia", sound, ["/d/voice/celestia/one.wav", "/d/voice/celestia/two.wav"],
                 gap_ms=130, spans=[(50, 200, 300), (20, 100, 150)])
tl.sent(joined, 0.0)
tl.started(0.0)
seen = [tl.view(LAT + ms / 1000.0).film for ms in (100, 260, 380, 700)]
check("a line joined from two recordings shows the first one's film, holds it through the gap, then the second's",
      [film[0] for film in seen] == ["/p/one.avif", "/p/one.avif", "/p/two.avif", "/p/two.avif"]
      and near(seen[0][1], 0.5) and near(seen[1][1], 250 / 300.0) and near(seen[2][1], 70 / 150.0) and near(seen[3][1], 0.8), seen)
tl.ended(0.9)
check("and stands at the end of the last one once it is said", tl.view(1.0).film[0] == "/p/two.avif" and near(tl.view(1.0).film[1], 0.8))

tl = HG.Timeline()
tl.films = {"celestia": {"one.wav": "/p/one.avif"}}
half = tl.line("celestia", sound, ["/d/voice/celestia/one.wav", "/d/voice/celestia/two.wav"],
               gap_ms=130, spans=[(50, 200, 300), (20, 100, 150)])
check("a joined line with a part that has no film has none: a ring, never half a face", half.film is None)
check("nor has a line whose recordings were not measured", tl.line("celestia", sound, ["/d/voice/celestia/one.wav"]).film is None)
tl.sent(half, 0.0)
tl.started(0.0)
check("a line with no film is shown with none", tl.view(LAT + 0.3).film is None and tl.view(LAT + 0.3).speaking)
tl.ended(0.9)
check("and leaves none behind it", tl.view(1.0).film is None and tl.view(1.0).alpha > 0.0)

tl = HG.Timeline()
tl.sent(tl.line("celestia", sound, ["/d/voice/celestia/one.wav"]), 0.0)
tl.sent(tl.line("celestia", sound, ["/d/voice/celestia/two.wav"]), 0.0)
tl.started(0.1)
run(tl, 0.0, 0.9)
tl.ended(0.95)
tl.started(0.96)
lowest = min(v.alpha for _t, v in run(tl, 0.95, 0.8))
check("two lines one after the other never dip between them", lowest == 1.0, lowest)
tl.ended(1.9)
check("nothing is said after the last line ends", not tl.view(1.95).speaking)

tl = HG.Timeline()
tl.sent(tl.line("celestia", sound, []), 0.0)
check("a line the player never starts is let go", tl.busy(HG.START_WAIT_S - 0.1) and tl.view(HG.START_WAIT_S + 0.1).speaking is False)
run(tl, HG.START_WAIT_S + 0.1, HG.HOLD_S + HG.FADE_OUT_S + 0.3)
check("and the picture goes: a silent player cannot hold it up", not tl.busy(HG.START_WAIT_S + 2.0))
tl = HG.Timeline()
tl.sent(tl.line("celestia", sound, []), 0.0)
tl.started(0.0)
check("a line the player never finishes is let go once it must be over",
      tl.view(0.5).speaking and not tl.view(length / 1000.0 + HG.END_GRACE_S + LAT + 0.1).speaking)

tl = HG.Timeline()
tl.films = {"celestia": {"line.wav": FILM}}
tl.sent(tl.line(None), 0.0)
check("a sound that is not a voice shows nothing", tl.view(0.0) == HG.NOTHING and not tl.busy(0.0))
tl.sent(tl.line("celestia", sound, ["/d/voice/celestia/line.wav"], spans=[(0, 800, 800)]), 0.0)
tl.started(0.0)
waiting_view = tl.view(0.3)
check("but takes its turn: the voice after it has not started yet, and waits at the start of its film",
      not waiting_view.speaking and waiting_view.alpha > 0.0 and waiting_view.film == (FILM, 0.0), waiting_view)
tl.ended(0.5)
tl.started(0.5)
check("and starts when the player reaches it", tl.view(0.5 + LAT + 0.3).speaking)

tl = HG.Timeline()
tl.sent(tl.line("windows"), 0.0)
tl.started(0.0)
beats = [tl.view(LAT + n * FRAME).level for n in range(40)]
check("a voice with no recording beats steadily between two levels",
      abs(min(beats) - HG.STEADY_LOW) < 0.05 and abs(max(beats) - HG.STEADY_HIGH) < 0.05 and tl.view(1.0).theme == "windows",
      (min(beats), max(beats)))

tl = HG.Timeline()
tl.view(0.0)
tl.sent(tl.line("celestia", sound, []), 600.0)
check("a look long after the last one still comes up from nothing, never jumps", 0.0 < tl.view(600.0).alpha < 0.5, tl.view(600.0).alpha)
tl.clear(600.1)
check("when the player has gone, nothing is being said", not tl.view(600.2).speaking)

print("== the pictures ==")
try:
    from PIL import Image, features
    AVIF = bool(features.check("avif"))
except ImportError:
    Image, AVIF = None, False
check("Pillow is here to make pictures for the checks", Image is not None)
import time            # noqa: E402

KEY = (1, 2, 3)
COLOURS = ((200, 30, 30), (30, 200, 30), (30, 30, 200), (240, 240, 240))


def wait_for(cond, seconds=8.0):
    until = time.time() + seconds
    while time.time() < until:
        if cond():
            return True
        time.sleep(0.01)
    return bool(cond())


def reel(colours=COLOURS, size=(40, 54), kind="PNG", clear_edge=5):
    """A made-up film's bytes: one flat colour a frame, clear down its left
    edge. An animated PNG by default, which keeps every colour exactly."""
    frames = []
    for colour in colours:
        frame = Image.new("RGBA", size, tuple(colour) + (255,))
        frame.paste((0, 0, 0, 0), (0, 0, clear_edge, size[1]))
        frames.append(frame)
    out = io.BytesIO()
    frames[0].save(out, kind, save_all=True, append_images=frames[1:], duration=40)
    return out.getvalue()


if Image:
    check("the box is filled as far as the picture's shape allows, standing on its bottom edge",
          HG.fit(190, 254, 40, 54) == (188, 254, 1, 0) and HG.fit(300, 100, 40, 54) == (74, 100, 113, 0)
          and HG.fit(100, 300, 40, 54) == (100, 135, 0, 165) and HG.fit(0, 0, 0, 0) == (1, 1, 0, 0))
    check("a colour is read from its name", HG.key_rgb("#010203") == KEY)
    soft = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    soft.paste((200, 100, 50, 255), (2, 2, 6, 6))
    soft.putpixel((2, 2), (200, 100, 50, 100))
    flat = HG.keyed(soft, KEY, (8, 8))
    check("for the overlay's colour key: the picture's own colour, or exactly the key",
          flat.mode == "RGB" and flat.getpixel((0, 0)) == KEY and flat.getpixel((4, 4)) == (200, 100, 50), flat.getpixel((4, 4)))
    check("a pixel that is nearly clear is darker, never lighter", flat.getpixel((2, 2)) != KEY
          and all(a <= b for a, b in zip(flat.getpixel((2, 2)), (200, 100, 50))), flat.getpixel((2, 2)))
    big = HG.keyed(soft, KEY, (64, 64))
    odd = [pixel for pixel in set(big.getdata()) if pixel != KEY and pixel[2] < 3 and pixel != (0, 0, 0)]
    check("scaled first and keyed after: no pixel is a mix of the picture and the key", big.size == (64, 64) and not odd, odd[:4])
    gain = HG.scan_gain((8, 9), 1)
    check("the scan rows are a picture of their own: white, and dimmed along the rows named",
          gain.size == (8, 9) and gain.getpixel((3, 0)) == (255, 255, 255)
          and gain.getpixel((3, 1)) == (round(255 * HG.SCAN_GAIN),) * 3 and gain.getpixel((7, 4))[0] < 255)
    lit = Image.new("RGBA", (8, 9), (200, 100, 50, 255))
    lit.paste((0, 0, 0, 0), (0, 0, 2, 9))
    scanned = HG.keyed(lit, KEY, (8, 9), gain)
    check("they dim the picture's own pixels along those rows", scanned.getpixel((5, 0)) == (200, 100, 50)
          and scanned.getpixel((5, 1))[0] < 150 and scanned.getpixel((5, 4))[0] < 150, scanned.getpixel((5, 1)))
    check("and never touch the key, which must stay exact to be seen through",
          all(scanned.getpixel((0, y)) == KEY for y in range(9)))

    grey = Image.new("RGBA", (4, 1), (0, 0, 0, 0))
    for x, value in ((1, 10), (2, 127), (3, 250)):
        grey.putpixel((x, 0), (value, value, value, 255))
    one = HG.tint(grey, (255, 122, 24))
    check("a film in one colour, as the game shows a hologram: dark stays dark, the middle is the colour, the brightest nearly white",
          one.getpixel((1, 0))[0] < 40 and all(abs(a - b) <= 6 for a, b in zip(one.getpixel((2, 0))[:3], (255, 122, 24)))
          and min(one.getpixel((3, 0))[:3]) > 150 and one.getpixel((3, 0))[0] == 255, [one.getpixel((x, 0)) for x in range(4)])
    check("and what was clear is as clear as it was", one.getpixel((0, 0))[3] == 0 and one.getpixel((2, 0))[3] == 255)

    print("== a film's frames, made ready ==")
    STORE = {"/p/line.avif": reel(), "/p/broken.avif": b"not a film at all", "/p/empty.avif": b""}
    asked = []

    def reader(path):
        asked.append(path)
        return STORE.get(path)

    show = HG.Projector(read=reader, threaded=False)
    got = show.frame("/p/line.avif", 0.0, (190, 254), KEY)
    check("a film's first frame, scaled to the box and where it sits in it",
          isinstance(got, tuple) and got[0].size == (188, 254) and got[1:] == (1, 0), got if not isinstance(got, tuple) else got[1:])
    plain_row = next(y for y in range(254) if y not in HG.scan_rows(254, 0))
    dim_row = HG.scan_rows(254, 0)[1]
    check("in its own colours, keyed where it is clear", got[0].getpixel((100, plain_row)) == COLOURS[0]
          and got[0].getpixel((2, plain_row)) == KEY and got[0].getpixel((2, dim_row)) == KEY,
          (got[0].getpixel((100, plain_row)), got[0].getpixel((2, plain_row))))
    check("with its scan rows dimmed", got[0].getpixel((100, dim_row))[0] < COLOURS[0][0] - 40, got[0].getpixel((100, dim_row)))
    made = show.made
    check("a few frames past the one asked for are made ready with it", made == 1 + HG.AHEAD, made)
    again = show.frame("/p/line.avif", 0.0, (190, 254), KEY)
    check("the same moment asked again is the same picture, and nothing is made", again[0] is got[0] and show.made == made)
    frames = [show.frame("/p/line.avif", part, (190, 254), KEY)[0] for part in (0.26, 0.5, 0.99, 1.0)]
    rows = [next(y for y in range(254) if y not in HG.scan_rows(254, HG.scan_phase(index, 254))) for index in (1, 2, 3, 3)]
    check("how far through the film says which frame: the last one at the very end",
          [frame.getpixel((100, row)) for frame, row in zip(frames, rows)] == [COLOURS[1], COLOURS[2], COLOURS[3], COLOURS[3]],
          [frame.getpixel((100, row)) for frame, row in zip(frames, rows)])
    check("the film is opened once, however many of its frames are shown", asked == ["/p/line.avif"], asked)
    orange = show.frame("/p/line.avif", 0.0, (190, 254), KEY, (255, 122, 24))
    seen_colour = orange[0].getpixel((100, plain_row))
    check("asked for in the overlay's colour, the film is made in that one colour, and keyed as before",
          seen_colour != COLOURS[0] and seen_colour[0] > seen_colour[1] > seen_colour[2] and orange[0].getpixel((2, plain_row)) == KEY,
          seen_colour)
    check("the film in its own colours is still to be had", show.frame("/p/line.avif", 0.0, (190, 254), KEY)[0].getpixel((100, plain_row)) == COLOURS[0])
    other = show.frame("/p/line.avif", 0.0, (380, 508), KEY)
    check("a box of another size has its frames made for it", other[0].size == (376, 508) and other[1:] == (2, 0), other[0].size)
    check("a film that is not there is no picture, and no fault", show.frame("/p/gone.avif", 0.0, (190, 254), KEY) is None
          and show.frame("/p/empty.avif", 0.0, (190, 254), KEY) is None)
    check("a film that will not open is no picture, and is not tried again",
          show.frame("/p/broken.avif", 0.0, (190, 254), KEY) is None and show.frame("/p/broken.avif", 0.5, (190, 254), KEY) is None
          and asked.count("/p/broken.avif") == 1, asked)
    check("with no film named there is none", show.frame(None, 0.0, (190, 254), KEY) is None and show.frame("", 0.0, (190, 254), KEY) is None)
    check("and the film before is still shown after all that", isinstance(show.frame("/p/line.avif", 0.3, (190, 254), KEY), tuple))
    show.clear()
    check("with nothing on show the film and its pictures are let go", show._ready == {} and show._job is None)

    away = HG.Projector(read=reader)
    first = away.frame("/p/line.avif", 0.0, (190, 254), KEY)
    check("with a thread of its own the window is answered at once: the picture, or to wait for it",
          first == HG.WAIT or isinstance(first, tuple), first)
    check("and the picture is there a moment later", wait_for(lambda: isinstance(away.frame("/p/line.avif", 0.0, (190, 254), KEY), tuple)))
    check("made away from the window's thread", away._thread is not None and away._thread.name == "hologram" and away._thread.daemon)
    before = away.frame("/p/line.avif", 0.0, (190, 254), KEY)
    check("a later moment is shown as soon as it is made, the frame before it until then",
          wait_for(lambda: away.frame("/p/line.avif", 0.99, (190, 254), KEY)[0] is not before[0]))
    check("a broken film is the ring there too", wait_for(lambda: away.frame("/p/broken.avif", 0.0, (190, 254), KEY) is None))
    away.stop()
    check("stopped, its thread is gone", away._thread is None)

    if AVIF:
        STORE["/p/real.avif"] = reel(kind="AVIF", clear_edge=0)
        real_show = HG.Projector(read=reader, threaded=False)
        got = real_show.frame("/p/real.avif", 0.6, (80, 108), KEY)
        colour = got[0].getpixel((40, next(y for y in range(108) if y not in HG.scan_rows(108, HG.scan_phase(2, 108))))) \
            if isinstance(got, tuple) else None
        check("a film in the kind a pack carries opens and plays the same way",
              colour is not None and all(abs(a - b) <= 24 for a, b in zip(colour, COLOURS[2])), colour)
    else:
        print("  SKIP  this Pillow cannot open the kind of film a pack carries")

print("== what stands for a voice with no film ==")
check("there are four things to pick from, the target hologram unless another is picked",
      [value for _label, value in HG.SIGNS] == [HG.SIGN_TARGET, HG.SIGN_SCANNER, HG.SIGN_PORTRAIT, HG.SIGN_NONE]
      and HG.clean_sign(None) == HG.SIGN_TARGET and HG.clean_sign("arcs") == HG.SIGN_TARGET
      and all(HG.clean_sign(value) == value for _label, value in HG.SIGNS))
check("and three boxes, the one like the comms panel unless another is picked",
      [value for _label, value in HG.FRAMES] == [HG.FRAME_COMMS, HG.FRAME_CARD, HG.FRAME_NONE]
      and HG.clean_frame(None) == HG.FRAME_COMMS and HG.clean_frame("round") == HG.FRAME_COMMS
      and all(HG.clean_frame(value) == value for _label, value in HG.FRAMES))
check("a voice is named in capitals; Windows' own speech is nobody's voice",
      HG.caption("ship_computer") == "SHIP COMPUTER" and HG.caption("Celestia") == "CELESTIA"
      and HG.caption("windows") == "COMMS" and HG.caption(None) == "")
for kind in (HG.SIGN_TARGET, HG.SIGN_SCANNER, HG.SIGN_PORTRAIT):
    for voice in ("celestia", "ship_computer", "flight_controller", "on_air", "windows", ""):
        loop = HG.sign_frames(kind, voice)
        inside = all(0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 for frame in loop for _w, line in frame for x, y in line)
        whole = all(len(line) >= 2 and weight in (0, 1) for frame in loop for weight, line in frame)
        bright = all(any(weight for weight, _line in frame) for frame in loop)
        check("%s for %s: a loop of line drawings, every line inside the box, some of each bright" % (kind, voice or "nobody"),
              len(loop) >= 1 and inside and whole and bright and HG.sign_most(kind, voice) == max(len(f) for f in loop),
              (len(loop), inside, whole, bright))
check("nothing at all can be picked: only a voice with films is shown then",
      HG.sign_frames(HG.SIGN_NONE, "celestia") == () and HG.sign_at(HG.SIGN_NONE, "celestia", 3.0) == (0, ())
      and HG.sign_most(HG.SIGN_NONE, "celestia") == 0)
globe, station = HG.sign_frames(HG.SIGN_TARGET, "celestia"), HG.sign_frames(HG.SIGN_TARGET, "flight_controller")
check("the target hologram turns: a body for most voices, a station's solid for the flight controller",
      len(globe) > 12 and globe[0] != globe[1] and len(station) > 12 and station[0] != station[1] and globe[0] != station[0]
      and all(len(frame) == 24 and all(len(line) == 2 for _w, line in frame) for frame in station))
check("the far side of it is drawn dim, the near side bright", {w for w, _l in globe[0]} == {0, 1} and {w for w, _l in station[0]} == {0, 1})
check("its loop joins up: the last frame is one step short of the first", globe[-1] != globe[0] and len(globe) * 45.0 / len(globe) == 45.0)
scanner = HG.sign_frames(HG.SIGN_SCANNER, "celestia")
check("the scanner's disc stays put while a ring goes out from its middle",
      all(frame[:-1] == scanner[0][:-1] for frame in scanner) and scanner[0][-1] != scanner[5][-1]
      and max(x for x, _y in scanner[-1][-1][1]) > max(x for x, _y in scanner[0][-1][1]))
check("the portrait is one drawing: a helmet for most, a headset for the flight controller and the radio",
      len(HG.sign_frames(HG.SIGN_PORTRAIT, "celestia")) == 1
      and HG.sign_frames(HG.SIGN_PORTRAIT, "celestia") == HG.sign_frames(HG.SIGN_PORTRAIT, "ship_computer")
      and HG.sign_frames(HG.SIGN_PORTRAIT, "flight_controller") == HG.sign_frames(HG.SIGN_PORTRAIT, "on_air")
      and HG.sign_frames(HG.SIGN_PORTRAIT, "celestia") != HG.sign_frames(HG.SIGN_PORTRAIT, "on_air"))
at_0, at_1 = HG.sign_at(HG.SIGN_TARGET, "celestia", 0.0), HG.sign_at(HG.SIGN_TARGET, "celestia", 1.0)
check("which drawing shows is found from how long the box has been up, and comes round again",
      at_0[0] == 0 and at_1[0] == HG.SIGN_FPS and at_1[1] == globe[HG.SIGN_FPS]
      and HG.sign_at(HG.SIGN_TARGET, "celestia", len(globe) / float(HG.SIGN_FPS))[0] == 0
      and HG.sign_at(HG.SIGN_TARGET, "celestia", -5)[0] == 0)

print("== the speaker tells what is played, and when ==")
import subprocess      # noqa: E402

import audiodev as AD      # noqa: E402
import commfx as CFX       # noqa: E402
import voice as VO         # noqa: E402
import voiceblocks as VB   # noqa: E402

APP = os.path.join(TMP, "app")
os.makedirs(os.path.join(APP, "voice", "celestia"))
ARRIVED = os.path.join(APP, "voice", "celestia", "arrived.wav")
PART_1 = os.path.join(APP, "voice", "celestia", "part_one.wav")
PART_2 = os.path.join(APP, "voice", "celestia", "part_two.wav")
SILENT = os.path.join(APP, "voice", "celestia", "silent.wav")
for path in (ARRIVED, PART_1, PART_2):
    with open(path, "wb") as handle:
        handle.write(tone([(0.05, 0.0), (0.2, 0.8), (0.05, 0.0)]))
with open(SILENT, "wb") as handle:
    handle.write(tone([(0.1, 0.0)]))
measured = VB.spans([ARRIVED, PART_1])
check("a recording is measured: how long before its sound, how long its sound is, how long it is in all",
      measured is not None and len(measured) == 2 and abs(measured[0][0] - 50) <= 2 and abs(measured[0][1] - 200) <= 3
      and measured[0][2] == 300 and measured[0] == measured[1], measured)
JOINED = os.path.join(TMP, "joined.wav")
check("by the rule recordings are joined with: the join is as long as the sounds and the gaps between them",
      VB.join_wavs([ARRIVED, PART_1], JOINED, VB.JOIN_GAP_MS) is True
      and abs(HG.levels(open(JOINED, "rb").read())[1] - (measured[0][1] + VB.JOIN_GAP_MS + measured[1][1])) <= 3,
      HG.levels(open(JOINED, "rb").read())[1] if os.path.isfile(JOINED) else None)
check("a recording that is only silence, or is not there, has no measure - as it has no join",
      VB.spans([ARRIVED, SILENT]) is None and VB.spans([os.path.join(TMP, "gone.wav")]) is None and VB.spans([]) is None)
STANDIN = os.path.join(TMP, "standin.py")
with open(STANDIN, "w", encoding="utf-8") as handle:
    handle.write("import sys, time\n"
                 "mode = sys.argv[1]\n"
                 "while True:\n"
                 "    line = sys.stdin.buffer.readline()\n"
                 "    if not line:\n"
                 "        break\n"
                 "    if line[:1] in (b'S', b'W', b'B') and mode != 'mute':\n"
                 "        sys.stderr.write('#< CLIXML\\nTx\\nT\\n'); sys.stderr.flush()\n"
                 "        time.sleep(float(mode))\n"
                 "        sys.stderr.write('U\\n'); sys.stderr.flush()\n")


def spawner(mode):
    def spawn():
        return subprocess.Popen([sys.executable, "-u", STANDIN, mode], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    return spawn


class Spy:
    """Stands where the hologram's timeline does, and writes down what it is told."""

    def __init__(self, broken=False, films=False):
        self.calls, self.lines, self.broken, self.films, self.wanted = [], [], broken, films, []

    def films_for(self, theme, sources):
        self.wanted.append((theme, list(sources)))
        return [("x", "y")] * len(sources) if self.films and sources else None

    def line(self, theme, sound=None, sources=(), lead_ms=0, gap_ms=None, spans=None):
        if self.broken:
            raise RuntimeError("the listener is broken")
        made = {"theme": theme, "sound": sound, "sources": list(sources), "lead_ms": lead_ms, "gap_ms": gap_ms,
                "spans": spans}
        self.lines.append(made)
        return made

    def sent(self, line, now):
        self.calls.append("sent")

    def started(self, now):
        self.calls.append("started")

    def ended(self, now):
        self.calls.append("ended")

    def clear(self, now=None):
        self.calls.append("clear")


with open(ARRIVED, "rb") as handle:
    ARRIVED_BYTES = handle.read()

spy = Spy()
sp = VO.Speaker(spawn=spawner("0.05"), folders=[APP])
sp.comms = False
sp.heard = spy
check("a line with a recording is said", sp.say_line("arrived", "celestia") is True)
check("whoever listens is told as the line is handed over, then as it starts, then as it is over",
      wait_for(lambda: spy.calls == ["sent", "started", "ended"]), spy.calls)
told = spy.lines[0] if spy.lines else {}
check("told whose voice it is and which recording", told.get("theme") == "celestia" and told.get("sources") == [ARRIVED], told.get("sources"))
check("told the very sound that is played", told.get("sound") == ARRIVED_BYTES)
check("a recording played as it is has no lead-in and is not a join", told.get("lead_ms") == 0 and told.get("gap_ms") is None,
      (told.get("lead_ms"), told.get("gap_ms")))
check("a voice with no film of the recording: the listener is asked, and the recording is not measured",
      spy.wanted == [("celestia", [ARRIVED])] and told.get("spans") is None, (spy.wanted, told.get("spans")))
check("what the player says that is not exactly its mark is not taken for one", spy.calls.count("started") == 1, spy.calls)

spy.calls, spy.lines = [], []
sp._sent(("JOIN", [PART_1, PART_2], "srv", False, "words"), "plain",
         {"theme": "celestia", "sources": [PART_1, PART_2], "gap_ms": VB.JOIN_GAP_MS})
check("recordings joined into one line are told as a join, with the gap between them",
      wait_for(lambda: "ended" in spy.calls) and spy.lines[0]["sources"] == [PART_1, PART_2]
      and spy.lines[0]["gap_ms"] == VB.JOIN_GAP_MS and spy.lines[0]["lead_ms"] == 0, spy.lines[0] if spy.lines else None)
check("and the sound told is the joined one", spy.lines and spy.lines[0]["sound"][:4] == b"RIFF" and spy.lines[0]["sound"] != ARRIVED_BYTES)

spy.calls, spy.lines = [], []
sp.say_text("Rig one down.")
check("words read by Windows' own speech are told as that voice, with no sound to follow",
      wait_for(lambda: "ended" in spy.calls) and spy.lines[0]["theme"] == VO.WINDOWS_THEME and spy.lines[0]["sound"] is None,
      spy.lines[0] if spy.lines else None)

spy.calls, spy.lines = [], []
sp.say_file(ARRIVED)
check("a sound that is not a voice is told as nobody's, and still takes its turn",
      wait_for(lambda: "ended" in spy.calls) and spy.lines[0]["theme"] is None and spy.calls == ["sent", "started", "ended"],
      (spy.lines[0] if spy.lines else None, spy.calls))
sp.close()
check("when the player goes, whoever listens is told nothing is being said", spy.calls[-1] == "clear", spy.calls)

spy = Spy(films=True)
sp = VO.Speaker(spawn=spawner("0.05"), folders=[APP])
sp.comms = False
sp.heard = spy
sp.say_line("arrived", "celestia")
check("a voice with a film of the recording: the recording is measured and the listener told",
      wait_for(lambda: "ended" in spy.calls) and spy.lines[0]["spans"] == VB.spans([ARRIVED]), spy.lines[0]["spans"] if spy.lines else None)
spy.calls, spy.lines = [], []
sp._sent(("JOIN", [PART_1, PART_2], "srv", False, "words"), "plain",
         {"theme": "celestia", "sources": [PART_1, PART_2], "gap_ms": VB.JOIN_GAP_MS})
check("and each recording of a join", wait_for(lambda: "ended" in spy.calls) and spy.lines[0]["spans"] == VB.spans([PART_1, PART_2]),
      spy.lines[0]["spans"] if spy.lines else None)
sp.close()

spy = Spy()
sp = VO.Speaker(spawn=spawner("0.05"), folders=[APP], cache_dir=os.path.join(TMP, "cache"))
sp.comms = True
sp.heard = spy
sp.say_line("arrived", "celestia", place="srv")
check("a line given its comm sound is told with the comm sound's lead-in",
      wait_for(lambda: "ended" in spy.calls) and spy.lines[0]["lead_ms"] == int(round(CFX.PRE_S * 1000))
      and spy.lines[0]["sources"] == [ARRIVED] and spy.lines[0]["sound"] != ARRIVED_BYTES,
      (spy.lines[0]["lead_ms"], spy.lines[0]["sources"]) if spy.lines else None)
sp.close()

spy = Spy()
sp = VO.Speaker(spawn=spawner("mute"), folders=[APP])
sp.comms = False
sp.heard = spy
sp.say_line("arrived", "celestia")
check("a player that says nothing back: the line is still told as handed over",
      wait_for(lambda: spy.calls == ["sent"]) and wait_for(lambda: sp.sent == 1), spy.calls)
sp.close()

broken = Spy(broken=True)
sp = VO.Speaker(spawn=spawner("0.05"), folders=[APP])
sp.comms = False
sp.heard = broken
check("a listener that fails is never a fault in what is said",
      sp.say_line("arrived", "celestia") is True and wait_for(lambda: sp.sent == 1) and sp.problem() == "", sp.problem())
sp.close()

real = HG.Timeline()
real.films = {"celestia": {"arrived.wav": "/p/arrived.avif"}}
sp = VO.Speaker(spawn=spawner("0.6"), folders=[APP])
sp.comms = False
sp.heard = real


def halfway():
    view = real.view(time.monotonic())
    return view.speaking and view.film is not None and view.film[0] == "/p/arrived.avif" and view.film[1] > 0.3


sp.say_line("arrived", "celestia")
check("with the real timeline listening, the film moves on while the player plays", wait_for(halfway, 5.0))
check("and it is at rest again once the player says the line is over",
      wait_for(lambda: not real.view(time.monotonic()).speaking, 5.0))
sp.close()

for label, script in (("the player's script", VO.SPEECH_SCRIPT), ("the script that plays on a chosen device", AD.DEVICE_SPEECH_SCRIPT)):
    lines = script.split("\n")
    plays = [i for i, text in enumerate(lines) if ".PlaySync()" in text or "$player.Play()" in text
             or ("$voice.Speak($rest)" in text and "SetOutputToWaveFile" not in lines[i - 1])]
    marked = [i for i in plays if "WriteLine('T')" in lines[i] or "WriteLine('T')" in lines[i - 1]]
    check("%s says a sound is starting just before every place one is played" % label, plays and marked == plays,
          [lines[i].strip() for i in plays if i not in marked])
    over = "if ($what -eq 'S' -or $what -eq 'W' -or $what -eq 'B') { [Console]::Error.WriteLine('U') }"
    at = script.find(over)
    check("%s says a line is over whether it played or not, and only for a line that is a sound" % label,
          at > 0 and script.rfind("finally {", 0, at) > script.rfind("catch {", 0, at) > 0)
check("the speaker reads those two marks and no others", (VO.PLAY_STARTS, VO.PLAY_OVER) == ("T", "U"))

print("== the hologram comes with the voice's pack ==")
import hashlib         # noqa: E402

import packs as PK     # noqa: E402

check("the pack's folder for it is the one the hologram looks in", PK.HOLOGRAM_FOLDER == HG.FOLDER
      and PK.HOLOGRAM_KINDS == (HG.FILM,))
kept = PK.store_path("root", "celestia", "hologram/arrived.avif")
check("a film is kept sealed, under the voice's hologram folder",
      kept == os.path.join("root", "voice", "celestia", "hologram", "arrived.avif") + PK.SEALED, kept)
check("and so is the film of a recording in a folder of the pack",
      PK.store_path("root", "celestia", "hologram/chatty/online-2.avif") is not None)
for bad in ("arrived.avif", "chatty/arrived.avif", "films/arrived.avif", "hologram/arrived.png", "hologram/tracks.json",
            "hologram/a/b/c.avif", "hologram/run.exe", "hologram/arrived.avif.exe", "hologram/../arrived.avif", "hologram"):
    check("nothing but a recording is kept outside that folder, and only films in it: %s" % bad,
          PK.store_path("root", "celestia", bad) is None)
check("a recording is still kept wherever it is in the pack", PK.store_path("root", "celestia", "chatty/online-2.wav") is not None)

if Image:
    DATA = os.path.join(TMP, "data")
    served = {"hologram/arrived.avif": reel(), "hologram/chatty/online-2.avif": reel(COLOURS[:2]),
              "arrived_2.wav": tone([(0.1, 0.5)])}
    listing = {"packs": [{"pack": "celestia", "files": [
        {"name": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)} for name, data in sorted(served.items())]}]}
    vault = PK.Vault(os.path.join(DATA, "keys"), protect=PK.PlainProtector())
    done = PK.sync(listing, lambda pack, name: served[name], DATA, vault)
    check("a pack's films are fetched with its recordings", done["got"] == 3 and done["failed"] == 0, done)
    got = HG.films([APP, DATA], "celestia")
    check("and found where they were kept, sealed", sorted(got) == ["arrived.wav", "chatty/online-2.wav"]
          and all(path.endswith(HG.FILM + PK.SEALED) for path in got.values()), got)
    sealed_show = HG.Projector(read=lambda path: HG.read_file(path, vault), threaded=False)
    picture = sealed_show.frame(got["arrived.wav"], 0.0, (40, 54), KEY)
    check("a film opens through the pack's seal", isinstance(picture, tuple) and picture[0].getpixel((20, 1)) == COLOURS[0],
          picture if not isinstance(picture, tuple) else picture[0].getpixel((20, 1)))
    check("and without the seal's key it is the ring", HG.read_file(got["arrived.wav"], None) is None
          and HG.Projector(threaded=False).frame(got["arrived.wav"], 0.0, (40, 54), KEY) is None)
    with open(got["arrived.wav"], "rb") as handle:
        check("a film kept on disk is not a film anyone can open", handle.read(8) != served["hologram/arrived.avif"][:8])

print("== the hologram's box on the overlay ==")
import overlay as OV       # noqa: E402

OV.PLATFORM = OV.WindowPlatform(windows=False)     # nothing of Windows is asked in these checks


class Win:
    """A stand-in window: writes down what it is told."""

    def __init__(self, width, height):
        self.width, self.height, self.calls = width, height, []

    def winfo_width(self):
        return self.width

    def winfo_height(self):
        return self.height

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080

    def withdraw(self):
        self.calls.append(("withdraw",))

    def deiconify(self):
        self.calls.append(("deiconify",))

    def lift(self):
        self.calls.append(("lift",))

    def attributes(self, name, value):
        self.calls.append((name, value))

    def destroy(self):
        self.calls.append(("destroy",))


class Canvas:
    """A stand-in canvas: writes down what is drawn on it."""

    def __init__(self):
        self.calls = []

    def winfo_exists(self):
        return 1

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)

        def record(*args, **kwargs):
            self.calls.append((name, args, kwargs))
        return record


class FakeTk:
    @classmethod
    def PhotoImage(cls, master=None, data=None):
        return "photo"


class Photo:
    """Stands where the toolkit's picture does: what it was made from, and
    what was written over it since."""

    def __init__(self, picture):
        self.first, self.pastes = picture, []

    def paste(self, picture):
        self.pastes.append(picture)


class Reel:
    """Stands where the projector does."""

    def __init__(self, answer):
        self.answer, self.asked, self.cleared = answer, [], 0

    def frame(self, path, part, size, key, colour=None):
        self.asked.append((path, part, size, key, colour))
        return self.answer(path, part) if callable(self.answer) else self.answer

    def clear(self):
        self.cleared += 1


def overlay_with_hologram(settings=None, size=(190, 254)):
    options = {"overlay_click_through": True, "overlay_opacity": 0.8, "overlay_only_over_game": False}
    options.update(settings or {})
    over = OV.Overlay(app=None, tk_module=FakeTk, settings=options)
    strip = OV.Panel(over, OV.STRIP)
    strip.window, strip.canvas = Win(600, 80), Canvas()
    over.panels[OV.STRIP] = strip
    over._shown = True
    panel = OV.Panel(over, OV.HOLOGRAM)
    panel.window, panel.canvas = Win(*size), Canvas()
    over.holo_panel = panel
    over.photos = []
    over.holo_make_photo = lambda picture: over.photos.append(Photo(picture)) or over.photos[-1]
    return over, panel


def told_to(panel):
    """What the window and the canvas were told since last asked: the
    canvas as "what:which" - "create_oval:ring0", "coords:cover"."""
    win, canvas = panel.window.calls[:], []
    for name, args, kwargs in panel.canvas.calls:
        which = kwargs.get("tags", args[:1] if args and isinstance(args[0], str) else ("",))
        canvas.append("%s:%s" % (name, which[0] if isinstance(which, tuple) else which))
    panel.window.calls[:] = []
    panel.canvas.calls[:] = []
    return win, canvas


V = HG.View


def drawn(panel):
    """Every colour and every word the canvas has been handed since last asked."""
    colours, words = set(), []
    for _name, _args, kwargs in panel.canvas.calls:
        colours.update(value for key, value in kwargs.items() if key in ("fill", "outline") and value)
        if kwargs.get("text"):
            words.append(kwargs["text"])
    return colours, words


def lines_of(canvas):
    return [c for c in canvas if c.startswith("create_line:s") and c != "create_line:sweep"]


if Image:
    PICS = [Image.new("RGB", (182, 223), colour) for colour in COLOURS]
    SHIP = HG.sign_most(HG.SIGN_TARGET, "ship_computer")
    over, panel = overlay_with_hologram()
    over.hologram_apply(force=True)
    win, canvas = told_to(panel)
    check("locked, with nobody speaking, the box is out of sight", ("withdraw",) in win and ("deiconify",) not in win, win)
    check("and nothing more is asked of it while that stays so",
          over.set_hologram(HG.NOTHING) is False and over.hologram_apply() is False and told_to(panel) == ([], []))

    check("when a voice speaks the box comes up", over.set_hologram(V("ship_computer", 0.5, None, 0.0, False, True, 0.2)) is True)
    colours, words = drawn(panel)
    win, canvas = told_to(panel)
    check("on top, without taking the keyboard, with the target hologram's lines in it and no picture",
          ("deiconify",) in win and ("lift",) in win and len(lines_of(canvas)) == SHIP and "create_image:holo" not in canvas,
          (win, len(lines_of(canvas))))
    check("in the overlay's instrument colour, the one every card wears - never its telemetry colour",
          OV.ORANGE in colours and OV.CYAN not in colours, colours)
    check("in a box like the game's comms panel: an outline, a bar across the top, the voice's name in it",
          canvas.count("create_rectangle:frame") == 2 and words == ["SHIP COMPUTER"], (canvas.count("create_rectangle:frame"), words))
    check("with the see-through rows a hologram is drawn in", canvas.count("create_line:rows") > 20, canvas.count("create_line:rows"))
    check("as bright as its coming up, the overlay's own opacity and its shimmer make it, dim while silent",
          ("-alpha", round(0.8 * HG.shine(0.5) * HG.PULSE_LOW * HG.flicker(0.2), 2)) in win, win)
    check("half drawn in: the lower half is covered, and the bright line is at the edge of what shows",
          "coords:cover" in canvas and "coords:sweep" in canvas and over._holo_state[3] == (0, 127) and over._holo_state[4] == 127,
          over._holo_state)
    check("locked, it has no handles", canvas.count("create_text:name") == 1
          and len([c for c in canvas if c.startswith("create_text")]) == 1, [c for c in canvas if c.startswith("create_text")])
    check("the same thing to show touches nothing", over.set_hologram(V("ship_computer", 0.5, None, 0.0, False, True, 0.2)) is False
          and told_to(panel) == ([], []))
    over.set_hologram(V("ship_computer", 1.0, None, 0.0, True, True, 2.0))
    told_to(panel)
    over.set_hologram(V("ship_computer", 1.0, None, 0.8, True, True, 2.0))
    win, canvas = told_to(panel)
    check("louder is brighter: only the window's light changes", canvas == []
          and win == [("-alpha", round(0.8 * HG.pulse(0.8) * HG.flicker(2.0), 2))], (win, canvas))
    over.set_hologram(V("ship_computer", 1.0, None, 0.8, True, True, 2.0 + 1.0 / HG.SIGN_FPS))
    win, canvas = told_to(panel)
    check("a moment on, the hologram has turned: its lines are moved, none is drawn again",
          canvas and all(c.startswith(("coords:s", "itemconfigure:s")) for c in canvas), canvas[:6])
    over.set_hologram(V("ship_computer", 1.0, None, 0.8, True, True, HG.SWEEP_EVERY_S + HG.SWEEP_S / 2))
    told_to(panel)
    check("now and then the bright line crosses it", 100 < over._holo_state[4] < 154, over._holo_state)
    over.set_hologram(V("ship_computer", 0.4, None, 0.0, False, False, 9.0))
    told_to(panel)
    check("going, the top of it is covered: it sinks away", over._holo_state[3] == (152, 254), over._holo_state)
    over.set_hologram(HG.NOTHING)
    win, canvas = told_to(panel)
    check("when it has gone the box is out of sight again", win == [("withdraw",)] and canvas == [], (win, canvas))

    for sign, voice in ((HG.SIGN_SCANNER, "on_air"), (HG.SIGN_PORTRAIT, "flight_controller"), (HG.SIGN_TARGET, "flight_controller")):
        over.settings["hologram_sign"] = sign
        over.set_hologram(V(voice, 1.0, None, 0.5, True, True, 2.0))
        colours, words = drawn(panel)
        canvas = told_to(panel)[1]
        check("picked in Settings, %s is drawn for %s, in the same colour, under its name" % (sign, voice),
              len(lines_of(canvas)) == HG.sign_most(sign, voice) and words == [HG.caption(voice)] and OV.CYAN not in colours,
              (len(lines_of(canvas)), words))
        over.set_hologram(HG.NOTHING)
        told_to(panel)
    over.settings["hologram_sign"] = HG.SIGN_NONE
    check("with nothing picked for a voice with no film, the box stays down while it speaks",
          over.set_hologram(V("ship_computer", 1.0, None, 0.5, True, True, 2.0)) in (True, False)
          and ("deiconify",) not in told_to(panel)[0])
    over.set_hologram(HG.NOTHING)
    told_to(panel)
    over.settings["hologram_sign"] = HG.SIGN_TARGET

    over.settings["hologram_frame"] = HG.FRAME_CARD
    over.set_hologram(V("celestia", 1.0, None, 0.5, True, True, 2.0))
    colours, words = drawn(panel)
    canvas = told_to(panel)[1]
    check("the card: the overlay's own frame, the name under the picture, no bar",
          "create_rectangle:frame" not in canvas and words == ["CELESTIA"] and len([c for c in canvas if c.startswith("create_arc")]) >= 4,
          (words, [c for c in canvas if c.startswith("create_arc")][:2]))
    over.settings["hologram_frame"] = HG.FRAME_NONE
    over.set_hologram(V("celestia", 1.0, None, 0.5, True, True, 2.1))
    colours, words = drawn(panel)
    canvas = told_to(panel)[1]
    check("no box: only the hologram itself, no frame and no name",
          "create_rectangle:frame" not in canvas and words == [] and not [c for c in canvas if c.startswith("create_arc")]
          and len(lines_of(canvas)) == HG.sign_most(HG.SIGN_TARGET, "celestia"), (words, canvas[:5]))
    check("and it has the whole box to itself", over._holo_layout(190, 254)[1] == (2, 2, 186, 250), over._holo_layout(190, 254))
    over.settings["hologram_frame"] = HG.FRAME_COMMS
    over.set_hologram(HG.NOTHING)
    told_to(panel)

    INNER = over._holo_layout(190, 254)[1]
    check("in the comms box the picture sits under the bar, inside the outline", INNER == (4, 27, 182, 223), INNER)
    films = Reel(lambda path, part: (PICS[min(3, int(part * 4))], 1, 0))
    over.set_projector(films)
    told_to(panel)
    over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.0), 0.0, False, True, 2.0))
    colours, words = drawn(panel)
    win, canvas = told_to(panel)
    check("a voice with a film of what it is saying: the film's frame is in the box, under its name, and no sign",
          "create_image:holo" in canvas and not lines_of(canvas) and len(over.photos) == 1
          and over.photos[0].first is PICS[0] and words == ["CELESTIA"], canvas)
    check("the projector is asked for that film at that moment, for the picture's part of the box, the overlay's colour key - "
          "and in the overlay's own colour",
          films.asked[-1] == ("/p/line.avif", 0.0, INNER[2:], HG.key_rgb(OV.CHROMA), HG.key_rgb(OV.ORANGE)), films.asked[-1])
    over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.3), 0.0, True, True, 2.0))
    win, canvas = told_to(panel)
    check("the next frame is written over the same picture: nothing is made or drawn again",
          len(over.photos) == 1 and over.photos[0].pastes == [PICS[1]] and not [c for c in canvas if c.startswith("create_")]
          and ("deiconify",) not in win, (canvas, win))
    check("the same frame again touches nothing", over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.31), 0.0, True, True, 2.0)) is False
          and told_to(panel) == ([], []) and over.photos[0].pastes == [PICS[1]])
    over.settings["hologram_tint"] = False
    over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.6), 0.0, True, True, 2.0))
    check("switched to its own colours in Settings, the film is asked for as it was made", films.asked[-1][4] is None, films.asked[-1])
    over.settings["hologram_tint"] = True
    over.settings["hologram_sign"] = HG.SIGN_NONE
    over.set_hologram(HG.NOTHING)
    told_to(panel)
    check("with nothing picked for a voice with no film, a voice that has one is still shown",
          over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.0), 0.0, False, True, 2.0)) is True and ("deiconify",) in told_to(panel)[0])
    over.settings["hologram_sign"] = HG.SIGN_TARGET
    over.set_hologram(V("ship_computer", 1.0, None, 0.5, True, True, 2.0))
    win, canvas = told_to(panel)
    check("another voice with no film is its sign again", lines_of(canvas) and "create_image:holo" not in canvas, canvas[:4])
    over.set_projector(Reel(HG.WAIT))
    told_to(panel)
    over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.0), 0.0, False, True, 2.0))
    win, canvas = told_to(panel)
    check("while a film's first picture is being made the box is clear: no sign flashes up first",
          not lines_of(canvas) and "create_image:holo" not in canvas, canvas)
    over.set_projector(Reel(None))
    over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.0), 0.0, False, True, 2.0))
    check("a film that cannot be shown is the sign, never a fault", lines_of(told_to(panel)[1]))

    class Bad:
        def frame(self, *args):
            raise RuntimeError("the projector is broken")

        def clear(self):
            raise RuntimeError("the projector is broken")

    over.set_projector(Bad())
    over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.5), 0.0, True, True, 2.0))
    check("nor is a projector that fails", lines_of(told_to(panel)[1]))
    over.set_projector(films)
    over.set_hologram(HG.NOTHING)
    told_to(panel)

    blind, blind_panel = overlay_with_hologram()
    blind.set_projector(films)
    blind.holo_make_photo = lambda picture: 1 / 0
    told_to(blind_panel)
    blind.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.0), 0.0, False, True, 2.0))
    asked_before = len(films.asked)
    blind.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.3), 0.0, True, True, 2.1))
    check("where the toolkit cannot show a picture at all, the sign is shown from then on and no film asked for again",
          lines_of(told_to(blind_panel)[1]) and len(films.asked) == asked_before and blind._holo_blind is True)

    over._shown = False
    check("with the game not in front the box stays down even while a voice speaks",
          over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.5), 0.5, True, True, 2.0)) in (True, False)
          and ("deiconify",) not in told_to(panel)[0])
    over._shown = True
    over.set_hologram(HG.NOTHING)
    told_to(panel)

    over.settings["overlay_click_through"] = False
    over.settings["voice_theme"] = "on_air"
    over.hologram_apply(force=True)
    colours, words = drawn(panel)
    win, canvas = told_to(panel)
    check("unlocked, the box is up in full with the sign of the voice picked, its name and its handles, to be placed",
          ("deiconify",) in win and ("-alpha", 0.8) in win and lines_of(canvas) and "ON AIR" in words
          and len([c for c in canvas if c.startswith("create_rectangle")]) > 3 and over._holo_state[3] == (0, 254), (win, words))
    over.settings["hologram_sign"] = HG.SIGN_NONE
    over.hologram_apply(force=True)
    check("with nothing picked for a voice with no film, there is still something to see while it is placed",
          lines_of(told_to(panel)[1]))
    over.settings["hologram_sign"] = HG.SIGN_TARGET
    check("its box has no shape to bend", not [c for c in panel.canvas.calls if "shapectl" in str(c)]
          and panel._grab_shape(type("E", (), {"x": 100, "y": 5})(), 190, 254) is False)
    over.settings["overlay_click_through"] = True
    over.hologram_apply(force=True)
    check("locked again with nobody speaking, it is out of sight", ("withdraw",) in told_to(panel)[0])
    check("the hologram's window is one of the overlay's: locked, a click goes through it", panel.window in over.windows())

    over, panel = overlay_with_hologram()
    over.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.5), 0.5, True, True, 2.0))
    check("with nothing to make films ready, a voice is its sign", lines_of(told_to(panel)[1]))

    over, panel = overlay_with_hologram({"hologram": False})
    over.holo_panel = None
    over.open_hologram()
    check("switched off in Settings, there is no box", over.holo_panel is None
          and over.set_hologram(V("celestia", 1.0, None, 0.5, True, True, 2.0)) is False and not over.hologram_alone())
    check("it is on unless it is switched off", OV.Overlay(None, FakeTk, {}).hologram_on() and not over.hologram_on())

    print("== whenever a voice speaks, or only with the overlay ==")
    RING = V("ship_computer", 1.0, None, 0.5, True, True, 2.0)
    check("it is set to show whenever a voice speaks unless set otherwise", OV.Overlay(None, FakeTk, {}).hologram_alone()
          and not OV.Overlay(None, FakeTk, {"hologram_when": HG.WHEN_OVERLAY}).hologram_alone())
    check("with the overlay switched off altogether nothing is put over the game: no hologram either",
          not OV.Overlay(None, FakeTk, {"overlay_enabled": False}).hologram_alone()
          and OV.Overlay(None, FakeTk, {"overlay_enabled": True}).hologram_alone())
    over, panel = overlay_with_hologram({"hologram_when": HG.WHEN_VOICE, "overlay_enabled": False})
    over.panels = {}
    window = panel.window
    over.sync_hologram()
    check("so its box goes with the other boxes then", over.holo_panel is None and ("destroy",) in window.calls)
    over, panel = overlay_with_hologram({"hologram_when": HG.WHEN_VOICE})
    over.panels = {}
    over._shown = None
    over.sync_hologram()
    check("whenever a voice speaks: the box stays when the overlay's other boxes are taken down", over.holo_panel is panel)
    told_to(panel)
    check("and comes up for a voice with none of them there", over.set_hologram(RING) is True and ("deiconify",) in told_to(panel)[0])
    over.set_hologram(HG.NOTHING)
    check("and goes when the voice has done", ("withdraw",) in told_to(panel)[0])
    over.settings["overlay_click_through"] = False
    over.hologram_apply(force=True)
    check("unlocked with the other boxes down it is not put up to be placed: that is done with the overlay up",
          ("deiconify",) not in told_to(panel)[0])
    over.settings["overlay_click_through"] = True

    over, panel = overlay_with_hologram({"hologram_when": HG.WHEN_OVERLAY})
    check("only with the overlay: it is up with the other boxes", over.set_hologram(RING) is True and ("deiconify",) in told_to(panel)[0])
    over.panels = {}
    window = panel.window
    over.sync_hologram()
    check("and its box goes with them", over.holo_panel is None and ("destroy",) in window.calls)

    front_asked, front = [], [False]
    old_front = OV.foreground_is_game
    OV.foreground_is_game = lambda: front_asked.append(1) or front[0]
    try:
        over, panel = overlay_with_hologram({"hologram_when": HG.WHEN_VOICE, "overlay_only_over_game": True})
        over.panels = {}
        over._shown = None
        for n in range(12):
            over.set_hologram(V("ship_computer", 1.0, None, n / 12.0, True, True, 2.0))
        check("set to show only over the game, it stays down while another window is in front",
              ("deiconify",) not in told_to(panel)[0])
        check("and Windows is asked which window is in front once in a while, not at every frame", len(front_asked) == 1, len(front_asked))
        front[0] = True
        over._holo_front = (None, True)
        check("with the game in front it comes up", over.set_hologram(RING) is True and ("deiconify",) in told_to(panel)[0])
        front[0] = None
        over._holo_front = (None, True)
        over.set_hologram(HG.NOTHING)
        check("where Windows cannot be asked it shows, as the boxes do", over.set_hologram(RING) is True
              and ("deiconify",) in told_to(panel)[0])
    finally:
        OV.foreground_is_game = old_front

check("the hologram is not one of the boxes of words", OV.HOLOGRAM not in OV.PANEL_ORDER and OV.HOLOGRAM not in OV.DEFAULT_LAYOUT)
SCREENS = ((1024, 768), (1366, 768), (1600, 1000), (1920, 1080), (2560, 1080), (2560, 1440), (3440, 1440), (3840, 1080),
           (3840, 2160), (5120, 1440), (7680, 2160))
clash = []
for screen_w, screen_h in SCREENS:
    w, h, x, y = OV.panel_pixels(None, screen_w, screen_h, OV.HOLOGRAM)
    if x < 0 or y < 0 or x + w > screen_w or y + h > screen_h:
        clash.append(((screen_w, screen_h), "off the screen", (w, h, x, y)))
    for key in (OV.STRIP, OV.RADAR, OV.TARGETS, OV.STATUS, OV.GUIDE):
        ow, oh, ox, oy = OV.panel_pixels(OV.DEFAULT_LAYOUT[key], screen_w, screen_h, key)
        if x < ox + ow and ox < x + w and y < oy + oh and oy < y + h:
            clash.append(((screen_w, screen_h), key, (w, h, x, y), (ow, oh, ox, oy)))
check("where it starts it is on the screen and clear of the standard boxes, on every screen size", not clash, clash)
check("and never smaller than a face can be seen in", OV.min_panel(OV.HOLOGRAM) == OV.HOLOGRAM_MIN
      and OV.panel_pixels({"w": 0.0, "h": 0.0}, 1920, 1080, OV.HOLOGRAM)[:2] == OV.HOLOGRAM_MIN)

try:
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
except Exception as exc:                        # no Tk, or no display
    root = None
    print("  SKIP  no display to run the real toolkit on (%s)" % exc.__class__.__name__)
if root is not None and Image:
    def types(canvas):
        return sorted(set(canvas.type(item) for item in canvas.find_all()))

    real = OV.Overlay(root, tk, {"overlay_show_strip": True, "overlay_click_through": True, "overlay_only_over_game": False,
                                 "hologram_when": HG.WHEN_OVERLAY, "hologram_tint": False})
    real.show()
    root.update()
    check("on the real toolkit: the overlay opens a box for the hologram", real.holo_panel is not None and real.holo_panel.alive())
    check("out of sight until a voice speaks", not int(real.holo_panel.window.winfo_viewable()))
    real.set_projector(HG.Projector(read=lambda path: reel() if path == "/p/line.avif" else None, threaded=False))
    real.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.0), 1.0, True, True, 2.0))
    root.update()
    canvas = real.holo_panel.canvas
    check("up, with the film's frame in it, when its voice speaks", int(real.holo_panel.window.winfo_viewable()) == 1
          and "image" in types(canvas) and "oval" not in types(canvas), types(canvas))
    box_w, box_h = real.holo_panel.size()
    photo = real._holo_photo["photo"]
    inner = real._holo_layout(box_w, box_h)[1]
    fit_w, fit_h, _x, _y = HG.fit(inner[2], inner[3], 40, 54)
    spot = (fit_w // 2, next(y for y in range(fit_h) if y not in HG.scan_rows(fit_h, 0)))
    first_colour = tuple(photo._PhotoImage__photo.get(*spot))
    check("in the film's own colour, on the real toolkit's picture", first_colour == COLOURS[0], first_colour)
    made = real.holo_projector.made
    real.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.99), 1.0, True, True, 2.0))
    root.update()
    spot = (fit_w // 2, next(y for y in range(fit_h) if y not in HG.scan_rows(fit_h, HG.scan_phase(3, fit_h))))
    check("a later frame is written over the same picture", real._holo_photo["photo"] is photo
          and tuple(photo._PhotoImage__photo.get(*spot)) == COLOURS[3], tuple(photo._PhotoImage__photo.get(*spot)))
    real.set_hologram(V("ship_computer", 1.0, None, 0.6, True, True, 2.0))
    root.update()
    real.settings["hologram_tint"] = True
    real.set_hologram(V("celestia", 1.0, ("/p/line.avif", 0.0), 1.0, True, True, 2.0))
    root.update()
    spot = (fit_w // 2, next(y for y in range(fit_h) if y not in HG.scan_rows(fit_h, 0)))
    in_orange = tuple(real._holo_photo["photo"]._PhotoImage__photo.get(*spot))
    check("in the overlay's own colour unless that is switched off", in_orange != COLOURS[0] and in_orange[0] > in_orange[1] > in_orange[2],
          in_orange)
    check("with the voice's name in the bar of its box", [canvas.itemcget(item, "text") for item in canvas.find_withtag("name")] == ["CELESTIA"])
    real.set_hologram(V("ship_computer", 1.0, None, 0.6, True, True, 2.0))
    root.update()
    check("and a voice with no film draws its sign, in lines", "line" in types(canvas) and "image" not in types(canvas)
          and len(canvas.find_withtag("sign")) == HG.sign_most(HG.SIGN_TARGET, "ship_computer"), types(canvas))
    check("in the overlay's instrument colour", {canvas.itemcget(item, "fill") for item in canvas.find_withtag("sign")
                                                 if canvas.itemcget(item, "state") != "hidden"} <= {OV.ORANGE, OV.DIM})
    real.set_hologram(HG.NOTHING)
    root.update()
    check("out of sight again when nobody speaks", not int(real.holo_panel.window.winfo_viewable()))
    real.settings["hologram"] = False
    real.refresh_settings(real.settings)
    check("switched off in Settings and saved, the box is gone at once", real.holo_panel is None)
    real.settings["hologram"] = True
    real.refresh_settings(real.settings)
    check("and back when it is switched on again", real.holo_panel is not None)
    real.hide()
    check("set to the overlay only, the overlay switched off takes the hologram's box with it", real.holo_panel is None)
    real.settings["hologram_when"] = HG.WHEN_VOICE
    real.refresh_settings(real.settings)
    root.update()
    check("set to whenever a voice speaks and saved, its box is there with the overlay off",
          real.holo_panel is not None and real.holo_panel.alive() and not real.panels)
    check("out of sight while nobody speaks", not int(real.holo_panel.window.winfo_viewable()))
    real.set_hologram(V("ship_computer", 1.0, None, 0.6, True, True, 2.0))
    root.update()
    check("and up when a voice does, with none of the other boxes", int(real.holo_panel.window.winfo_viewable()) == 1
          and len(real.holo_panel.canvas.find_withtag("sign")) > 0)
    real.set_hologram(HG.NOTHING)
    real.show()
    root.update()
    real.hide()
    check("the overlay switched on and off again leaves it there", real.holo_panel is not None and real.holo_panel.alive())
    real.settings["hologram_when"] = HG.WHEN_OVERLAY
    real.refresh_settings(real.settings)
    check("set back to the overlay only, it goes", real.holo_panel is None)
    real.holo_projector.stop()
    root.destroy()

print("== the hologram on the stream ==")
import base64          # noqa: E402
import http.client     # noqa: E402
import re              # noqa: E402

import streamout as SO     # noqa: E402

tl = HG.Timeline()
tl.films = {"celestia": {"line.wav": FILM}}
check("with no voice speaking there is nothing for a page to show", tl.playing(5.0) is None)
tl.sent(tl.line(None), 5.0)
tl.sent(tl.line("celestia", sound, ["/d/voice/celestia/line.wav"], lead_ms=140, spans=[(0, 800, 800)]), 5.0)
waiting = tl.playing(5.1)
check("a voice waiting its turn behind another sound is told as handed over, not started",
      waiting and waiting["theme"] == "celestia" and waiting["since"] is None and waiting["n"] == 1, waiting)
tl.started(5.1)
tl.ended(5.2)
tl.started(5.3)
now_playing = tl.playing(5.3 + LAT + 0.25)
check("once its sound is heard a page is told how long ago that was", now_playing and abs(now_playing["since"] - 0.25) < 1e-6,
      now_playing and now_playing["since"])
check("with its length, its lead-in, its films by their recordings' names and its loudness",
      now_playing["ms"] == length and now_playing["lead_ms"] == 140 and now_playing["film"] == [[0, 800, "line.wav", 0, 800]]
      and now_playing["levels"] == found and now_playing["step_ms"] == HG.LEVEL_STEP_MS, now_playing)
check("never with where a film is kept on this PC", FILM not in json.dumps(now_playing["film"]))
tl.ended(6.2)
tl.sent(tl.line("celestia", sound, []), 6.3)
check("each voice line has the next number, so a page can tell a new line from the last", tl.playing(6.3)["n"] == 2)
check("a line with no film is told with none", tl.playing(6.3)["film"] == [])

check("the page is told nothing is being said", SO.hologram_state(None, {"celestia"}, 1000.0) == {"busy": False})
told = SO.hologram_state(now_playing, {"celestia"}, 1000.0, colour="#FFB545")
check("or which voice, its films, and when its sound started by this PC's clock",
      told["busy"] and told["voice"] == "celestia" and told["film"] == [[0, 800, "line.wav", 0, 800]] and told["start"] == 999750
      and told["n"] == 1, told)
check("the loudness goes as text a page can read back", base64.b64decode(told["levels"]) == found and told["step"] == HG.LEVEL_STEP_MS)
check("a colour is passed on only when it is one", told["colour"] == "#ffb545"
      and "colour" not in SO.hologram_state(now_playing, (), 1000.0, colour="red; }"))
check("a voice whose films the page cannot be given is told with none: its sign", SO.hologram_state(now_playing, set(), 1000.0)["film"] == [])
check("the page is told what stands for a voice with no film and whether a film is in the one colour, as Settings has them",
      told["sign"] == HG.SIGN_TARGET and told["tint"] is True
      and SO.hologram_state(now_playing, (), 1000.0, sign=HG.SIGN_SCANNER, tint=False)["sign"] == HG.SIGN_SCANNER
      and SO.hologram_state(now_playing, (), 1000.0, sign="nonsense", tint=0)["sign"] == HG.SIGN_TARGET
      and SO.hologram_state(now_playing, (), 1000.0, sign=HG.SIGN_NONE, tint=False)["tint"] is False)
check("a line not yet started has no start time", SO.hologram_state(waiting, (), 1000.0)["start"] is None)


def fetch(port, path, method="GET"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path)
        answer = conn.getresponse()
        return answer.status, dict(answer.getheaders()), answer.read()
    finally:
        conn.close()


server = SO.StreamServer(port=0)
ok, why = server.start()
check("the stream server starts for these checks", ok, why)
if ok:
    port = server.port
    status, headers, body = fetch(port, "/hologram")
    page = body.decode("utf-8")
    check("the hologram has a page of its own", status == 200 and headers.get("Content-Type", "").startswith("text/html")
          and "EDSMT - hologram" in page, status)
    check("under the same rule as the other pages: its own address and nothing else",
          headers.get("Content-Security-Policy") == SO.PAGE_POLICY and "http://" not in page and "https://" not in page)
    check("it has a clear background", "background: transparent" in page)
    check("it asks what the voice is saying ten times a second", 'fetch("hologram.json"' in page and "setTimeout(ask, 100)" in page)
    status, _headers, body = fetch(port, "/hologram.json")
    check("with nobody speaking the page is told so", status == 200 and json.loads(body) == {"busy": False}, body)
    check("what the page is told is handed over only when it changes",
          server.publish_hologram(told) is True and server.publish_hologram(dict(told)) is False
          and json.loads(fetch(port, "/hologram.json")[2]) == told)
    check("with no films handed over there is none to fetch", fetch(port, "/hologram/celestia/line.avif")[0] == 404)
    kept_at = {"/k/line": b"film-line", "/k/online": b"film-online"}
    read_from = []
    server.films = {"celestia": {"line.wav": "/k/line", "chatty/online-2.wav": "/k/online", "lost.wav": "/k/lost"}}
    server.read_film = lambda path: read_from.append(path) or kept_at.get(path)
    status, headers, body = fetch(port, "/hologram/celestia/line.avif")
    check("a film is served by its voice and its recording's name", status == 200 and headers.get("Content-Type") == "image/avif"
          and body == b"film-line", (status, body))
    check("one in a folder of the pack too", fetch(port, "/hologram/celestia/chatty/online-2.avif")[2] == b"film-online")
    check("read from where the app said it is kept, never from a path made of the address", read_from == ["/k/line", "/k/online"], read_from)
    for bad in ("/hologram/celestia/other.avif", "/hologram/celestia/line.wav", "/hologram/celestia/line.png", "/hologram/nobody/line.avif",
                "/hologram/celestia/../line.avif", "/hologram/celestia", "/hologram/%2e%2e/state.json", "/hologram/celestia/lost.avif",
                "/hologram/celestia//k/line"):
        check("nothing but a film that was handed over is served: %s" % bad, fetch(port, bad)[0] == 404, fetch(port, bad)[0])
    server.read_film = lambda path: 1 / 0
    check("a film that cannot be read is not found, never a fault", fetch(port, "/hologram/celestia/line.avif")[0] == 404)
    status, headers, body = fetch(port, "/hologram/sign/target/flight_controller.json")
    loop = json.loads(body) if status == 200 else {}
    station_loop = HG.sign_frames(HG.SIGN_TARGET, "flight_controller")
    check("a sign is handed to the page as its loop of line drawings, the very ones the overlay draws",
          status == 200 and headers.get("Content-Type", "").startswith("application/json") and loop.get("fps") == HG.SIGN_FPS
          and len(loop["frames"]) == len(station_loop)
          and loop["frames"][3][0] == [station_loop[3][0][0], [value for point in station_loop[3][0][1] for value in point]],
          (status, len(loop.get("frames") or ())))
    check("every sign and voice has one", all(fetch(port, "/hologram/sign/%s/%s.json" % (kind, voice))[0] == 200
                                              for kind in (HG.SIGN_TARGET, HG.SIGN_SCANNER, HG.SIGN_PORTRAIT)
                                              for voice in ("celestia", "on_air", "windows")))
    for bad in ("/hologram/sign/none/celestia.json", "/hologram/sign/arcs/celestia.json", "/hologram/sign/target/celestia",
                "/hologram/sign/target/../x.json", "/hologram/sign/target/Celestia%20x.json", "/hologram/sign/target/.json"):
        check("nothing else is a sign: %s" % bad, fetch(port, bad)[0] == 404, fetch(port, bad)[0])
    check("asked for its headers only, the page sends no body", fetch(port, "/hologram", "HEAD")[2] == b"")
    check("the other pages are as they were", fetch(port, "/overlay")[0] == 200 and fetch(port, "/state.json")[0] == 200)
    server.stop()

PAGE = SO.HOLOGRAM_PAGE


def page_number(name):
    hit = re.search(r"\b%s = ([0-9.]+)" % name, PAGE)
    return float(hit.group(1)) if hit else None


check("the page comes up, holds and goes as the overlay does",
      (page_number("FADE_IN"), page_number("HOLD"), page_number("FADE_OUT"))
      == (HG.FADE_IN_S * 1000, HG.HOLD_S * 1000, HG.FADE_OUT_S * 1000),
      (page_number("FADE_IN"), page_number("HOLD"), page_number("FADE_OUT")))
check("is as dim when silent", page_number("LOW") == HG.PULSE_LOW, page_number("LOW"))
check("has the same scan rows, bright line and shimmer",
      (page_number("SCAN_GAIN"), page_number("SCAN_EVERY"), page_number("SCAN_ROWS"), page_number("SWEEP_EVERY"), page_number("SWEEP"),
       page_number("FLICKER_LOW"))
      == (HG.SCAN_GAIN, HG.SCAN_EVERY, HG.SCAN_ROWS, HG.SWEEP_EVERY_S * 1000, HG.SWEEP_S * 1000, HG.FLICKER_LOW),
      [page_number(n) for n in ("SCAN_GAIN", "SCAN_EVERY", "SCAN_ROWS", "SWEEP_EVERY", "SWEEP", "FLICKER_LOW")])
check("asks for a film by its recording's name, as the kind a pack carries",
      '.replace(/\\.wav$/, "%s")' % HG.FILM in PAGE and SO.HOLOGRAM_FILM == HG.FILM and 'type: "image/avif"' in PAGE)
check("finds the frame from how far through the film it is, as the overlay does",
      "Math.floor(at.part * held.frames)" in PAGE and "(chosen.offset + into) / chosen.length" in PAGE)
check("and draws the voice's sign where it cannot play films, or where there is none",
      'typeof ImageDecoder === "undefined"' in PAGE and "drawSign(age)" in PAGE and '"hologram/sign/"' in PAGE
      and 'state.sign === "none"' in PAGE and "drawRing" not in PAGE)
check("shows a film in the one colour the same way: dark to the colour to nearly white",
      page_number("TINT_PALE") == 0.7 and "if (state.tint) { oneColour(ctx, x, y, pw, ph); }" in PAGE)
check("and starts in the overlay's instrument colour, never its telemetry colour",
      'colour = "%s"' % OV.BASE_THEME["ORANGE"] in PAGE and OV.BASE_THEME["CYAN"] not in PAGE)
check("and beats a voice with no loudness the same way",
      "%.2f + %.2f * (0.5 - 0.5 * Math.cos(2 * Math.PI * %.1f * t / 1000))" % (
          HG.STEADY_LOW, HG.STEADY_HIGH - HG.STEADY_LOW, HG.STEADY_HZ) in PAGE)

print("== in the app ==")
import edsmt as E      # noqa: E402


class FakeOverlay:
    def __init__(self, alone=False):
        self.holo_panel, self.views, self.holo_projector = object(), [], None
        self.alone, self.synced = alone, 0

    def set_hologram(self, view):
        self.views.append(view)

    def set_projector(self, projector):
        self.holo_projector = projector

    def hologram_alone(self):
        return self.alone

    def sync_hologram(self):
        self.synced += 1
        self.holo_panel = object()


class Stub:
    """Stands where the app does: only what the hologram's wiring reaches for."""

    def __init__(self, settings=None):
        self.settings = {"hologram": True, "voice_theme": "celestia"}
        self.settings.update(settings or {})
        self.holo = HG.Timeline()
        self.overlay = FakeOverlay()
        self.later, self.troubles = [], []

    def after(self, ms, call):
        self.later.append((ms, call))

    def trouble(self, stage, exc):
        self.troubles.append((stage, exc))

    supporter = True       # 1.204: the hologram comes with supporter voices

    def packs_allowed(self):
        return self.supporter

    def __getattr__(self, name):
        if name.startswith("hologram_") or name == "stream_colours":
            return getattr(E.EDSMT, name).__get__(self)
        raise AttributeError(name)


check("the hologram is switched on in a new install's settings, to show whenever a voice speaks",
      E.DEFAULT_SETTINGS.get("hologram") is True and E.DEFAULT_SETTINGS.get("hologram_when") == HG.WHEN_VOICE)
check("a new install starts on the target hologram, in a box like the comms panel, films in the overlay's colour",
      E.DEFAULT_SETTINGS.get("hologram_sign") == HG.SIGN_TARGET and E.DEFAULT_SETTINGS.get("hologram_frame") == HG.FRAME_COMMS
      and E.DEFAULT_SETTINGS.get("hologram_tint") is True)
app = Stub()
app._holo_look = time.monotonic() + 999
check("with no voice speaking the app's quick tick starts nothing", app.hologram_tick() is False and app.later == [] and app.overlay.views == [])
app.holo.sent(app.holo.line("celestia", sound, []), time.monotonic())
check("a line handed to the player starts the looking", app.hologram_tick() is True and app._holo_on is True)
check("the overlay is shown what there is at once", len(app.overlay.views) == 1 and app.overlay.views[0].alpha > 0)
check("and the next look is booked a frame on", app.later == [(HG.FRAME_MS, app.later[0][1])] and app.later[0][1] == app.hologram_frame, app.later)
check("while it runs, the quick tick does not start it twice", app.hologram_tick() is False and len(app.later) == 1)
app.holo.clear(time.monotonic())
until = time.time() + 5.0
while app._holo_on and time.time() < until:
    time.sleep(HG.FRAME_MS / 1000.0)
    app.later = []
    app.hologram_frame()
check("with nothing left to show the looking stops by itself", app._holo_on is False and app.later == [], app.later)
check("and the last thing the overlay was shown is nothing", app.overlay.views[-1] == HG.NOTHING)
check("none of it was a fault", app.troubles == [], app.troubles)

free = Stub()
free.supporter = False
free._holo_look = time.monotonic() + 999
free.holo.sent(free.holo.line("celestia", sound, []), time.monotonic())
check("without supporter voices a voice speaking starts nothing", free.hologram_tick() is False and free.later == []
      and free.overlay.views == [])
off = Stub({"hologram": False})
off._holo_look = time.monotonic() + 999
off.holo.sent(off.holo.line("celestia", sound, []), time.monotonic())
check("switched off in Settings, a voice speaking starts nothing", off.hologram_tick() is False and off.later == [] and off.overlay.views == [])
nobox = Stub()
nobox._holo_look = time.monotonic() + 999
nobox.overlay.holo_panel = None
nobox.holo.sent(nobox.holo.line("celestia", sound, []), time.monotonic())
check("with no box for it up and no stream page, nothing is started either", nobox.hologram_tick() is False and nobox.later == [])

old_folders = E.voice_folders
DATA2 = os.path.join(TMP, "data2")
base = os.path.join(DATA2, "voice", "celestia", HG.FOLDER)
os.makedirs(base)
with open(os.path.join(base, "arrived.avif"), "wb") as handle:
    handle.write(b"a film")
E.voice_folders = lambda packs=False: [DATA2]
try:
    loader = Stub()
    check("the app finds a voice's films where its recordings are", loader.hologram_load() is True)
    check("which there are goes to the timeline the speaker tells", sorted(loader.holo.films.get("celestia") or {}) == ["arrived.wav"]
          and loader.holo_films == loader.holo.films, loader.holo.films)
    check("what makes their frames ready goes to the overlay, and reads a film with this PC's key",
          isinstance(loader.overlay.holo_projector, HG.Projector) and loader.overlay.holo_projector is loader.holo_projector
          and loader.holo_projector.read == loader.hologram_read)
    check("a film is read from where it is kept", loader.hologram_read(os.path.join(base, "arrived.avif")) == b"a film")
    projector = loader.holo_projector
    check("nothing changed, nothing is handed over again", loader.hologram_load() is False and loader.holo_projector is projector)
    with open(os.path.join(base, "online.avif"), "wb") as handle:
        handle.write(b"another")
    loader._holo_look = 0.0
    loader.hologram_tick()
    check("the quick tick looks at the packs now and then, and takes a new film",
          sorted(loader.holo.films["celestia"]) == ["arrived.wav", "online.wav"] and loader._holo_look > time.monotonic())
    check("with the overlay's box there, it is left as it is", loader.overlay.synced == 0)
    alone = Stub()
    alone.overlay = FakeOverlay(alone=True)
    alone.overlay.holo_panel = None
    alone.hologram_load()
    check("set to show whenever a voice speaks, its box is opened without the overlay", alone.overlay.synced == 1
          and alone.overlay.holo_panel is not None)
    alone.hologram_load()
    check("once", alone.overlay.synced == 1)
    with_overlay_only = Stub()
    with_overlay_only.overlay.holo_panel = None
    with_overlay_only.hologram_load()
    check("set to the overlay only, it is not", with_overlay_only.overlay.synced == 0)
    for made_one in (loader, alone, with_overlay_only):
        made_one.holo_projector.stop()
finally:
    E.voice_folders = old_folders

source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the speaker tells the hologram's timeline", "self.voice.heard = self.holo" in source)
check("the quick tick is where a hologram is started from", re.search(r"finally:\n\s+self\.hologram_tick\(\)\n(?:\s+self\.\w+\(\)\n)*\s+self\.after\(FAST_TICK_MS, self\.fast_tick\)", source) is not None)
check("Settings has a tab for the hologram, after the overlay's", "Hologram" in E.SETTINGS_TABS
      and E.SETTINGS_TABS.index("Hologram") == E.SETTINGS_TABS.index("Overlay") + 1 and 'body = self.pages["Hologram"]' in source)
check("with its switch, when it shows, what a voice with no film shows, its box and the films' colour",
      'self._switch(body, "hologram", ' in source and 'self._choice(body, "hologram_when", "Show it", list(HOLO.WHEN))' in source
      and 'self._choice(body, "hologram_sign", "A voice with no film shows", list(HOLO.SIGNS))' in source
      and 'self._choice(body, "hologram_frame", "The box round it", list(HOLO.FRAMES))' in source
      and 'self._switch(body, "hologram_tint",' in source)
check("each of them explained", all(E.SETTING_TIPS.get(key) for key in ("hologram", "hologram_when", "hologram_sign", "hologram_frame", "hologram_tint")))
check("the stream's page is told the same choices, and the instrument colour", 'copy_stream_address("/hologram")' in source
      and 'sign=settings.get("hologram_sign"), tint=settings.get("hologram_tint", True) is not False' in source
      and '.get("orange", "")' in source)

print("== no face in this tree ==")
faces = []
for where_, _dirs, names in os.walk(REPO):
    if os.sep + ".git" in where_ or "__pycache__" in where_:
        continue
    for name in names:
        low = name.lower()
        if (os.sep + HG.FOLDER in where_ and low.endswith((".png", HG.FILM))) or low.endswith(HG.FILM) \
                or "hologram" in low and low.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4")):
            faces.append(os.path.relpath(os.path.join(where_, name), REPO))
check("no hologram picture or film is kept here: it comes with the voice's pack", not faces, faces)

print()
if fails:
    print("%d FAILED:" % len(fails))
    for label in fails:
        print("   " + label)
    sys.exit(1)
print("All hologram checks passed.")
