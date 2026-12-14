# Self-Improving Agent — Production QA

Measured from the final `Me.wav` film, 2026-12-14. The 4K and 1080p MP4s are local deliverables and are gitignored; the pipeline, timeline, captions, thumbnail, upload record, and this QA are committed.

## Deliverables

| Artifact | Path | Size | Duration | Notes |
| --- | --- | ---: | ---: | --- |
| 4K master | `out/the-self-improving-agent-4k.mp4` | 1,471,510,094 B | 1070.633 s | 3840×2160/30, 10.669 Mbps, AAC 48 kHz stereo 317,919 |
| 1080p web | `out/the-self-improving-agent-1080p.mp4` | 299,747,861 B | 1070.633 s | 1920×1080/30, 1.913 Mbps, same AAC |
| Clips | `clips/beat_*.mp4` | 23 files | 1063.733 s total | 4K/30, 25,000 kbps target |
| Narration | `narration.json`, `audio/narration.wav` | 184,229 B JSON | 1070.629 s | 143 sentences / 23 beats; peak −3.0 dBFS |
| Master audio | `audio/master_audio.wav` | — | 1078.629 s | 48 kHz/24-bit stereo; −16.24 LUFS / −1.82 dBTP before AAC |
| Captions | `captions.srt`, `captions.ass` | 21,135 / 24,081 B | 143 cues | sentence-level; 4K ASS + web SRT |
| Thumbnail | `thumbnail.jpg` | 109,450 B | — | 1280×720 from 1080p @330 s |
| Hero | `/Users/danielkliewer/Projects/site-code/public/images/2026-12-14-sia-hero.jpg` | 151,464 B | — | 1600×900 from 1080p @330 s |
| Upload record | `YouTube_upload.json` / `YouTube_upload_log.jsonl` | — | — | public upload `cUmA-hEoMYk` |

## Verification

- **4K decode:** `ffmpeg -v error -i out/the-self-improving-agent-4k.mp4 -f null -` → exit 0 (59.3 s).
- **1080p decode:** `ffmpeg -v error -i out/the-self-improving-agent-1080p.mp4 -f null -` → exit 0.
- **4K loudness:** `input_i -16.22`, `input_tp -1.59`, `input_lra 7.60`.
- **1080p loudness:** `input_i -16.22`, `input_tp -1.59`, `input_lra 7.60`.
- **Caption bands:** sampled frames at 10/100/300/600/1000/1060 s contain bright caption rows in the lower quarter; 200 s is a sentence gap. OCR remains empty on the 4K burned captions, so QA uses pixel/band analysis.
- **Streams:** 4K video `h264 3840×2160 30/1 10,668,710 bps`, audio `aac 48,000 Hz stereo 317,919 bps`; 1080p video `h264 1920×1080 30/1 1,913,047 bps`, same audio.
- **YouTube:** video `cUmA-hEoMYk`, public, thumbnail set, synthetic-media disclosure on, voice `Me.wav`, 299,747,861 B, sha256 `d13903cc…d2d15b5`. `yt-dlp` reports 1071 s (17:51), public, Daniel Kliewer; the local 1080p master is 1070.633 s. The upload record marks the yt-dlp verification.

## Framework evidence

- `14 passed in 24.45s` (policy, evaluator, audit, experiment, full run).
- 3 cycles / 8 experiments: 5 accepted and deployed to the sandbox, 3 rejected (2 policy, 1 insufficient).
- 6 adversarial scenarios: 5 policy rejects, 1 evaluator reject (memory recall-boost: redundancy 0.9→1.0).
- Audit hash chain PASS; rollback verified; final system metrics as in `runs/experiments/report.md`.
- Framework commits: `7e0c0b7`, `f157d6b` (experiment package); this media pipeline/QA/record commit follows.

## Reproduction

```bash
cd projects/self-improving-agent/media/agent
python3 synthesize_vox.py          # Me.wav narration -> narration.json / audio/narration.wav
python3 build_clips.py             # 23 4K EffectCraft clips -> build/clips_manifest.json
python3 make_audio.py              # score/SFX/mix/master -> audio/master_audio.wav
python3 make_captions.py           # captions.srt / captions.ass
python3 assemble_film.py           # 4K master with burned captions + audio
ffmpeg -i out/the-self-improving-agent-4k.mp4 \
  -vf scale=1920:1080:flags=lanczos -c:v libx264 -preset medium -crf 21 \
  -c:a copy -movflags +faststart out/the-self-improving-agent-1080p.mp4
```

The generated MP4s, clips, and audio intermediates are not committed; the pipeline and timeline are. The media subsystem inside the experiment is a deterministic build-orchestration model; this film is a real production built with Vox/EffectCraft/ffmpeg, but the experiment's media module does not drive that pipeline. Image-generation reliability was not exercised by the experiment's media model.

## Publication

- YouTube: https://www.youtube.com/watch?v=cUmA-hEoMYk (public, 17:51 / 1071 s per yt-dlp; local master 1070.633 s, `Me.wav`, thumbnail, synthetic-media disclosure).
- Site article: `2026-12-14-the-self-improving-agent-engineering-autonomous-infrastructure-evolution`.
- Prior installment: `26t7XrJXyAA` (6:22, `ryan.wav`), unchanged.
