# Reproducibility

## Environment

- macOS 27.2.0, Apple M4 Pro, Python 3.9.6
- `pytest` 9.2.0, standard-library framework dependencies
- `patch`, `ffmpeg`/`ffprobe`, Pillow (media generation only)
- The experiment itself needs no network, credentials, or paid APIs.

## Run the tests

```bash
cd hermes-recursive-improvement
PYTHONPATH=src python3 -m pytest -q
```

Expected: all tests pass. The end-to-end tests create temporary workspaces and
run the real baseline/candidate experiment; they do not modify `examples/target`.

## Re-run the accepted experiment

```bash
PYTHONPATH=src python3 -m hri run   --target examples/target   --proposal examples/proposals/asset_cache_fingerprint.json   --out experiments   --id asset-cache-fingerprint
```

Then read `experiments/asset-cache-fingerprint/report.md` and verify the audit:

```bash
PYTHONPATH=src python3 -m hri audit verify experiments/asset-cache-fingerprint/audit.jsonl
```

## Re-run the rejected experiment

```bash
PYTHONPATH=src python3 -m hri run   --target examples/target   --proposal examples/proposals/reject_test_edit.json   --out experiments   --id reject-test-edit
```

The command exits nonzero with `REJECT`; that is the expected result.

## What is stable

- Test outcomes: baseline 3/6, candidate 6/6.
- Fixes: the prompt, dimension, and seed tests.
- Regressions/new failures: none.
- Rollback verification: true.
- Audit chain validity: true.

What varies: timestamps, wall-clock durations, and temporary paths. The pass/fail
record and the audit chain are the reproducible parts.

## Verify the target was not modified

The rejected experiment leaves `examples/target` untouched. To check a run,
compare the target manifest with the stored baseline manifest:

```bash
PYTHONPATH=src python3 - <<'PY'
import json, sys
sys.path.insert(0, "src")
from hri.architect import tree_manifest
r = json.load(open("experiments/asset-cache-fingerprint/experiment.json"))
print("candidate == baseline:", tree_manifest(r["candidate_dir"]) == tree_manifest(r["baseline_dir"]) or "see rollback record")
print("target unchanged:", tree_manifest("examples/target") == tree_manifest(r["baseline_dir"]))
PY
```

The second check should print `true` for the rejected experiment; for the
accepted experiment the candidate is intentionally different from baseline, and
the restored tree is the rollback proof.

## Media reproduction

The production film is built in `media/film/` with local Vox TTS, EffectCraft,
and ffmpeg-full. The legacy `media/make_video.py` (macOS `say`/Samantha slide
deck) is superseded.

1. Start the local Vox server (outside the repo):

   ```bash
   cd ~/Documents/Projects/vox
   venv/bin/python app.py   # http://127.0.0.1:7860
   ```

2. Re-synthesize the narration with Vox `ryan.wav`. Completed sentence WAVs
   are reused, so an interrupted run can resume:

   ```bash
   cd media/film
   python3 synthesize_vox.py
   ```

   This writes `narration.json` (23 beats, 78 sentences, 381.4537 s) and
   `audio/narration.wav` (24 kHz mono, peak -3 dBFS).

3. Render the 23 4K/30 EffectCraft clips:

   ```bash
   python3 build_clips.py
   ```

4. Build the score, SFX, ducked mix, and loudness-normalized master:

   ```bash
   python3 make_audio.py
   ```

   The master is 389.454 s, 48 kHz stereo 24-bit, -16.24 LUFS / -1.82 dBTP.

5. Generate SRT/ASS captions from the sentence timeline:

   ```bash
   python3 make_captions.py
   ```

6. Assemble the 4K master with ffmpeg-full. The assembly adds 0.3 s holds per
   beat and a 0.187 s tail so the 374.37 s of clips lands on the 381.454 s
   timeline, burns the ASS captions, and trims audio to the same duration:

   ```bash
   python3 assemble_film.py
   ```

   Output: `out/the-self-improving-machine-vox-4k.mp4`
   (381.467 s, 3840x2160, 30 fps, H.264/AAC, about 761 MB).

7. Create the 1080p web version by scaling the 4K master and copying audio:

   ```bash
   /opt/homebrew/opt/ffmpeg-full/bin/ffmpeg -i out/the-self-improving-machine-vox-4k.mp4 \
     -vf scale=1920:1080:flags=lanczos -c:v libx264 -preset medium -crf 20 \
     -pix_fmt yuv420p -c:a copy -movflags +faststart \
     out/the-self-improving-machine-vox-1080p.mp4
   ```

The 4K master decodes cleanly and measures about -16.18 LUFS / -1.65 dBTP
after AAC encoding. The generated source assets are in `media/film/`; the
rendered MP4s are large and are not committed. `media/film/PRODUCTION_QA.md`
records the decode, loudness, caption, and timing checks.

## Self-improving-agent film (Me.wav) — third installment

The third film is built in `projects/self-improving-agent/media/agent/` with local Vox TTS (`Me.wav`), EffectCraft, and ffmpeg-full. The experiment's media subsystem is a deterministic build-orchestration model; this film is a real production of the measured results.

1. Start the local Vox server (outside the repo):

   ```bash
   cd ~/Documents/Projects/vox
   venv/bin/python app.py   # http://127.0.0.1:7860
   ```

2. Re-synthesize the narration with Vox `Me.wav`. Completed sentence WAVs are
   reused, so an interrupted run can resume:

   ```bash
   cd projects/self-improving-agent/media/agent
   python3 synthesize_vox.py
   ```

   This writes `narration.json` (23 beats, 143 sentences, 1070.629 s) and
   `audio/narration.wav` (peak -3 dBFS).

3. Render the 23 4K/30 EffectCraft clips:

   ```bash
   python3 build_clips.py
   ```

   The 23 clips total 1063.733 s.

4. Build the score, SFX, ducked mix, and loudness-normalized master:

   ```bash
   python3 make_audio.py
   ```

   The master is 1078.629 s, 48 kHz stereo 24-bit, -16.24 LUFS / -1.82 dBTP.

5. Generate SRT/ASS captions from the sentence timeline:

   ```bash
   python3 make_captions.py
   ```

   This writes 143 cues (`captions.srt` / `captions.ass`).

6. Assemble the 4K master with ffmpeg-full:

   ```bash
   python3 assemble_film.py
   ```

   Output: `out/the-self-improving-agent-4k.mp4` (1070.633 s, 3840x2160,
   30 fps, H.264/AAC, 1,471,510,094 B). The assembly adds 0.3 s holds per beat
   and trims to the narration timeline; the 1063.733 s of clips plus holds
   lands on 1070.633 s.

7. Create the 1080p web version by scaling the 4K master and copying audio:

   ```bash
   /opt/homebrew/opt/ffmpeg-full/bin/ffmpeg -i out/the-self-improving-agent-4k.mp4 \
     -vf scale=1920:1080:flags=lanczos -c:v libx264 -preset medium -crf 21 \
     -pix_fmt yuv420p -c:a copy -movflags +faststart \
     out/the-self-improving-agent-1080p.mp4
   ```

   Output: 299,747,861 B, 1920x1080/30, 1.913 Mbps, same audio.

8. Verify: full decode exit 0 for both; 4K/1080p measure -16.22 LUFS /
   -1.59 dBTP / LRA 7.60 after AAC; caption bands present at sampled times;
   thumbnail 1280x720 and hero 1600x900 from the 1080p @330 s.

9. Upload the 1080p publicly with the thumbnail and synthetic-media
   disclosure, record `YouTube_upload.json`, and verify with yt-dlp. The MP4s,
   clips, and audio intermediates are not committed; `PRODUCTION_QA.md`
   records the checks. The 4K/1080p are local deliverables.
