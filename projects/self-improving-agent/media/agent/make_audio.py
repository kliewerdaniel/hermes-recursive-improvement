#!/usr/bin/env python3
"""Generate the original score, sound design, and the final narration master.

No samples, no external music. The score is a synthesized D-minor pad with a
slow chord cycle, bell attacks, a soft pulse, and a filtered noise bed. SFX are
synthesized whooshes, ticks, and impacts. The mix ducks the bed under the voice,
then the master is normalized to -16 LUFS / -1.5 dBTP with a true-peak limiter.
"""
import json, os, subprocess, math
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/projects/self-improving-agent/media/agent"
AUDIO = f"{ROOT}/audio"
SR = 48000
D = 389.5  # replaced in main with total + 8.0 s tail
N = int(D * SR)


def midi_hz(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def write(path, data, subtype="PCM_24"):
    sf.write(path, np.asarray(data, dtype=np.float32), SR, subtype=subtype)


def lowpass_noise(n, seed, cutoff=1200.0):
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n).astype(np.float32)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[np.abs(f) > cutoff] = 0
    y = np.fft.irfft(X, n).astype(np.float32)
    y /= (np.max(np.abs(y)) + 1e-9)
    return y


def make_score():
    # D minor-ish slow cycle: Dm, Bb, F, C, Gm, Dm, Bb, A
    chords = [
        [50, 53, 57, 62],  # Dm
        [46, 50, 53, 58],  # Bb
        [53, 57, 60, 65],  # F
        [48, 52, 55, 60],  # C
        [43, 46, 50, 55],  # Gm
        [50, 53, 57, 62],  # Dm
        [46, 50, 53, 58],  # Bb
        [45, 49, 52, 57],  # A
    ]
    chord_len = 14.0
    n_chords = int(D / chord_len) + 2
    score = np.zeros((N, 2), dtype=np.float32)

    def add_chord(start, notes):
        a = int(max(0, start) * SR)
        b = min(N, int((start + chord_len + 3.0) * SR))
        n = max(0, b - a)
        if n == 0:
            return
        t = np.arange(n, dtype=np.float32) / SR
        left = np.zeros(n, dtype=np.float32)
        right = np.zeros(n, dtype=np.float32)
        # slow crossfade envelope
        env = np.ones(n, dtype=np.float32)
        fade = min(int(2.5 * SR), n // 3)
        if fade > 0:
            env[:fade] = np.linspace(0, 1, fade, dtype=np.float32) ** 1.5
            env[-fade:] = np.linspace(1, 0, fade, dtype=np.float32) ** 1.5
        # slow movement
        env *= (0.82 + 0.18 * np.sin(2 * np.pi * 0.045 * t + start)).astype(np.float32)
        for i, m in enumerate(notes):
            f = midi_hz(m)
            # two detuned partials, panned opposite
            for k, (det, pan, amp) in enumerate([(0.0018, -0.35, 0.16),
                                                  (-0.0018, 0.35, 0.16),
                                                  (0.0035, 0.0, 0.10)]):
                val = np.sin(2 * np.pi * f * (1 + det) * t + i * 1.7).astype(np.float32)
                if k == 2:
                    val *= 0.5
                left += val * amp * (1 - pan) * 0.5
                right += val * amp * (1 + pan) * 0.5
            # sub root
            left += np.sin(2 * np.pi * f * 0.5 * t).astype(np.float32) * 0.10
            right += np.sin(2 * np.pi * f * 0.5 * t + 0.2).astype(np.float32) * 0.10
        # bell attack on the root two octaves up
        f_bell = midi_hz(notes[0] + 24)
        bell = np.sin(2 * np.pi * f_bell * t).astype(np.float32) * np.exp(-t * 1.4)
        bell *= np.minimum(1.0, t / 0.01)
        left += bell * 0.10
        right += bell * 0.10
        # soft pulse every 4 s inside the chord
        for pp in np.arange(0, chord_len, 4.0):
            if pp < chord_len:
                idx = int(pp * SR)
                if idx < n:
                    l = min(n, idx + int(0.5 * SR))
                    tt = np.arange(l - idx, dtype=np.float32) / SR
                    pulse = np.sin(2 * np.pi * 48 * tt) * np.exp(-tt * 7)
                    left[idx:l] += (pulse * 0.05).astype(np.float32)
                    right[idx:l] += (pulse * 0.05).astype(np.float32)
        score[a:b, 0] += left * env
        score[a:b, 1] += right * env

    for i in range(n_chords):
        start = i * chord_len - 1.5
        add_chord(start, chords[i % len(chords)])

    # air / room
    air_l = lowpass_noise(N, 11, 900) * 0.006
    air_r = lowpass_noise(N, 12, 900) * 0.006
    score[:, 0] += air_l
    score[:, 1] += air_r

    # global fade and level
    fi = int(2.0 * SR)
    score[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
    score[-fi:] *= np.linspace(1, 0, fi, dtype=np.float32)[:, None]
    peak = float(np.max(np.abs(score))) + 1e-9
    score *= 0.32 / peak
    write(f"{AUDIO}/score_dry.wav", score, subtype="FLOAT")
    # a little space (cheap stereo echo tail)
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i",
                    f"{AUDIO}/score_dry.wav", "-af",
                    "aecho=0.8:0.7:40:0.22",
                    "-ar", str(SR), "-ac", "2", f"{AUDIO}/score.wav"], check=True)
    return score


def make_sfx():
    def env(n, a=0.01, r=0.2):
        e = np.ones(n, dtype=np.float32)
        ai, ri = int(a * SR), int(r * SR)
        if ai > 0 and ai < n:
            e[:ai] = np.linspace(0, 1, ai, dtype=np.float32) ** 1.5
        if ri > 0 and ri < n:
            e[-ri:] = np.linspace(1, 0, ri, dtype=np.float32) ** 1.5
        return e

    # opening riser
    n = int(2.8 * SR)
    rng = np.random.default_rng(21)
    x = rng.normal(0, 1, n).astype(np.float32)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < 300) | (f > 7000)] = 0
    x = np.fft.irfft(X, n).astype(np.float32)
    x *= env(n, 0.4, 0.4) * np.linspace(0.2, 1.2, n, dtype=np.float32)
    x *= 0.5 / (np.max(np.abs(x)) + 1e-9)
    st = np.stack([x, np.roll(x, 37)], axis=1)
    write(f"{AUDIO}/sfx_riser.wav", st)

    # whoosh
    n = int(0.9 * SR)
    rng = np.random.default_rng(22)
    x = rng.normal(0, 1, n).astype(np.float32)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < 250) | (f > 6000)] = 0
    x = np.fft.irfft(X, n).astype(np.float32)
    x *= env(n, 0.15, 0.25)
    x *= 0.6 / (np.max(np.abs(x)) + 1e-9)
    st = np.stack([x, np.roll(x, 53)], axis=1)
    write(f"{AUDIO}/sfx_whoosh.wav", st)

    # tick
    n = int(0.12 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    x = np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 55)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.8
    st = np.stack([x, x], axis=1)
    write(f"{AUDIO}/sfx_tick.wav", st)

    # impact
    n = int(1.6 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    x = np.sin(2 * np.pi * 55 * t) * np.exp(-t * 3.2)
    rng = np.random.default_rng(23)
    noise = rng.normal(0, 1, n).astype(np.float32)
    X = np.fft.rfft(noise)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[f > 900] = 0
    noise = np.fft.irfft(X, n).astype(np.float32)
    x = x * 0.8 + noise * 0.25
    x *= env(n, 0.002, 0.5)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    st = np.stack([x, np.roll(x, 211)], axis=1)
    write(f"{AUDIO}/sfx_hit.wav", st)


def place(buf, sfx, t, gain=1.0):
    a = int(max(0, t) * SR)
    n = min(len(buf) - a, len(sfx))
    if n > 0:
        buf[a:a + n] += sfx[:n] * gain


def main():
    os.makedirs(AUDIO, exist_ok=True)
    D_json = json.load(open(f"{ROOT}/narration.json"))
    total = float(D_json["total"])
    global D, N
    D = round(total + 8.0, 3)
    N = int(D * SR)
    beats = D_json["beats"]
    sentences = D_json["sentences"]

    print("score...", flush=True)
    make_score()
    print("sfx...", flush=True)
    make_sfx()

    # narration at 48k stereo
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i",
                    f"{AUDIO}/narration.wav", "-ar", str(SR), "-ac", "2",
                    f"{AUDIO}/narration_48k.wav"], check=True)
    narr, sr = sf.read(f"{AUDIO}/narration_48k.wav", dtype="float32", always_2d=True)
    if sr != SR:
        raise RuntimeError(f"narration sr {sr}")
    if len(narr) < N:
        narr = np.pad(narr, ((0, N - len(narr)), (0, 0)))
    narr = narr[:N]

    score, sr = sf.read(f"{AUDIO}/score.wav", dtype="float32", always_2d=True)
    if len(score) < N:
        score = np.pad(score, ((0, N - len(score)), (0, 0)))
    score = score[:N]

    # duck the bed under the voice
    duck = np.ones(N, dtype=np.float32)
    for s in sentences:
        a = max(0, int((s["start"] - 0.30) * SR))
        b = min(N, int((s["start"] + s["duration"] + 0.45) * SR))
        duck[a:b] = np.minimum(duck[a:b], 0.18)
    # smooth the duck edges
    k = int(0.25 * SR)
    kernel = np.ones(k, dtype=np.float32) / k
    duck = np.convolve(duck, kernel, mode="same").astype(np.float32)
    score = score * duck[:, None] * 0.55

    # sfx
    whoosh, _ = sf.read(f"{AUDIO}/sfx_whoosh.wav", dtype="float32", always_2d=True)
    tick, _ = sf.read(f"{AUDIO}/sfx_tick.wav", dtype="float32", always_2d=True)
    hit, _ = sf.read(f"{AUDIO}/sfx_hit.wav", dtype="float32", always_2d=True)
    riser, _ = sf.read(f"{AUDIO}/sfx_riser.wav", dtype="float32", always_2d=True)
    sfx = np.zeros((N, 2), dtype=np.float32)
    place(sfx, riser, 0.0, 0.55)
    for i, b in enumerate(beats):
        if i > 0:
            place(sfx, whoosh, b["start"] - 0.18, 0.22)
    # key moments
    by_id = {b["id"]: b for b in beats}
    if "S5P3" in by_id:
        place(sfx, hit, by_id["S5P3"]["start"] - 0.4, 0.55)
    if "S7P1" in by_id:
        place(sfx, hit, by_id["S7P1"]["start"] - 0.2, 0.40)
    if "S8P3" in by_id:
        place(sfx, hit, by_id["S8P3"]["start"] - 0.2, 0.35)
    # ticks on the two big structural reveals
    for bid in ("S3P1", "S6P1"):
        if bid in by_id:
            place(sfx, tick, by_id[bid]["start"] + 0.2, 0.35)

    mix = narr * 0.96 + score + sfx
    peak = float(np.max(np.abs(mix))) + 1e-9
    mix *= 0.891 / peak  # -1 dBFS before the loudness pass
    write(f"{AUDIO}/mix_raw.wav", mix, subtype="FLOAT")

    # master: measure the mix, apply a deterministic gain, hard-limit TP
    cmd = ["ffmpeg", "-hide_banner", "-i", f"{AUDIO}/mix_raw.wav",
           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
           "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    dec = json.JSONDecoder()
    idx = r.stderr.find("{")
    measured = {}
    while idx != -1:
        try:
            obj, end = dec.raw_decode(r.stderr, idx)
            if isinstance(obj, dict) and "input_i" in obj:
                measured = obj
                break
        except json.JSONDecodeError:
            pass
        idx = r.stderr.find("{", idx + 1)
    if "input_i" not in measured:
        raise RuntimeError("could not measure mix loudness")
    gain_db = -16.0 - float(measured["input_i"])
    # keep true peak below -1.5 dBTP without a boosting limiter
    peak_after = 0.891 * (10 ** (gain_db / 20.0))
    if peak_after > 0.841:
        gain_db += 20 * math.log10(0.841 / peak_after)

    def measure_master(path):
        cmd = ["ffmpeg", "-hide_banner", "-i", path,
               "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
               "-f", "null", "-"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        dec = json.JSONDecoder()
        idx = r.stderr.find("{")
        obj = {}
        while idx != -1:
            try:
                cand, end = dec.raw_decode(r.stderr, idx)
                if isinstance(cand, dict) and "input_i" in cand:
                    obj = cand
                    break
            except json.JSONDecodeError:
                pass
            idx = r.stderr.find("{", idx + 1)
        if "input_i" not in obj:
            raise RuntimeError("could not measure master loudness")
        return obj

    # A hard limiter is required now that the Vox narration adds a high-crest
    # transient; measure the result and trim gain until both targets hold.
    final = None
    for attempt in range(4):
        af = f"volume={gain_db:.2f}dB,alimiter=limit=0.80:attack=5:release=50:level=false"
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i",
                        f"{AUDIO}/mix_raw.wav", "-af", af,
                        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le",
                        f"{AUDIO}/master_audio.wav"], check=True)
        final = measure_master(f"{AUDIO}/master_audio.wav")
        if abs(float(final["input_i"]) + 16.0) <= 0.4 and float(final["input_tp"]) <= -1.45:
            break
        gain_db += (-16.0 - float(final["input_i"]))
    print(f"master gain {gain_db:+.2f} dB  "
          f"(input_i {final['input_i']} LUFS, TP {final['input_tp']} dBTP)")
    print(f"master duration {D:.3f}s")


if __name__ == "__main__":
    main()
