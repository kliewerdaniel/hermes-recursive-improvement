#!/usr/bin/env python3
"""Synthesize the narration sentence-by-sentence and build the voice timeline.

Piper Ryan high, length-scale 1.1 (measured/documentary pace). Each sentence is
trimmed of leading/trailing silence and normalized to a -3 dBFS peak with a
measured constant gain (not loudnorm, which is unstable on short clips). The
full voice track is placed at absolute times so picture and captions cannot drift.
"""
import json, os, subprocess, sys, wave
import numpy as np

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/media/film"
PIPER = "/Users/danielkliewer/.hermes/installs/5cd73ad3909b1a26/environments/e2ccd4d53bfa480cb575f0d06c203166/venv/bin/piper"
MODEL = "/Users/danielkliewer/.piper_models/en_US-ryan-high.onnx"
SENT_DIR = f"{ROOT}/audio/sentences"
LEAD = 0.60          # silence before the first sentence in a beat
GAP = 0.18           # silence between sentences inside a beat
TAIL = 0.80          # silence after the last sentence in a beat
BEAT_GAP = 0.30      # silence between beats
SR = 22050


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def trim_normalize(src, dst):
    """Strip silence, then set a deterministic -3 dBFS peak."""
    tmp = dst + ".raw.wav"
    r = run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", src,
             "-af", "silenceremove=start_periods=1:start_silence=0.05:"
                     "start_threshold=-50dB,areverse,silenceremove="
                     "start_periods=1:start_silence=0.05:start_threshold=-50dB,areverse",
             tmp])
    if r.returncode != 0:
        raise RuntimeError(f"trim failed: {r.stderr[-400:]}")
    r = run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", "volumedetect",
             "-f", "null", "-"])
    peak = None
    for line in r.stderr.splitlines():
        if "max_volume:" in line:
            peak = float(line.split("max_volume:")[1].replace("dB", "").strip())
    if peak is None:
        raise RuntimeError("could not measure peak")
    gain = max(-12.0, min(24.0, -3.0 - peak))
    r = run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", tmp,
             "-af", f"volume={gain:.2f}dB", dst])
    if r.returncode != 0:
        raise RuntimeError(f"normalize failed: {r.stderr[-400:]}")
    os.remove(tmp)
    return duration(dst), peak, gain


def read_wav(path):
    with wave.open(path, "rb") as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        n = w.getnframes()
        data = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float32) / 32768.0
        return data, w.getframerate()


def main():
    raw = json.load(open(f"{ROOT}/beats_raw.json"))["scenes"]
    sentences = []
    total = 0
    for s in raw:
        for b in s["beats"]:
            for i, text in enumerate(b["sentences"], 1):
                sid = f"{b['id']}S{i}"
                out = f"{SENT_DIR}/{sid}.wav"
                if os.path.exists(out) and duration(out) > 0.4:
                    d = duration(out)
                    sentences.append({"id": sid, "beat": b["id"], "text": text,
                                      "file": out, "duration": round(d, 4)})
                    total += d
                    continue
                tmp = f"{SENT_DIR}/{sid}.raw.wav"
                r = run([PIPER, "-m", MODEL, "-f", tmp, "--length-scale", "1.1",
                         "--sentence-silence", "0.3"], input=text)
                if r.returncode != 0:
                    print("PIPER FAIL", sid, r.stderr[-300:], file=sys.stderr)
                    raise SystemExit(1)
                d, peak, gain = trim_normalize(tmp, out)
                os.remove(tmp)
                sentences.append({"id": sid, "beat": b["id"], "text": text,
                                  "file": out, "duration": round(d, 4),
                                  "peak_dbfs": round(peak, 2), "gain_db": round(gain, 2)})
                total += d
                if len(sentences) % 10 == 0:
                    print(f"  {len(sentences)} sentences, {total:.1f}s speech", flush=True)
    print(f"synced {len(sentences)} sentences / {total:.1f}s speech")

    # timeline: absolute starts, beat lead/tail, inter-beat gap
    t = 0.0
    beats_out = []
    for s in raw:
        for b in s["beats"]:
            bs = [x for x in sentences if x["beat"] == b["id"]]
            start = t + LEAD
            cursor = start
            for x in bs:
                x["start"] = round(cursor, 4)
                x["absolute_duration"] = x["duration"]
                cursor += x["duration"] + GAP
            speech_end = start + sum(x["duration"] for x in bs) + GAP * max(0, len(bs) - 1)
            beat_end = speech_end + TAIL
            beats_out.append({"id": b["id"], "scene": s["id"], "scene_title": s["title"],
                              "text": b["text"], "start": round(t, 4),
                              "duration": round(beat_end - t, 4),
                              "speech_start": round(start, 4),
                              "speech_end": round(speech_end, 4),
                              "sentences": [{"id": x["id"], "text": x["text"],
                                             "start": x["start"], "duration": x["duration"],
                                             "file": x["file"]} for x in bs]})
            t = beat_end + BEAT_GAP

    # full voice track (22.05 kHz mono)
    total_n = int(t * SR)
    mix = np.zeros(total_n, dtype=np.float32)
    for x in sentences:
        data, sr = read_wav(x["file"])
        assert sr == SR, (x["file"], sr)
        start = int(round(x["start"] * SR))
        end = min(total_n, start + len(data))
        if end > start:
            mix[start:end] += data[: end - start]
    peak = float(np.abs(mix).max()) if mix.size else 0.0
    if peak > 0:
        mix *= 0.708 / peak  # -3 dBFS ceiling
    with wave.open(f"{ROOT}/audio/narration.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())

    out = {"sr": SR, "lead": LEAD, "gap": GAP, "tail": TAIL, "beat_gap": BEAT_GAP,
           "total": round(t, 4), "speech_total": round(total, 4),
           "scenes": raw, "beats": beats_out, "sentences": sentences}
    json.dump(out, open(f"{ROOT}/narration.json", "w"), indent=2)
    print(f"narration.wav {t:.2f}s  peak {20*np.log10(max(peak,1e-9)):.1f} dBFS")
    print(f"beats {len(beats_out)}  sentences {len(sentences)}")


if __name__ == "__main__":
    main()
