#!/usr/bin/env python3
"""Generate 23 transparent 4K overlays for the self-improving-agent film.

The layout is intentionally generic per beat: a left content panel with the
scene title, beat label, headline, and key points, and a right chapter card
with the scene progress, beat progress, and the five subsystems. The full
sentence text is carried by the burned-in captions; the graphic is the visual
anchor. Outputs: graphics/beat_<ID>.png (3840x2160 RGBA).
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/projects/self-improving-agent/media/agent"
OUT = f"{ROOT}/graphics"
W, H = 3840, 2160
M = 180
CW = W - 2 * M

HELV = "/System/Library/Fonts/HelveticaNeue.ttc"
MENLO = "/System/Library/Fonts/Menlo.ttc"

INK = (232, 237, 242, 255)
MUTED = (148, 166, 177, 255)
DIM = (104, 122, 133, 255)
TEAL = (111, 211, 196, 255)
TEAL_SOFT = (111, 211, 196, 170)
AMBER = (226, 169, 111, 255)
RED = (224, 107, 95, 255)
PANEL = (11, 18, 24, 238)
PANEL_2 = (17, 27, 35, 238)
LINE = (42, 60, 70, 255)
LINE_SOFT = (42, 60, 70, 160)


def fnt(path, size, index=0):
    return ImageFont.truetype(path, size, index=index)


def F(size, bold=False, mono=False, italic=False):
    if mono:
        return fnt(MENLO, size, 1 if bold else 0)
    if italic:
        return fnt(HELV, size, 3 if bold else 2)
    return fnt(HELV, size, 1 if bold else 0)


def text(d, xy, s, font, fill=INK, anchor="la", tracking=0):
    if "\n" in s and not tracking:
        lines = s.split("\n")
        x, y = xy
        lh = int(font.size * 1.22)
        if anchor[1] == "m":
            y -= lh * (len(lines) - 1) / 2
        elif anchor[1] == "s":
            y -= lh * (len(lines) - 1)
        for i, line in enumerate(lines):
            d.text((x, y + i * lh), line, font=font, fill=fill, anchor=anchor)
        return None
    if tracking:
        chars = list(s)
        widths = [d.textlength(c, font=font) for c in chars]
        total = sum(widths) + tracking * max(0, len(chars) - 1)
        x, y = xy
        if anchor[0] == "m":
            x -= total / 2
        elif anchor[0] == "r":
            x -= total
        for c, w in zip(chars, widths):
            d.text((x, y), c, font=font, fill=fill, anchor=anchor)
            x += w + tracking
        return total
    d.text(xy, s, font=font, fill=fill, anchor=anchor)
    return d.textlength(s, font=font) if anchor[0] == "l" else None


def wrap(d, s, font, max_width):
    words = s.split()
    lines, line = [], ""
    for w in words:
        test = (line + " " + w).strip()
        if d.textlength(test, font=font) <= max_width:
            line = test
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def panel(d, box, fill=PANEL, outline=LINE, radius=28, width=3):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def accent_bar(d, box, color=TEAL, thickness=12, radius=28):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x0 + thickness, y1], radius=thickness // 2, fill=color)


def beat_rail(d, x, y, total, current, width=24, gap=8, height=10):
    for i in range(total):
        cx = x + i * (width + gap)
        color = TEAL if i == current else (LINE if i < current else (70, 92, 104, 255))
        d.rounded_rectangle([cx, y, cx + width, y + height], radius=height // 2, fill=color)


def scene_rail(d, x, y, total, current, width=92, gap=14, height=18):
    for i in range(total):
        cx = x + i * (width + gap)
        color = TEAL if i == current else (LINE if i < current else (70, 92, 104, 255))
        d.rounded_rectangle([cx, y, cx + width, y + height], radius=height // 2, fill=color)


def draw_beat(d, scene, beat, beat_idx, total_beats, scene_idx, total_scenes):
    # Left content panel.
    panel(d, [M, 150, 2460, 2010])
    accent_bar(d, [M, 150, M + 14, 2010], TEAL, 14)

    text(d, [M + 110, 240], scene["title"].upper(), F(34, bold=True), MUTED, tracking=3)
    text(d, [M + 110, 320], f"BEAT {beat['id']}   ·   {beat_idx:02d}/{total_beats}",
         F(30, mono=True), TEAL, tracking=1)
    d.line([M + 110, 400, M + 2220, 400], fill=LINE, width=2)

    headline = beat["sentences"][0]
    headline_lines = wrap(d, headline, F(82, bold=True), 2010)[:2]
    y = 470
    for line in headline_lines:
        text(d, [M + 110, y], line, F(82, bold=True), INK)
        y += 112
    y += 34
    text(d, [M + 110, y], "KEY POINTS", F(26, mono=True), DIM, tracking=3)
    y += 86

    for sentence in beat["sentences"][1:6]:
        d.rectangle([M + 112, y + 20, M + 134, y + 42], fill=TEAL_SOFT)
        lines = wrap(d, sentence, F(44), 1900)[:3]
        for line in lines:
            text(d, [M + 190, y], line, F(44), INK)
            y += 62
        y += 24
        if y > 1880:
            break

    text(d, [M + 110, 1918], "THE SELF-IMPROVING AGENT", F(24, mono=True), DIM, tracking=2)

    # Right chapter card: scene number, title, scene/beat progress.
    panel(d, [2560, 150, 3660, 1100], PANEL_2, LINE, radius=34)
    text(d, [2660, 240], f"{scene_idx:02d}", F(210, bold=True), (72, 102, 112, 255))
    text(d, [2660, 540], scene["title"].upper(), F(54, bold=True), INK)
    text(d, [2660, 640], "CHAPTER", F(24, mono=True), DIM, tracking=3)
    scene_rail(d, 2660, 720, total_scenes, scene_idx, width=92, gap=14, height=18)
    for i in range(total_scenes):
        label = str(i + 1).zfill(2)
        cx = 2660 + i * (92 + 14)
        text(d, [cx, 752], label, F(22, mono=True), TEAL if i == scene_idx else DIM)
    beat_rail(d, 2660, 880, total_beats, beat_idx - 1, width=24, gap=8, height=12)
    text(d, [2660, 920], "BEAT PROGRESS", F(22, mono=True), DIM, tracking=2)

    # Right lower card: the five subsystems.
    panel(d, [2560, 1160, 3660, 1740], PANEL_2, LINE, radius=34)
    text(d, [2660, 1240], "FIVE SUBSYSTEMS", F(26, mono=True), DIM, tracking=3)
    subsystems = ["MEMORY", "TOOLS", "REASONING", "MEDIA", "GOVERNANCE"]
    for i, name in enumerate(subsystems):
        yy = 1330 + i * 82
        d.rectangle([2660, yy + 12, 2684, yy + 36], fill=TEAL_SOFT if i < 5 else TEAL_SOFT)
        text(d, [2710, yy], name, F(38, bold=True), INK)
    text(d, [2660, 1710], "POLICY · EVALUATOR · AUDIT · ROLLBACK", F(22, mono=True), DIM, tracking=1)

    # Bottom footer across the frame.
    d.line([M, 1990, W - M, 1990], fill=LINE, width=2)
    text(d, [M, 2018], "THE SELF-IMPROVING AGENT", F(26, mono=True), DIM, tracking=2)
    text(d, [W - M, 2018], "ENGINEERING AUTONOMOUS INFRASTRUCTURE EVOLUTION",
         F(24, mono=True), DIM, anchor="ra", tracking=1)


def main():
    os.makedirs(OUT, exist_ok=True)
    data = json.load(open(f"{ROOT}/beats_raw.json"))
    scenes = data["scenes"]
    total_beats = sum(len(s["beats"]) for s in scenes)
    beat_idx = 0
    for scene_idx, scene in enumerate(scenes, 1):
        for beat in scene["beats"]:
            beat_idx += 1
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            draw_beat(d, scene, beat, beat_idx, total_beats, scene_idx, len(scenes))
            out = f"{OUT}/beat_{beat['id']}.png"
            img.save(out)
            print("wrote", os.path.basename(out), img.size, img.getchannel("A").getextrema())
    print(f"DONE {beat_idx} overlays")


if __name__ == "__main__":
    main()
