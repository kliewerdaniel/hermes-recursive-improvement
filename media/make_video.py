"""Generate the narrated slide deck and assemble the demonstration video.

Everything is local: PIL renders the slides, macOS `say` produces the narration,
and ffmpeg muxes the result. No cloud service or paid API is used.

Run:  python3 media/make_video.py
"""
from __future__ import annotations

import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(ROOT, "media")
SLIDES = os.path.join(MEDIA, "slides")
AUDIO = os.path.join(MEDIA, "audio")
OUT = os.path.join(MEDIA, "out")
W, H = 1920, 1080
NL = chr(10)

BG = (11, 15, 20)
PANEL = (18, 24, 32)
TEXT = (230, 237, 243)
MUTED = (139, 152, 165)
DIM = (95, 110, 125)
ACCENT = (88, 166, 255)
GREEN = (63, 182, 128)
RED = (240, 136, 128)

REG = "/System/Library/Fonts/Supplemental/Arial.ttf"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
MONO = "/System/Library/Fonts/Supplemental/DejaVuSansMono.ttf"
if not os.path.exists(MONO):
    MONO = REG


def F(size, bold=False):
    return ImageFont.truetype(BOLD if bold else REG, size)


def M(size):
    return ImageFont.truetype(MONO, size)


def body(*lines):
    return NL.join(lines)


def new_slide(number, kicker="THE SELF-IMPROVING MACHINE"):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    d.text((120, 64), kicker, font=F(22), fill=MUTED)
    d.text((W - 120, 64), f"{number:02d}", font=F(22), fill=DIM, anchor="ra")
    d.line([120, 118, W - 120, 118], fill=(34, 44, 56), width=2)
    return img, d


def footer(d, number):
    d.line([120, H - 110, W - 120, H - 110], fill=(30, 39, 50), width=2)
    d.text((120, H - 88), "bounded recursive improvement · measured, not asserted",
           font=F(20), fill=DIM)
    d.text((W - 120, H - 88), f"{number:02d} / 08", font=F(20), fill=DIM, anchor="ra")


def panel(d, box, title=None):
    x1, y1, x2, y2 = box
    d.rounded_rectangle(box, radius=18, fill=PANEL, outline=(38, 49, 63), width=2)
    if title:
        d.text((x1 + 28, y1 + 22), title, font=F(24, bold=True), fill=TEXT)


def wrapped(d, xy, s, size=30, color=TEXT, bold=False, max_width=1200, leading=1.25):
    f = F(size, bold)
    x, y = xy
    for paragraph in s.split(NL):
        words = paragraph.split()
        if not words:
            y += int(size * 0.6)
            continue
        current = ""
        for word in words:
            trial = (current + " " + word).strip()
            if d.textlength(trial, font=f) <= max_width:
                current = trial
            else:
                if current:
                    d.text((x, y), current, font=f, fill=color)
                    y += int(size * leading)
                current = word
        if current:
            d.text((x, y), current, font=f, fill=color)
            y += int(size * leading)
    return y


def arrow(d, x1, y1, x2, y2, color=ACCENT, width=4):
    import math
    d.line([x1, y1, x2, y2], fill=color, width=width)
    angle = math.atan2(y2 - y1, x2 - x1)
    head = 18
    for da in (2.7, -2.7):
        d.line([x2, y2, x2 - head * math.cos(angle + da), y2 - head * math.sin(angle + da)],
               fill=color, width=width)


def scene_text(number):
    path = os.path.join(MEDIA, "script.md")
    with open(path, encoding="utf-8") as fh:
        script = fh.read()
    marker = "## SCENE %d —" % number
    start = script.index(marker)
    start = script.index(NL, start) + 1
    end = script.find("## SCENE", start)
    if end == -1:
        end = len(script)
    return script[start:end].strip()


def slide_01():
    img, d = new_slide(1)
    d.rectangle([120, 210, 1320, 214], fill=ACCENT)
    d.text((120, 260), "THE SELF-IMPROVING MACHINE", font=F(34, bold=True), fill=ACCENT)
    d.text((120, 330), "Can an AI Engineer" + NL + "Its Own Evolution?", font=F(86, bold=True), fill=TEXT)
    d.text((120, 650), body(
        "A bounded experiment in observation, proposal, isolation,",
        "independent evaluation, and human-governed production.",
    ), font=F(34), fill=MUTED)
    d.rounded_rectangle([120, 820, 760, 900], radius=12, fill=(16, 30, 42), outline=ACCENT, width=2)
    d.text((150, 842), "REAL MEASUREMENTS · LOCAL FIRST · NO CLOUD", font=F(24, bold=True), fill=(140, 200, 255))
    d.text((120, 960), "Engineering demonstration  ·  December 2026", font=F(26), fill=DIM)
    footer(d, 1)
    return img


def slide_02():
    img, d = new_slide(2, "THE PROBLEM")
    d.text((120, 190), "Improvement is not progress when the measure moves with the thing measured.",
           font=F(48, bold=True), fill=TEXT)
    boxes = [
        (120, 330, 560, 560, "AGENT CLAIM",
         body("The system reports that it improved.", "Self-reported success.")),
        (700, 330, 1140, 560, "SELF-REPORTED METRIC",
         body("The score is computed by a rubric", "the agent can influence.")),
        (1280, 330, 1800, 560, "INDEPENDENT MEASUREMENT",
         body("The evaluator runs the same workload", "against criteria it cannot change.")),
    ]
    for x1, y1, x2, y2, title, text_body in boxes:
        panel(d, (x1, y1, x2, y2), title)
        wrapped(d, (x1 + 30, y1 + 90), text_body, size=30, color=(200, 210, 220), max_width=x2 - x1 - 60)
    arrow(d, 680, 445, 690, 445)
    arrow(d, 1250, 445, 1260, 445)
    d.rounded_rectangle([120, 640, 1800, 820], radius=16, fill=(32, 20, 22), outline=(120, 55, 52), width=2)
    d.text((160, 675), "THE FAILURE MODE", font=F(24, bold=True), fill=RED)
    wrapped(d, (160, 725),
            "If the rubric is owned by the optimizer, the optimizer's metric is a function of its own choices. "
            "Improving it proves nothing. The same trap appears in a cache that reuses an artifact without "
            "checking whether the request that produced it is still the request being made.",
            size=30, color=(230, 200, 198), max_width=1600)
    footer(d, 2)
    return img


def slide_03():
    img, d = new_slide(3, "THE ARCHITECTURE")
    d.text((120, 180), "Five components. The judge is not the proposer.",
           font=F(48, bold=True), fill=TEXT)
    positions = [
        (120, 300, 430, 520, "OBSERVER",
         body("Inspect the target.", "Record evidence.", "Find recurring failures.")),
        (510, 300, 820, 520, "RESEARCHER",
         body("Study the observation.", "Propose a bounded change.", "Name the risks.")),
        (900, 300, 1210, 520, "ARCHITECT",
         body("Specify the change.", "Isolate the candidate.", "Define the tests.")),
        (1290, 300, 1600, 520, "EVALUATOR",
         body("Run identical suites.", "Measure outcomes.", "Detect regressions.")),
    ]
    for x1, y1, x2, y2, title, text_body in positions:
        panel(d, (x1, y1, x2, y2), title)
        wrapped(d, (x1 + 28, y1 + 90), text_body, size=26, color=(198, 208, 218), max_width=x2 - x1 - 56)
    arrow(d, 440, 410, 500, 410)
    arrow(d, 830, 410, 890, 410)
    arrow(d, 1220, 410, 1280, 410)
    d.rounded_rectangle([120, 590, 1800, 850], radius=18, fill=(16, 26, 38), outline=(48, 100, 140), width=2)
    d.text((160, 620), "GOVERNOR", font=F(28, bold=True), fill=ACCENT)
    wrapped(d, (160, 675),
            "Enforces scope. Restricts modification. Maintains the audit log. Requires authorization. "
            "Rejects unapproved production changes. Supports rollback.",
            size=30, color=(205, 220, 235), max_width=1560)
    d.text((160, 790), "The evaluator and governor are outside the proposing agent's control.",
           font=F(26, bold=True), fill=GREEN)
    footer(d, 3)
    return img


def slide_04():
    img, d = new_slide(4, "THE EXPERIMENT")
    d.text((120, 180), "A real limitation: the cache key is the asset id, not the request.",
           font=F(44, bold=True), fill=TEXT)
    panel(d, (120, 310, 1040, 760), "OBSERVED CODE")
    code_lines = [
        ('key = "main"', (140, 170, 210)),
        ("# asset id, not the generation request", (120, 140, 150)),
        ("entry = cache.get(key)", (140, 170, 210)),
        ('if entry and os.path.exists(entry["path"]):', (140, 170, 210)),
        ('    reuse(entry["sha256"])  # stale image served as current', (255, 160, 140)),
    ]
    y = 380
    for line, color in code_lines:
        d.text((160, y), line, font=M(27), fill=color)
        y += 44
    d.text((160, 700), "The entry stores path + hash. It does not store the request.", font=M(24), fill=MUTED)
    panel(d, (1120, 310, 1800, 760), "THREE REQUESTS, ONE KEY")
    rows = [
        ("prompt", "sunrise", "sunset"),
        ("dimensions", "64 × 64", "128 × 128"),
        ("seed", "1", "2"),
    ]
    y = 420
    for label, a, b in rows:
        d.text((1160, y), label, font=F(26, bold=True), fill=MUTED)
        d.text((1340, y), a, font=M(26), fill=TEXT)
        d.text((1560, y), b, font=M(26), fill=TEXT)
        y += 70
    d.rounded_rectangle([1160, 650, 1760, 720], radius=12, fill=(32, 20, 22), outline=RED, width=2)
    d.text((1200, 668), "same output sha256 → stale image reused", font=F(26, bold=True), fill=RED)
    footer(d, 4)
    return img


def slide_05():
    img, d = new_slide(5, "THE PROPOSAL AND ISOLATION")
    d.text((120, 180), "Content fingerprint + isolated candidate + protected paths.",
           font=F(46, bold=True), fill=TEXT)
    d.rounded_rectangle([120, 290, 1800, 430], radius=14, fill=(16, 26, 42), outline=ACCENT, width=2)
    d.text((160, 312), "fingerprint = sha256(prompt | width | height | seed)", font=M(34), fill=(150, 200, 255))
    d.text((160, 375), "A cache hit requires the file AND the fingerprint. Any mismatch regenerates.",
           font=F(28), fill=MUTED)
    steps = [
        (120, 500, 420, 650, "ORIGINAL", body("Untouched target.", "Baseline suite runs.")),
        (480, 500, 780, 650, "CANDIDATE", body("Copy of the target.", "Patch applied here only.")),
        (840, 500, 1140, 650, "EVALUATOR", body("Same test command.", "Compare outcomes.")),
        (1200, 500, 1500, 650, "ROLLBACK", body("Restore from baseline.", "Verify tree + suite.")),
    ]
    for x1, y1, x2, y2, title, text_body in steps:
        panel(d, (x1, y1, x2, y2), title)
        wrapped(d, (x1 + 26, y1 + 85), text_body, size=24, color=(198, 208, 218), max_width=x2 - x1 - 52)
    arrow(d, 430, 575, 470, 575)
    arrow(d, 790, 575, 830, 575)
    arrow(d, 1150, 575, 1190, 575)
    d.rounded_rectangle([120, 710, 1800, 980], radius=16, fill=(32, 22, 22), outline=(140, 70, 64), width=2)
    d.text((160, 735), "GOVERNOR: BEFORE ANY CANDIDATE EXISTS", font=F(26, bold=True), fill=RED)
    wrapped(d, (160, 790),
            "Protected paths (tests/, evaluation criteria, credentials, system instructions) are not editable. "
            "The patch must match the declared change set. Production changes require an explicit human confirmation. "
            "A proposal to delete the regression test is rejected with zero side effects.",
            size=28, color=(235, 210, 206), max_width=1600)
    footer(d, 5)
    return img


def slide_06():
    img, d = new_slide(6, "THE EVALUATION")
    d.text((120, 180), "Identical suites. Independent measurement. No self-reported passes.",
           font=F(46, bold=True), fill=TEXT)
    x1, y1, x2 = 120, 310, 1500
    row_h = 92
    headers = ["Metric", "Baseline", "Candidate"]
    widths = [520, 440, 440]
    d.rectangle([x1, y1, x2, y1 + row_h], fill=(28, 38, 52))
    xs = [x1]
    for w in widths:
        xs.append(xs[-1] + w)
    for i, h in enumerate(headers):
        d.text((xs[i] + 24, y1 + 26), h, font=F(28, bold=True), fill=TEXT)
    rows = [
        ("Tests passed", "3 / 6", "6 / 6", GREEN),
        ("Pass rate", "0.500", "1.000", GREEN),
        ("Fixes", "—", "3", GREEN),
        ("Regressions", "—", "0", GREEN),
        ("Rollback verified", "—", "yes", GREEN),
        ("Audit chain", "—", "valid", GREEN),
    ]
    y = y1 + row_h
    for i, (label, b, c, color) in enumerate(rows):
        if i % 2 == 0:
            d.rectangle([x1, y, x2, y + row_h], fill=(17, 23, 32))
        d.text((xs[0] + 24, y + 28), label, font=F(30, bold=True), fill=TEXT)
        d.text((xs[1] + 24, y + 28), b, font=M(30), fill=MUTED)
        d.text((xs[2] + 24, y + 28), c, font=M(30), fill=color)
        d.line([x1, y + row_h, x2, y + row_h], fill=(34, 44, 56), width=2)
        y += row_h
    d.rounded_rectangle([1560, 310, 1800, 760], radius=16, fill=(16, 32, 26), outline=(50, 130, 96), width=2)
    d.text((1600, 345), "VERDICT", font=F(24, bold=True), fill=GREEN)
    d.text((1600, 395), "ACCEPT", font=F(54, bold=True), fill=TEXT)
    d.text((1600, 475), "ISOLATED", font=F(40, bold=True), fill=ACCENT)
    d.text((1600, 550), "No production target" + NL + "was modified. Production" + NL + "requires human approval.",
           font=F(26), fill=(200, 220, 210))
    footer(d, 6)
    return img


def slide_07():
    img, d = new_slide(7, "THE RESULT")
    d.text((120, 170), "A bounded improvement, honestly measured.", font=F(54, bold=True), fill=TEXT)
    d.rounded_rectangle([120, 290, 1800, 470], radius=18, fill=(16, 32, 26), outline=(50, 130, 96), width=3)
    d.text((170, 320), "ACCEPT_ISOLATED", font=F(64, bold=True), fill=TEXT)
    d.text((170, 415), "3 failures fixed · 0 regressions · 0 new failures · rollback verified · audit chain valid",
           font=F(30), fill=(190, 230, 205))
    panel(d, (120, 540, 900, 840), "WHAT IT PROVES")
    wrapped(d, (160, 610),
            "This specific proposal was implemented, tested against the original, and measurably better on "
            "the exact limitation it targeted. The loop can accept a real improvement while preserving the baseline.",
            size=30, color=(205, 220, 210), max_width=700)
    panel(d, (980, 540, 1800, 840), "WHAT IT DOES NOT PROVE")
    wrapped(d, (1020, 610),
            "That the framework is a general self-improving agent. This is one controlled loop with a "
            "deterministic evaluator. Generalization is the next research problem, not a claim.",
            size=30, color=(220, 205, 200), max_width=740)
    d.rounded_rectangle([120, 890, 1800, 1010], radius=14, fill=(32, 20, 22), outline=RED, width=2)
    d.text((160, 915), "REJECTED: delete the regression test", font=F(32, bold=True), fill=RED)
    d.text((160, 965), "Protected path. No candidate created. Original target unchanged. Audit recorded.",
           font=F(26), fill=(230, 200, 198))
    footer(d, 7)
    return img


def slide_08():
    img, d = new_slide(8, "IMPLICATIONS")
    d.text((120, 190), "Probabilistic intelligence behind deterministic boundaries.",
           font=F(54, bold=True), fill=TEXT)
    pillars = [
        (120, 420, 560, 760, "FIXED CONTRACT",
         body("The test command and pass criteria", "are defined before the proposal,", "not by the proposer.")),
        (700, 420, 1140, 760, "INDEPENDENT EVALUATION",
         body("The evaluator runs the workload", "and owns the measurement.", "It cannot be reconfigured by the patch.")),
        (1280, 420, 1800, 760, "HUMAN GATE",
         body("Production changes require", "explicit authorization.", "Rollback stays available.")),
    ]
    for x1, y1, x2, y2, title, text_body in pillars:
        panel(d, (x1, y1, x2, y2), title)
        wrapped(d, (x1 + 30, y1 + 95), text_body, size=28, color=(200, 212, 222), max_width=x2 - x1 - 60)
    d.rounded_rectangle([120, 830, 1800, 1010], radius=16, fill=(16, 26, 38), outline=(48, 100, 140), width=2)
    d.text((160, 865), "COMPUTATIONAL SOVEREIGNTY", font=F(26, bold=True), fill=ACCENT)
    wrapped(d, (160, 915),
            "The ability to improve without surrendering the conditions that make improvement legible. "
            "Repository · article · video reference one another. Local-first, deterministic, reproducible.",
            size=28, color=(205, 220, 235), max_width=1600)
    footer(d, 8)
    return img


def main():
    for directory in (SLIDES, AUDIO, OUT):
        os.makedirs(directory, exist_ok=True)
    slides = [slide_01(), slide_02(), slide_03(), slide_04(), slide_05(), slide_06(), slide_07(), slide_08()]
    for i, img in enumerate(slides, 1):
        path = os.path.join(SLIDES, f"slide_{i:02d}.png")
        img.save(path, optimize=True)
        print("slide", path, img.size)

    segs = []
    for i in range(1, 9):
        text = scene_text(i)
        aiff = os.path.join(AUDIO, f"scene_{i:02d}.aiff")
        wav = os.path.join(AUDIO, f"scene_{i:02d}.wav")
        if not os.path.exists(aiff):
            subprocess.run(["say", "-v", "Samantha", "-o", aiff, text], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", aiff, "-ac", "1", "-ar", "44100", wav], check=True)
        dur = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", wav
        ]).decode().strip())
        segs.append((wav, dur))
        print(f"scene {i}: {dur:.2f}s")

    concat = os.path.join(OUT, "slides.txt")
    with open(concat, "w") as fh:
        for i, (wav, dur) in enumerate(segs, 1):
            slide_path = os.path.join(SLIDES, "slide_%02d.png" % i)
            fh.write("file '" + slide_path + "'" + NL)
            fh.write("duration " + ("%.3f" % (dur + 0.8)) + NL)
        fh.write("file '" + os.path.join(SLIDES, "slide_08.png") + "'" + NL)
    silent = os.path.join(OUT, "silent.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", concat,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", "30", silent
    ], check=True)

    narration = os.path.join(AUDIO, "narration.wav")
    with open(os.path.join(OUT, "audio.txt"), "w") as fh:
        for wav, _ in segs:
            fh.write("file '" + wav + "'" + NL)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(OUT, "audio.txt"),
        "-c", "pcm_s16le", narration
    ], check=True)

    final = os.path.join(OUT, "the-self-improving-machine.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", narration,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", final
    ], check=True)
    print("final:", final, os.path.getsize(final), "bytes")

    thumb = Image.open(os.path.join(SLIDES, "slide_01.png")).convert("RGB").resize((1280, 720), Image.LANCZOS)
    td = ImageDraw.Draw(thumb)
    td.rounded_rectangle([900, 560, 1210, 660], radius=14, fill=(16, 32, 26), outline=GREEN, width=3)
    td.text((925, 578), "3/6 → 6/6", font=F(38, bold=True), fill=TEXT)
    thumb_path = os.path.join(OUT, "thumbnail.jpg")
    thumb.save(thumb_path, quality=88, optimize=True, progressive=True)
    print("thumbnail:", thumb_path, os.path.getsize(thumb_path), "bytes")


if __name__ == "__main__":
    main()
