#!/usr/bin/env python3
"""Re-synthesize the narration with the local Vox TTS (Qwen3-TTS / MLX).

Voice: ryan.wav. One request per sentence, trimmed and normalized to a -3 dBFS
peak, then placed at absolute times so picture and captions cannot drift.
Existing Vox sentence files are reused, so an interrupted run can resume.
"""
import json, os, subprocess, sys, time, urllib.request, urllib.error
import numpy as np
import wave

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/projects/self-improving-agent/media/agent"
VOX = "http://127.0.0.1:7860/api/generate"
VOX_OUT = os.path.expanduser("~/Documents/Projects/vox/outputs")
SENT_DIR = f"{ROOT}/audio/sentences_vox"
VOICE = "Me.wav"
SPEED = 1.0
SR = 24000
LEAD = 0.60
GAP = 0.18
TAIL = 0.80
BEAT_GAP = 0.30


def post(text, tries=12):
    last = None
    body = json.dumps({"text": text, "voice_file": VOICE, "speed": SPEED}).encode()
    for i in range(tries):
        req = urllib.request.Request(
            VOX, data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                j = json.loads(r.read())
            if j.get("success") and j.get("file_id"):
                return j
            last = f"bad response: {j}"
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read()[:200]!r}"
        except Exception as e:
            last = repr(e)
        time.sleep(2 + i)
    raise RuntimeError(f"Vox never accepted the request: {last}")


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def trim_normalize(src, dst):
    tmp = dst + ".raw.wav"
    r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", src,
                        "-af", "silenceremove=start_periods=1:start_silence=0.05:"
                                "start_threshold=-50dB,areverse,silenceremove="
                                "start_periods=1:start_silence=0.05:start_threshold=-50dB,areverse",
                        tmp], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"trim failed: {r.stderr[-400:]}")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True)
    peak = None
    for line in r.stderr.splitlines():
        if "max_volume:" in line:
            peak = float(line.split("max_volume:")[1].replace("dB", "").strip())
    if peak is None:
        raise RuntimeError("could not measure peak")
    gain = max(-12.0, min(24.0, -3.0 - peak))
    r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", tmp,
                        "-af", f"volume={gain:.2f}dB", dst], capture_output=True, text=True)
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
    os.makedirs(SENT_DIR, exist_ok=True)
    raw = json.load(open(f"{ROOT}/beats_raw.json"))["scenes"]
    sentences = []
    total = 0.0
    for s in raw:
        for b in s["beats"]:
            for i, text in enumerate(b["sentences"], 1):
                sid = f"{b['id']}S{i}"
                out = f"{SENT_DIR}/{sid}.wav"
                if os.path.exists(out) and duration(out) > 0.4:
                    d = duration(out)
                    sentences.append({"id": sid, "beat": b["id"], "text": text,
                                      "file": out, "duration": round(d, 4),
                                      "engine": "vox", "voice": VOICE})
                    total += d
                    continue
                t0 = time.time()
                j = post(text)
                src = os.path.join(VOX_OUT, f"{j['file_id']}.wav")
                if not os.path.exists(src):
                    raise FileNotFoundError(src)
                raw_out = f"{SENT_DIR}/{sid}.raw.wav"
                subprocess.run(["cp", src, raw_out], check=True)
                d, peak, gain = trim_normalize(raw_out, out)
                os.remove(raw_out)
                sentences.append({"id": sid, "beat": b["id"], "text": text,
                                  "file": out, "duration": round(d, 4),
                                  "engine": "vox", "voice": VOICE,
                                  "vox_file_id": j["file_id"],
                                  "vox_duration": j.get("duration"),
                                  "peak_dbfs": round(peak, 2), "gain_db": round(gain, 2)})
                total += d
                if len(sentences) % 10 == 0:
                    print(f"  {len(sentences)} sentences, {total:.1f}s speech "
                          f"({time.time()-t0:.1f}s last)", flush=True)
    print(f"synthesized {len(sentences)} sentences / {total:.1f}s speech", flush=True)

    t = 0.0
    beats_out = []
    for s in raw:
        for b in s["beats"]:
            bs = [x for x in sentences if x["beat"] == b["id"]]
            start = t + LEAD
            cursor = start
            for x in bs:
                x["start"] = round(cursor, 4)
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
        mix *= 0.708 / peak
    with wave.open(f"{ROOT}/audio/narration.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())

    out = {"engine": "vox", "voice": VOICE, "speed": SPEED, "sr": SR,
           "lead": LEAD, "gap": GAP, "tail": TAIL, "beat_gap": BEAT_GAP,
           "total": round(t, 4), "speech_total": round(total, 4),
           "scenes": raw, "beats": beats_out, "sentences": sentences}
    json.dump(out, open(f"{ROOT}/narration.json", "w"), indent=2)
    print(f"narration.wav {t:.2f}s  peak {20*np.log10(max(peak,1e-9)):.1f} dBFS")
    print(f"beats {len(beats_out)}  sentences {len(sentences)}")


if __name__ == "__main__":
    main()
