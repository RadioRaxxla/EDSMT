"""The Rhino's horn (1.204): one long, very low blast, as a ship's horn has,
for the channel point reward.

Made here from plain tones and an echo, so there is no recording to ship.
No window code.
"""
import array
import math
import os
import random
import sys
import wave

FILE = "rhino_ship_horn.wav"
RATE = 22050
BLAST_S, ECHO_S = 2.1, 1.6
RISE_S, FALL_S = 0.16, 0.35
# Each note: how high, how many harmonics, how fast they fade, how loud.
NOTES = ((73.4, 28, 0.9, 1.0), (73.9, 28, 0.9, 0.8), (110.0, 18, 1.0, 0.6))
ECHO_MS = (29.7, 37.1, 41.1, 43.7, 53.3, 61.9)
ECHO_SPREAD, ECHO_LEVEL, ECHO_TOP_HZ = 1.9, 0.55, 1200
LEVEL = 0.72        # of full scale


def _filter(track, kind, hertz, width):
    """The track through a low, high or band pass (two poles)."""
    turn = 2 * math.pi * hertz / RATE
    alpha, cos = math.sin(turn) / (2 * width), math.cos(turn)
    first, second, third = {"low": ((1 - cos) / 2, 1 - cos, (1 - cos) / 2),
                            "high": ((1 + cos) / 2, -(1 + cos), (1 + cos) / 2),
                            "band": (alpha, 0.0, -alpha)}[kind]
    whole = 1 + alpha
    first, second, third = first / whole, second / whole, third / whole
    back, further = -2 * cos / whole, (1 - alpha) / whole
    in1 = in2 = out1 = out2 = 0.0
    out = []
    for value in track:
        now = first * value + second * in1 + third * in2 - back * out1 - further * out2
        in2, in1, out2, out1 = in1, value, out1, now
        out.append(now)
    return out


def _blast():
    """The horn itself, before the echo."""
    count = int(RATE * BLAST_S)
    # One turn of each note's wave, looked up as it goes round.
    waves = []
    for _hertz, harmonics, fade, loud in NOTES:
        waves.append([loud * sum(math.sin(k * 2 * math.pi * i / 4096 + k * 1.7) / k ** fade
                                 for k in range(1, harmonics)) for i in range(4096)])
    turns = [0.0] * len(NOTES)
    raw = []
    for i in range(count):
        at = i / RATE
        # Up to pitch as the air comes on, then a slight waver.
        bend = (1 - 0.06 * math.exp(-at / 0.12)) * (1 + 0.003 * math.sin(2 * math.pi * 4.3 * at))
        value = 0.0
        for n, note in enumerate(NOTES):
            turns[n] = (turns[n] + note[0] * bend / RATE) % 1.0
            value += waves[n][int(turns[n] * 4096)]
        raw.append(math.tanh(value * 0.455))
    air = random.Random(2)
    hiss = _filter([air.uniform(-1, 1) for _ in range(count)], "band", 500, 0.7)
    body, chest = _filter(raw, "low", 900, 0.8), _filter(raw, "band", 330, 1.2)
    return [(b + 0.9 * c + 0.06 * h) * min(1.0, i / (RISE_S * RATE)) ** 0.7
            * min(1.0, (count - i) / (FALL_S * RATE)) ** 1.5
            for i, (b, c, h) in enumerate(zip(body, chest, hiss))]


def samples():
    """The blast and its echo as signed 16-bit samples."""
    dry = _blast()
    count = len(dry) + int(RATE * ECHO_S)
    dry += [0.0] * (count - len(dry))
    echo = [0.0] * count
    for gap_ms in ECHO_MS:
        gap = int(gap_ms * ECHO_SPREAD * RATE / 1000)
        kept = 10 ** (-3 * gap / RATE / ECHO_S)
        line = dry[:]
        for i in range(gap, count):
            line[i] += kept * line[i - gap]
            echo[i] += line[i]
    echo = _filter(echo, "low", ECHO_TOP_HZ, 0.7)
    whole = _filter([d + ECHO_LEVEL * e / len(ECHO_MS) for d, e in zip(dry, echo)], "high", 35, 0.7)
    loudest = max(abs(v) for v in whole) or 1.0
    ends = 0.03 * RATE
    return array.array("h", (int(v / loudest * LEVEL * 32767 * min(1.0, (count - 1 - i) / ends))
                             for i, v in enumerate(whole)))


def horn_file(folder):
    """The path of the horn in this folder, made the first time. "" when it
    cannot be written."""
    path = os.path.join(folder, FILE)
    if os.path.isfile(path):
        return path
    data = samples()
    if sys.byteorder == "big":
        data.byteswap()
    temp = path + ".tmp"
    try:
        os.makedirs(folder, exist_ok=True)
        with wave.open(temp, "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            out.writeframes(data.tobytes())
        os.replace(temp, path)
    except OSError:
        return ""
    return path
