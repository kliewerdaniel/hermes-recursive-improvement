#!/usr/bin/env python3
"""Assemble the 23 4K beat clips, burn 4K ASS captions, and mux the Vox master."""
import json, os, subprocess, sys

FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/projects/self-improving-agent/media/agent"
OUTDIR = f"{ROOT}/out"
T = float(json.load(open(f"{ROOT}/narration.json"))["total"])
manifest = json.load(open(f"{ROOT}/build/clips_manifest.json"))
clips = manifest["clips"]


def build(out, duration=None):
    if len(clips) != 23:
        raise SystemExit(f"expected 23 clips, found {len(clips)}")
    for c in clips:
        if not os.path.exists(c["file"]):
            raise SystemExit(f"missing clip: {c['file']}")
    fc = []
    for i, c in enumerate(clips):
        # Each clip already includes its beat tail; hold the last frame for the
        # 0.3 s inter-beat gap so the cut does not drift against the audio.
        fc.append(f"[{i}:v]tpad=stop_mode=clone:stop_duration=0.3,"
                  f"setpts=PTS-STARTPTS[v{i}]")
    fc.append("".join(f"[v{i}]" for i in range(len(clips)))
              + f"concat=n={len(clips)}:v=1:a=0[vcat]")
    base = sum(float(c["duration"]) for c in clips) + 0.3 * len(clips)
    tail = max(0.0, T - base)
    if tail > 0.001:
        fc.append(f"[vcat]tpad=stop_mode=clone:stop_duration={tail:.3f}[vheld]")
        src = "[vheld]"
    else:
        src = "[vcat]"
    fc.append(f"{src}subtitles=filename=captions.ass,format=yuv420p,"
              f"fade=t=out:st={T - 1.0:.3f}:d=1.0[vout]")
    fc.append(f"[23:a]atrim=0:{T:.3f},asetpts=PTS-STARTPTS,"
              f"afade=t=out:st={T - 2.0:.3f}:d=2.0[aout]")
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
    for c in clips:
        cmd += ["-i", c["file"]]
    cmd += ["-i", f"{ROOT}/audio/master_audio.wav"]
    cmd += ["-filter_complex", ";".join(fc),
            "-map", "[vout]", "-map", "[aout]",
            "-t", str(T if duration is None else duration),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "320k",
            "-movflags", "+faststart", out]
    print("ffmpeg:", " ".join(cmd[:12]), "...", flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


if __name__ == "__main__":
    os.makedirs(OUTDIR, exist_ok=True)
    if "--test" in sys.argv:
        build(f"{OUTDIR}/_test_30s.mp4", duration=30)
    else:
        build(f"{OUTDIR}/the-self-improving-agent-4k.mp4")
    print("done")
