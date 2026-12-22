"""Original background music for the product videos, synthesised from sine waves (no samples, no third-party material).

A calm 16-second loop in C major (C – Am – F – G) with a soft pad and a light arpeggio. Deterministic, standard library only."""
import math
import struct
import wave

RATE = 22050
BAR = 4.0
CHORDS = [(261.63, 329.63, 392.00), (220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (196.00, 246.94, 293.66)]
LOOP_SECONDS = BAR * len(CHORDS)


def loop_samples():
    out = []
    step = BAR / 8
    for chord in CHORDS:
        arp = [chord[0], chord[1], chord[2], chord[1]] * 2
        for i in range(int(BAR * RATE)):
            t = i / RATE
            fade = min(1.0, t / 0.6, (BAR - t) / 0.6)                       # no click at chord changes
            pad = sum(math.sin(2 * math.pi * f * t) + 0.25 * math.sin(4 * math.pi * f * t) for f in chord) / 3.75
            k = min(7, int(t / step))
            local = t - k * step
            pluck = math.sin(2 * math.pi * 2 * arp[k] * local) * math.exp(-local * 7) * min(1.0, local / 0.01)
            out.append(fade * (0.20 * pad + 0.10 * pluck))
    return out


def write_loop(path):
    data = loop_samples()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(data)}h", *(int(x * 32767) for x in data)))
