# Production QA — The Self-Improving Machine (Vox)

Date: 2026-12-13

## Deliverables

| Version | Path | Duration | Size | Video | Audio |
|---|---|---|---:|---|---|
| 4K master | `media/film/out/the-self-improving-machine-vox-4k.mp4` | 381.466667 s | 761,166,652 B | 3840×2160, 30 fps, H.264, 15.636 Mbps | AAC, 48 kHz stereo, 317,481 bps |
| 1080p web | `media/film/out/the-self-improving-machine-vox-1080p.mp4` | 381.466667 s | 112,741,038 B | 1920×1080, 30 fps, H.264, 2.038 Mbps | AAC, 48 kHz stereo, 317,481 bps |

Both use `+faststart` and are encoded from the same 4K master (the 1080p
version scales video and copies audio).

## Verification

- **Full decode:** `ffmpeg -v error -i <file> -f null -` exited 0 for both
  deliverables with no errors.
- **Loudness (after AAC):** both measure **−16.18 LUFS**, **−1.65 dBTP**,
  **LRA 7.20**.
- **Narration master:** `audio/master_audio.wav` is 389.454 s, 48 kHz stereo
  24-bit, **−16.24 LUFS / −1.82 dBTP** before AAC.
- **Vox narration:** 78 sentences across 23 beats, 332.4534 s of speech on a
  381.4537 s timeline, 24 kHz mono, peak −3 dBFS. Voice: Vox `ryan.wav`.
- **Clips:** 23/23 EffectCraft comps, 374.37 s total, 3840×2160/30.
- **Captions:** 78 sentence captions generated as SRT and 4K ASS. The ASS is
  burned into both deliverables. Frame checks at 10 s, 100 s, 200 s, 300 s,
  and 370 s show caption text bands in the lower third.
- **ASR:** faster-whisper `base.en` produced 150 segments from the Vox
  narration; the transcript is intelligible and follows the script. A few
  ASR homophone artifacts (“reference want another,” “then test it”) are
  transcription quirks, not narration errors.
- **Timing:** the 23 clips total 374.37 s. The assembly adds 23 × 0.3 s
  inter-beat holds (6.9 s) and a 0.187 s tail, targeting 381.454 s. The
  container reports 381.466667 s, which includes AAC frame padding; the
  programmed audio/video timeline is 381.4537 s.

## Notes

- The 4K master is the archival/high-production deliverable. The 1080p file
  is the web version.
- Tesseract is unreliable on the 4K caption font; caption presence was
  verified by frame row-profile analysis and by the ASS source, not OCR.
- The earlier 6:07 slide deck at `media/out/the-self-improving-machine.mp4`
  is superseded.
- The generated MP4s are large and are not committed. Reproduction commands
  are in `docs/REPRODUCIBILITY.md`.
