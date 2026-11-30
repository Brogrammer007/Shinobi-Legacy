"""Make our own sound effects that keep the timing of the sounds they replace.

From each original (decoded WAV) only two control curves are measured, 10 ms
apart: loudness and brightness. Their onsets trigger newly synthesised voices
(bells, plucks, filtered noise) from branding/audio/make_music.py, so the
result is a new sound that still lines up with the animation it belongs to.
No audio from the original is copied.

Usage: python -I make_sfx.py <orig_wav_dir> <out_wav_dir> [seed_text]
Output: 44.1 kHz mono 16-bit WAV per input, same duration.
"""
import hashlib
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "audio"))
import make_music as M  # noqa: E402

SR = 44100
HOP = 441  # 10 ms
PENTA = [0, 2, 4, 7, 9]


def read(path):
    w = wave.open(str(path))
    sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
    a = np.frombuffer(w.readframes(n), "<i2").astype(float) / 32768
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        t = np.arange(int(len(a) * SR / sr)) * sr / SR
        a = np.interp(t, np.arange(len(a)), a)
    return a


def curves(a):
    n = max(1, len(a) // HOP)
    frames = a[: n * HOP].reshape(n, HOP) if len(a) >= HOP else a.reshape(1, -1)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    spec = np.abs(np.fft.rfft(frames * np.hanning(frames.shape[1]), axis=1))
    freqs = np.fft.rfftfreq(frames.shape[1], 1 / SR)
    cent = (spec * freqs).sum(axis=1) / (spec.sum(axis=1) + 1e-9)
    return rms, cent


def onsets(rms):
    d = np.diff(rms, prepend=0)
    thr = max(0.02 * rms.max(), 0.25 * d.max())
    peaks = [i for i in range(len(d)) if d[i] > thr and (i == 0 or d[i] >= d[i - 1]) and (i + 1 >= len(d) or d[i] >= d[i + 1])]
    out = []
    for p in peaks:  # at least 60 ms apart
        if not out or p - out[-1] >= 6:
            out.append(p)
    return out or [int(np.argmax(rms))]


def lowpass_noise(n, cutoff_curve, rng):
    x = rng.standard_normal(n)
    y = np.zeros(n)
    c = np.repeat(cutoff_curve, HOP)[:n]
    c = np.pad(c, (0, n - len(c)), mode="edge") if len(c) < n else c
    alpha = 1 - np.exp(-2 * np.pi * np.clip(c, 200, 9000) / SR)
    acc = 0.0
    for i in range(n):  # one-pole low-pass with a moving cutoff
        acc += alpha[i] * (x[i] - acc)
        y[i] = acc
    return y


def synth(orig, seed):
    rng = np.random.default_rng(int(hashlib.sha1(seed.encode()).hexdigest()[:8], 16))
    rms, cent = curves(orig)
    n = len(orig)
    env = np.repeat(rms / (rms.max() + 1e-9), HOP)
    env = np.pad(env, (0, max(0, n - len(env))), mode="edge")[:n]
    out = np.zeros(n + SR)
    dur = n / SR
    root = 60 + int(rng.integers(0, 7))
    on = onsets(rms)
    for k, f in enumerate(on):
        pos = f * HOP
        bright = float(np.clip(cent[f] / 4000, 0, 1))
        deg = int(bright * 9) + (k % 3)
        note = M.scale_note(PENTA, root, deg)
        amp = float(rms[f] / (rms.max() + 1e-9))
        tail = min(1.6, max(0.25, dur - pos / SR + 0.2))
        if dur < 0.2:                       # UI tick
            v = M.woodblock(700 + 1400 * bright, 0.12)
        elif bright > 0.45:                 # bright sounds -> bell
            v = M.bell(M.midi(note + 12), tail)
        else:                               # darker -> pluck an octave lower
            v = M.pluck(M.midi(note), tail, 0.8)
        out[pos:pos + len(v)] += v * (0.4 + 0.6 * amp)
    if 0.3 <= dur <= 4:                     # air/whoosh following loudness and brightness
                                            # (not on long sounds: there it is a constant hiss)
        noise = lowpass_noise(n, cent * 0.8, rng)
        out[:n] += noise * env * 0.35
    if dur > 4:                             # long rolls: a soft rising arpeggio bed
        beat = 0.125
        t = 0.0
        i = 0
        while t < dur - 0.2:
            note = M.scale_note(PENTA, root, (i % 10) + int(4 * t / dur))
            v = M.pluck(M.midi(note + 12), 0.5, 1.1)
            p = int(t * SR)
            out[p:p + len(v)] += v * 0.25 * float(env[min(p, n - 1)] + 0.15)
            t += beat
            i += 1
    out = out[:n]
    fade = min(n, int(0.02 * SR))
    out[-fade:] *= np.linspace(1, 0, fade)
    peak = np.max(np.abs(out)) or 1
    return out / peak * 0.85


def write(path, sig):
    pcm = (np.clip(sig, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main(src, dst, seed=""):
    Path(dst).mkdir(parents=True, exist_ok=True)
    for f in sorted(Path(src).glob("*.wav")):
        sig = synth(read(f), seed + f.stem)
        write(Path(dst) / f.name, sig)
        print(f"  {f.stem}  {len(sig) / SR:5.2f}s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
