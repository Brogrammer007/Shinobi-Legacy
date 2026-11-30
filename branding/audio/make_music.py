"""Original procedural soundtrack for Shinobi Legacy (Shinobi Online).

Everything here is synthesised from scratch (no samples, no third-party audio),
so the music is ours. Writes 44.1 kHz stereo WAV loops to branding/audio/out/:
  bgm.wav     village theme   (yo pentatonic, koto-like pluck, pad, soft drums)
  battle.wav  battle theme    (hirajoshi minor, taiko, bass ostinato, lead)
  xmas.wav    winter theme    (bells, pluck, sleigh shaker)
  click.wav   UI click        (short wooden tap)
Loops are seamless: reverb is applied as a circular convolution.
Convert to MP3 with to_mp3.ps1 (Windows' built-in MP3 encoder).

Usage: python -I branding/audio/make_music.py
"""
import wave
from pathlib import Path

import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent / "out"
rng = np.random.default_rng(7)


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def env_exp(n, decay):
    t = np.arange(n) / SR
    return np.exp(-t / decay)


def attack(sig, ms=4):
    a = min(len(sig), int(SR * ms / 1000))
    sig[:a] *= np.linspace(0, 1, a)
    return sig


# ------------------------------------------------------------------ instruments
def pluck(f, dur, bright=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, 9):
        if f * k > 12000:
            break
        amp = (1 / k ** 1.3) * (bright if k > 2 else 1)
        out += amp * np.sin(2 * np.pi * f * k * t + k) * np.exp(-t * (2.2 + 1.6 * k))
    return attack(out * 0.5)


def bell(f, dur):
    n = int(SR * dur)
    t = np.arange(n) / SR
    parts = [(1, 1, 1.6), (2.0, 0.5, 1.2), (2.76, 0.35, 0.9), (5.4, 0.2, 0.5), (8.93, 0.1, 0.3)]
    out = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / d) for r, a, d in parts)
    return attack(out * 0.35, 2)


def pad(freqs, dur):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0.0, 0.12):
            ff = f * 2 ** (det / 12)
            out += np.sin(2 * np.pi * ff * t) + 0.3 * np.sin(4 * np.pi * ff * t)
    e = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6).clip(0, 1)
    return out * e * (0.06 / max(1, len(freqs)))


def bass(f, dur):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(4 * np.pi * f * t) + 0.15 * np.sin(6 * np.pi * f * t)
    return attack(out * np.exp(-t * 3.0) * 0.45)


def lead(f, dur):
    n = int(SR * dur)
    t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.25)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    out = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.18 * np.sin(3 * ph) + 0.08 * np.sin(5 * ph)
    e = np.minimum(1, t / 0.02) * np.exp(-t * 0.9)
    rel = int(SR * 0.04)
    e[-rel:] *= np.linspace(1, 0, rel)
    return out * e * 0.22


def taiko(dur=0.6, pitch=70):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = pitch * (1 + 1.2 * np.exp(-t * 30))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
    hit = rng.standard_normal(n) * np.exp(-t * 60) * 0.3
    return attack((body + hit) * 0.9, 1)


def shaker(dur=0.08, amp=0.12):
    n = int(SR * dur)
    t = np.arange(n) / SR
    s = rng.standard_normal(n)
    s = np.diff(s, prepend=0)  # crude high-pass
    return s * np.exp(-t * 55) * amp


def woodblock(f=900, dur=0.12):
    n = int(SR * dur)
    t = np.arange(n) / SR
    return attack((np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.7 * t)) * np.exp(-t * 45) * 0.4, 1)


# ------------------------------------------------------------------ mixing
class Track:
    def __init__(self, bpm, bars, beats=4):
        self.beat = 60 / bpm
        self.len = int(SR * self.beat * beats * bars)
        self.L = np.zeros(self.len)
        self.R = np.zeros(self.len)
        self.beats = beats

    def at(self, bar, beat):
        return int(SR * self.beat * (bar * self.beats + beat))

    def add(self, sig, pos, gain=1.0, pan=0.0):
        end = pos + len(sig)
        idx = np.arange(pos, end) % self.len  # wrap: seamless loop
        gl, gr = gain * np.sqrt((1 - pan) / 2), gain * np.sqrt((1 + pan) / 2)
        np.add.at(self.L, idx, sig * gl)
        np.add.at(self.R, idx, sig * gr)

    def render(self, wet=0.25, decay=1.8):
        n = int(SR * decay * 2.5)
        t = np.arange(n) / SR
        out = []
        for ch, seed in ((self.L, 1), (self.R, 2)):
            r = np.random.default_rng(seed)
            ir = r.standard_normal(n) * np.exp(-t * 6.9 / decay)
            ir[: int(SR * 0.012)] = 0
            ir /= np.sqrt(np.sum(ir ** 2))
            m = self.len
            ir_full = np.zeros(m)
            ir_full[: min(n, m)] = ir[: min(n, m)]
            verb = np.fft.irfft(np.fft.rfft(ch) * np.fft.rfft(ir_full), m)
            out.append(ch + wet * verb)
        st = np.stack(out, axis=1)
        st /= np.max(np.abs(st)) / 0.89
        return st


def write(name, st):
    OUT.mkdir(exist_ok=True)
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2")
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"  {name}.wav  {len(st) / SR:5.1f}s")


def scale_note(scale, root, deg):
    o, i = divmod(deg, len(scale))
    return root + 12 * o + scale[i]


# ------------------------------------------------------------------ pieces
def village():
    yo = [0, 2, 5, 7, 9]                  # D E G A B
    root = 62                             # D4
    tr = Track(bpm=84, bars=24)
    prog = [(0, [50, 57, 62, 66]), (5, [55, 62, 67, 71]), (3, [53, 57, 60, 65]), (4, [52, 57, 59, 64])]
    motif = [(0, 0, 1), (1, 2, 0.5), (1.5, 3, 0.5), (2, 4, 1.5), (3.5, 3, 0.5),
             (0, 5, 1.5), (1.5, 4, 0.5), (2, 2, 1), (3, 1, 1)]
    for bar in range(24):
        ch = prog[bar % 4][1]
        tr.add(pad([midi(n) for n in ch], tr.beat * 4.2), tr.at(bar, 0), 1.0)
        tr.add(bass(midi(ch[0] - 12), tr.beat * 1.9), tr.at(bar, 0), 0.8)
        tr.add(bass(midi(ch[0] - 5), tr.beat * 1.9), tr.at(bar, 2), 0.55)
        for b in range(8):                # gentle arpeggio
            n = ch[(b * 3) % 4] + 12
            tr.add(pluck(midi(n), 0.9, 0.6), tr.at(bar, b * 0.5), 0.22, pan=(-0.5 if b % 2 else 0.5))
        if bar >= 4:
            tr.add(woodblock(1100), tr.at(bar, 1), 0.25, 0.3)
            tr.add(woodblock(800), tr.at(bar, 3), 0.25, -0.3)
            for b in range(8):
                tr.add(shaker(0.06, 0.05), tr.at(bar, b * 0.5 + 0.25), 1.0, 0.4)
        if bar >= 4 and bar < 20:         # melody: two-bar phrases built from the motif
            half = (bar - 4) % 2
            shift = [0, 0, 2, -1, 0, 3, 1, 0][((bar - 4) // 2) % 8]
            for beat, deg, dur in motif[:5] if half == 0 else motif[5:]:
                f = midi(scale_note(yo, root, deg + shift) + 12)
                tr.add(pluck(f, dur * tr.beat + 0.8, 1.2), tr.at(bar, beat), 0.55, 0.1)
    write("bgm", tr.render(wet=0.32, decay=2.2))


def battle():
    hira = [0, 2, 3, 7, 8]                # A B C E F
    root = 57                             # A3
    tr = Track(bpm=144, bars=32)
    roots = [45, 45, 41, 43, 45, 45, 40, 44]
    riff = [0, 0, 7, 0, 3, 0, 8, 7]
    for bar in range(32):
        r = roots[bar % 8]
        for i, off in enumerate(riff):    # bass ostinato in eighths
            tr.add(bass(midi(r - 12 + off), tr.beat * 0.45), tr.at(bar, i * 0.5), 0.75)
        tr.add(taiko(0.7, 60), tr.at(bar, 0), 1.0)
        tr.add(taiko(0.5, 90), tr.at(bar, 1.5), 0.6, -0.3)
        tr.add(taiko(0.7, 60), tr.at(bar, 2), 0.85)
        tr.add(taiko(0.4, 120), tr.at(bar, 3), 0.55, 0.3)
        if bar % 4 == 3:
            for k in range(4):
                tr.add(taiko(0.3, 100 + 15 * k), tr.at(bar, 3 + k * 0.25), 0.5, -0.4 + 0.25 * k)
        for b in range(8):
            tr.add(shaker(0.05, 0.09), tr.at(bar, b * 0.5 + 0.25), 1.0, 0.5)
        tr.add(pad([midi(r), midi(r + 7), midi(r + 12)], tr.beat * 4.1), tr.at(bar, 0), 0.9)
        if bar >= 8:                      # lead phrases
            phrase = (bar - 8) % 4
            shapes = [
                [(0, 4, 1), (1, 3, 0.5), (1.5, 2, 0.5), (2, 3, 1.5), (3.5, 1, 0.5)],
                [(0, 0, 1.5), (1.5, 1, 0.5), (2, 2, 1), (3, 4, 1)],
                [(0, 5, 0.5), (0.5, 4, 0.5), (1, 3, 1), (2, 2, 0.5), (2.5, 3, 0.5), (3, 4, 1)],
                [(0, 2, 2), (2, 1, 1), (3, 0, 1)],
            ]
            lift = 5 if bar >= 24 else 0
            for beat, deg, dur in shapes[phrase]:
                f = midi(scale_note(hira, root, deg + lift) + 12)
                tr.add(lead(f, dur * tr.beat * 0.95), tr.at(bar, beat), 0.8, 0.15)
    write("battle", tr.render(wet=0.18, decay=1.3))


def winter():
    maj = [0, 2, 4, 7, 9]                 # F major pentatonic
    root = 65
    tr = Track(bpm=100, bars=24)
    prog = [[53, 60, 65, 69], [50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64]]
    tune = [(0, 4, 1), (1, 4, 1), (2, 5, 2), (0, 3, 1), (1, 2, 1), (2, 1, 1), (3, 2, 1)]
    for bar in range(24):
        ch = prog[bar % 4]
        tr.add(pad([midi(n) for n in ch], tr.beat * 4.2), tr.at(bar, 0), 1.0)
        tr.add(bass(midi(ch[0] - 12), tr.beat * 1.9), tr.at(bar, 0), 0.7)
        tr.add(bass(midi(ch[0] - 12 + 7), tr.beat * 1.9), tr.at(bar, 2), 0.5)
        for b in range(8):
            tr.add(shaker(0.07, 0.07), tr.at(bar, b * 0.5), 1.0, 0.3 if b % 2 else -0.3)
        for b in range(4):
            tr.add(bell(midi(ch[(b + 1) % 4] + 24), 1.4), tr.at(bar, b + 0.5), 0.18, 0.6 - 0.4 * b)
        if bar >= 4:
            half = bar % 2
            shift = [0, 0, 1, -1, 0, 2][(bar // 2) % 6]
            for beat, deg, dur in tune[:3] if half == 0 else tune[3:]:
                f = midi(scale_note(maj, root, deg + shift) + 12)
                tr.add(bell(f, dur * tr.beat + 1.2), tr.at(bar, beat), 0.7)
                tr.add(pluck(f / 2, dur * tr.beat + 0.5, 0.8), tr.at(bar, beat), 0.25)
    write("xmas", tr.render(wet=0.35, decay=2.4))


def click():
    s = woodblock(1500, 0.09)
    s[: int(SR * 0.05)] += 0.4 * woodblock(2600, 0.05)
    st = np.stack([s, s], axis=1)
    st /= np.max(np.abs(st)) / 0.8
    pad_tail = np.zeros((int(SR * 0.05), 2))
    write("click", np.concatenate([st, pad_tail]))


if __name__ == "__main__":
    village()
    battle()
    winter()
    click()
