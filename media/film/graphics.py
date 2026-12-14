#!/usr/bin/env python3
"""Generate the 23 4K transparent graphic overlays for the film.

Design system:
  - 3840x2160, transparent canvas, margin 220 px.
  - Helvetica Neue for display/body, Menlo for code/data.
  - Ink, muted, teal (independent/evaluation), amber (approval/limit), red (reject).
Every layout is deterministic and uses measured text wrapping so no line runs
past the safe area. Outputs: graphics/beat_<ID>.png
"""
import json, os
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/media/film"
OUT = f"{ROOT}/graphics"
W, H = 3840, 2160
M = 220
CW = W - 2 * M  # 3400

HELV = "/System/Library/Fonts/HelveticaNeue.ttc"
MENLO = "/System/Library/Fonts/Menlo.ttc"

INK = (232, 237, 242, 255)
MUTED = (148, 166, 177, 255)
DIM = (104, 122, 133, 255)
TEAL = (111, 211, 196, 255)
TEAL_SOFT = (111, 211, 196, 170)
AMBER = (226, 169, 111, 255)
AMBER_SOFT = (226, 169, 111, 170)
RED = (224, 107, 95, 255)
RED_SOFT = (224, 107, 95, 170)
PANEL = (11, 18, 24, 238)
PANEL_2 = (17, 27, 35, 238)
LINE = (42, 60, 70, 255)
LINE_SOFT = (42, 60, 70, 160)
WHITE = (255, 255, 255, 255)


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


def accent_bar(d, box, color=TEAL, thickness=10, radius=28):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x0 + thickness, y1], radius=thickness // 2,
                        fill=color)


def arrow(d, p1, p2, color=TEAL, width=8, head=30, dashed=False, dash=26, gap=22):
    x1, y1 = p1
    x2, y2 = p2
    if dashed:
        dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        if dist == 0:
            return
        ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
        t = 0.0
        while t < dist:
            a = (x1 + ux * t, y1 + uy * t)
            b = (x1 + ux * min(t + dash, dist), y1 + uy * min(t + dash, dist))
            d.line([a, b], fill=color, width=width)
            t += dash + gap
    else:
        d.line([p1, p2], fill=color, width=width)
    # arrowhead at p2
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    left = (x2 - head * math.cos(ang - 0.42), y2 - head * math.sin(ang - 0.42))
    right = (x2 - head * math.cos(ang + 0.42), y2 - head * math.sin(ang + 0.42))
    d.polygon([p2, left, right], fill=color)


def kicker(d, x, y, s, color=TEAL, size=40, tracking=7):
    text(d, (x, y), s.upper(), F(size), color, "la", tracking)


def headline(d, x, y, lines, size=120, color=INK, leading=None, bold=True):
    f = F(size, bold=True)
    leading = leading or int(size * 1.02)
    for i, line in enumerate(lines):
        text(d, (x, y + i * leading), line, f, color, "la")


def body(d, x, y, s, size=44, color=MUTED, max_width=CW, leading=1.35, bold=False):
    f = F(size, bold=bold)
    lines = wrap(d, s, f, max_width)
    for i, line in enumerate(lines):
        text(d, (x, y + i * int(size * leading)), line, f, color, "la")
    return len(lines)


def small(d, x, y, s, size=32, color=DIM, max_width=CW, bold=False, tracking=0):
    f = F(size, bold=bold)
    lines = wrap(d, s, f, max_width)
    for i, line in enumerate(lines):
        text(d, (x, y + i * int(size * 1.3)), line, f, color, "la", tracking)


def footnote(d, s, y=1980, size=32, color=DIM, x=M):
    small(d, x, y, s, size=size, color=color, max_width=CW)


def chip(d, box, s, fill=PANEL_2, outline=LINE, color=INK, size=34, bold=True,
         pad=28, radius=18):
    x0, y0, x1, y1 = box
    panel(d, box, fill=fill, outline=outline, radius=radius, width=2)
    f = F(size, bold=bold)
    lines = s.split("\n")
    w = max(d.textlength(line, font=f) for line in lines)
    text(d, ((x0 + x1) / 2, (y0 + y1) / 2 + 2), s, f, color, "mm")


def node(d, box, number, title, subtitle=None, accent_color=TEAL, title_size=52,
         sub_size=34, number_size=34):
    x0, y0, x1, y1 = box
    panel(d, box, fill=PANEL, outline=LINE, radius=26, width=3)
    accent_bar(d, box, accent_color, 10)
    if number:
        text(d, (x0 + 42, y0 + 34), number, F(number_size, bold=True), accent_color, "la")
    text(d, (x0 + 42, y0 + 92), title.upper(), F(title_size, bold=True), INK, "la")
    if subtitle:
        body(d, x0 + 42, y0 + 92 + int(title_size * 1.25), subtitle,
             size=sub_size, color=MUTED, max_width=(x1 - x0) - 84, leading=1.28)


def code_block(d, box, lines, size=40, highlight=None, title=None):
    """lines: list of (text, color, bold) or plain strings. highlight: set of line indices."""
    x0, y0, x1, y1 = box
    panel(d, box, fill=(7, 12, 17, 245), outline=LINE, radius=24, width=3)
    y = y0 + 46
    if title:
        text(d, (x0 + 34, y0 + 26), title, F(28, bold=True), DIM, "la", 4)
        y = y0 + 74
    for i, line in enumerate(lines):
        if isinstance(line, str):
            s, col, bold = line, INK, False
        else:
            s, col, bold = (list(line) + [INK, False])[:3]
        if highlight and i in highlight:
            d.rounded_rectangle([x0 + 18, y - 12, x1 - 24, y + int(size * 1.45)],
                                radius=10, fill=(226, 169, 111, 34))
        text(d, (x0 + 42, y), s, F(size, bold=bold, mono=True), col, "la")
        y += int(size * 1.45)


def table(d, x, y, rows, col_widths, row_h=118, header=None, size=40,
          header_size=32, highlight_rows=None, accent=TEAL):
    """rows: list of lists of strings. col_widths sum to the table width."""
    highlight_rows = highlight_rows or set()
    total_w = sum(col_widths)
    cx = x
    if header:
        text(d, (x, y), header[0], F(header_size, bold=True), MUTED, "la", 3)
        for j, h in enumerate(header[1:], 1):
            text(d, (x + sum(col_widths[:j]) + 32, y), h, F(header_size, bold=True),
                 MUTED, "la", 3)
        y += 74
        d.line([x, y, x + total_w, y], fill=LINE, width=3)
        y += 34
    for i, row in enumerate(rows):
        if i in highlight_rows:
            d.rounded_rectangle([x - 24, y - 22, x + total_w + 24, y + row_h - 22],
                                radius=16, fill=(111, 211, 196, 22))
        cx = x
        for j, cell in enumerate(row):
            col = INK if j == 0 else MUTED
            if i in highlight_rows and j == 1:
                col = accent
            text(d, (cx, y + (row_h - int(size * 1.2)) / 2), str(cell),
                 F(size, bold=(j == 0)), col, "la")
            cx += col_widths[j]
        d.line([x, y + row_h, x + total_w, y + row_h], fill=LINE_SOFT, width=2)
        y += row_h
    return y


def stat(d, box, big, label, note=None, accent=TEAL, big_size=170):
    x0, y0, x1, y1 = box
    panel(d, box, fill=PANEL, outline=LINE, radius=26, width=3)
    accent_bar(d, box, accent, 12)
    text(d, (x0 + 46, y0 + 64), big, F(big_size, bold=True), accent, "la")
    text(d, (x0 + 46, y0 + 64 + int(big_size * 1.15)), label.upper(),
         F(34, bold=True), MUTED, "la", 4)
    if note:
        body(d, x0 + 46, y1 - 150, note, size=34, color=DIM, max_width=(x1 - x0) - 92)


# ---------------------------------------------------------------------------
# layouts
# ---------------------------------------------------------------------------

def beat_title(d):
    kicker(d, M, 230, "A bounded experiment")
    headline(d, M, 430, ["CAN AN AI", "ENGINEER ITS OWN", "EVOLUTION?"], size=190)
    text(d, (M, 1120), "Can a system propose a change to itself — and prove it",
         F(58), MUTED, "la")
    text(d, (M, 1200), "with an evaluation it does not control?", F(58), MUTED, "la")
    d.line([M, 1450, M + 1200, 1450], fill=TEAL, width=4)
    text(d, (M, 1510), "OBSERVE   →   DIAGNOSE   →   PROPOSE   →   ISOLATE   →   EVALUATE   →   GOVERN",
         F(38, bold=True), DIM, "la", 4)
    text(d, (W - M, 2040), "HERMES   ·   LOCAL-FIRST   ·   DETERMINISTIC   ·   ON DISK",
         F(32, bold=True), DIM, "ra", 4)


def beat_thesis(d):
    kicker(d, M, 230, "The answer is narrow")
    headline(d, M, 380, ["A bounded system can improve.", "It cannot unilaterally",
                        "redefine the evidence."], size=118)
    # left panel
    panel(d, (M, 1010, 1560, 1780), fill=PANEL, outline=LINE, radius=30)
    accent_bar(d, (M, 1010, 1560, 1780), TEAL, 12)
    text(d, (M + 56, 1070), "CAN IMPROVE", F(38, bold=True), TEAL, "la", 6)
    body(d, M + 56, 1160, "Fix a specific limitation, inside a declared scope, with a "
         "reproducible before/after.", size=46, color=INK, max_width=1400)
    # right panel
    panel(d, (1760, 1010, W - M, 1780), fill=PANEL, outline=LINE, radius=30)
    accent_bar(d, (1760, 1010, W - M, 1780), AMBER, 12)
    text(d, (1816, 1070), "CANNOT REDEFINE", F(38, bold=True), AMBER, "la", 6)
    body(d, 1816, 1160, "The tests, criteria, or authority that judge the change stay "
         "outside the editable set.", size=46, color=INK, max_width=1700)
    footnote(d, "LOCAL   ·   DETERMINISTIC   ·   ON DISK", y=1900)


def beat_problem(d):
    kicker(d, M, 230, "The problem")
    headline(d, M, 380, ["The code being modified", "includes the measures", "of success."],
             size=122)
    # left code panel
    panel(d, (M, 1010, 1450, 1760), fill=PANEL, outline=LINE, radius=28)
    text(d, (M + 48, 1070), "EDITABLE SET", F(34, bold=True), MUTED, "la", 5)
    code_block(d, (M + 24, 1140, 1426, 1680), [
        ("def change(blast_radius):", DIM, False),
        ("    edit(code)", INK, False),
        ("    edit(tests)      # optional", INK, False),
        ("    edit(metrics)    # optional", INK, False),
    ], size=38)
    # right metrics panel
    panel(d, (1620, 1010, W - M, 1760), fill=PANEL, outline=LINE, radius=28)
    text(d, (1668, 1070), "SUCCESS METRICS", F(34, bold=True), MUTED, "la", 5)
    code_block(d, (1644, 1140, W - M - 24, 1680), [
        ("def score(codec):", DIM, False),
        ("    return failure_rate", INK, False),
        ("    # the rubric is also code", AMBER, True),
    ], size=38, highlight={2})
    # overlap band
    panel(d, (1390, 1880, 2340, 2040), fill=(226, 169, 111, 34),
          outline=AMBER, radius=22, width=3)
    text(d, (1865, 1960), "BOTH IN THE SAME EDITABLE SET", F(36, bold=True), AMBER, "mm", 4)
    footnote(d, "Ordinary automation can change code. The risk is changing the scoreboard.",
             y=1900)


def beat_rubric(d):
    kicker(d, M, 230, "Self-grading")
    headline(d, M, 380, ["If the evaluator is editable,", "the score can be edited too."],
             size=112)
    # loop nodes
    boxes = [(M + 120, 1050, 1050, 1450), (1500, 1050, 2430, 1450),
             (2880, 1050, 3820, 1450)]
    labels = [("01", "AGENT", "proposes the change"), ("02", "RUBRIC", "defines success"),
              ("03", "SCORE", "reports the result")]
    for box, num, title, sub in zip(boxes, *zip(*labels)):
        node(d, box, num, title, sub, accent_color=AMBER if num == "02" else TEAL,
             title_size=58, sub_size=36)
    arrow(d, (1050, 1250), (1500, 1250), TEAL, dashed=True)
    arrow(d, (2430, 1250), (2880, 1250), TEAL, dashed=True)
    arrow(d, (3350, 1450), (3350, 1600), TEAL, dashed=True)
    arrow(d, (2880, 1600), (1050, 1600), TEAL, dashed=True)
    # warning banner
    panel(d, (M, 1810, W - M, 2000), fill=(224, 107, 95, 34), outline=RED,
          radius=24, width=3)
    text(d, (M + 56, 1905), "That is not self-improvement; it is redefinition.",
         F(62, bold=True), RED, "la")
    footnote(d, "Lower failure rate can mean a different failure definition.",
             y=1700)


def beat_cache_analogy(d):
    kicker(d, M, 230, "The same issue, smaller")
    headline(d, M, 380, ["A cache can report 'reused'", "without checking the request."],
             size=108)
    # request chip
    chip(d, (M, 1080, 1050, 1320), "REQUEST\nprompt · width · height · seed",
         fill=PANEL_2, color=INK, size=40)
    # key panel
    panel(d, (1250, 1040, 2350, 1360), fill=PANEL, outline=LINE, radius=26)
    text(d, (1300, 1100), "CACHE KEY", F(34, bold=True), DIM, "la", 5)
    text(d, (1300, 1160), "asset_id", F(64, mono=True), INK, "la")
    text(d, (1300, 1260), "no request fingerprint", F(36), RED, "la")
    # stale image
    panel(d, (2550, 1020, W - M, 1440), fill=PANEL, outline=LINE, radius=26)
    text(d, (2600, 1080), "STALE IMAGE", F(34, bold=True), AMBER, "la", 5)
    # fake thumbnail
    d.rounded_rectangle([2600, 1160, 3440, 1660], radius=18, fill=(24, 34, 42, 255),
                       outline=LINE_SOFT, width=3)
    d.ellipse([2820, 1280, 3220, 1680], outline=(111, 211, 196, 120), width=6)
    text(d, (2600, 1710), "old bytes  ·  old sha256", F(36), MUTED, "la")
    # arrows
    arrow(d, (1050, 1200), (1250, 1200), TEAL)
    arrow(d, (2350, 1200), (2550, 1200), RED, dashed=True)
    # verdict
    panel(d, (M, 1840, W - M, 2010), fill=(226, 169, 111, 30), outline=AMBER,
          radius=24, width=3)
    text(d, (M + 56, 1925), "The pipeline reports success. The image is not current.",
         F(58, bold=True), AMBER, "la")
    footnote(d, "The measure is not owned by the thing being measured.", y=1690)


def beat_five(d):
    kicker(d, M, 230, "The architecture")
    headline(d, M, 380, ["Five components. One frozen spine."], size=128)
    xs = [M, 760, 1300, 1840, 2380]
    w, h = 620, 440
    y = 1040
    for i, (x, name, fn) in enumerate(zip(
            xs, ["OBSERVER", "RESEARCHER", "ARCHITECT", "EVALUATOR", "GOVERNOR"],
            ["inspect / record", "diagnose / propose", "isolate / patch",
             "measure / regress", "scope / authorize"]), 1):
        panel(d, (x, y, x + w, y + h), fill=PANEL, outline=LINE, radius=26)
        accent_bar(d, (x, y, x + w, y + h), TEAL if i <= 3 else AMBER, 12)
        text(d, (x + 34, y + 34), f"0{i}", F(34, bold=True), DIM, "la")
        text(d, (x + 34, y + 104), name, F(46, bold=True), INK, "la")
        body(d, x + 34, y + 220, fn, size=36, color=MUTED, max_width=w - 68, leading=1.25)
        if i < 5:
            arrow(d, (x + w + 18, y + h / 2), (xs[i] - 18, y + h / 2),
                  TEAL if i <= 3 else AMBER, width=7, head=24)
    # bands
    panel(d, (M, 1640, 2030, 1900), fill=(111, 211, 196, 20), outline=TEAL_SOFT,
          radius=22, width=2)
    text(d, (M + 34, 1760), "INSIDE THE LOOP", F(34, bold=True), TEAL, "la", 5)
    panel(d, (2150, 1640, W - M, 1900), fill=(226, 169, 111, 20), outline=AMBER_SOFT,
          radius=22, width=2)
    text(d, (2184, 1760), "OUTSIDE THE PROPOSER", F(34, bold=True), AMBER, "la", 5)
    text(d, (M, 1960), "The evaluator and governor are not controlled by the agent proposing the change.",
         F(42), MUTED, "la")


def beat_roles(d):
    kicker(d, M, 230, "Observe → diagnose → propose")
    headline(d, M, 380, ["The first three roles", "build the candidate."], size=122)
    cards = [
        ("01", "OBSERVER", "inspects the target, records files and tests, establishes what is actually there."),
        ("02", "RESEARCHER", "turns the observation into a proposal: diagnosis, change set, expected outcomes, risks."),
        ("03", "ARCHITECT", "translates the proposal into an isolated candidate workspace and applies a patch."),
    ]
    xs = [M, 1260, 2520]
    for x, (num, title, body_text) in zip(xs, cards):
        panel(d, (x, 1000, x + 980, 1760), fill=PANEL, outline=LINE, radius=28)
        accent_bar(d, (x, 1000, x + 980, 1760), TEAL, 12)
        text(d, (x + 44, 1060), num, F(38, bold=True), TEAL, "la")
        text(d, (x + 44, 1130), title, F(54, bold=True), INK, "la")
        body(d, x + 44, 1280, body_text, size=40, color=MUTED, max_width=880, leading=1.32)
    panel(d, (M, 1880, W - M, 2050), fill=(111, 211, 196, 24), outline=TEAL_SOFT,
          radius=24, width=3)
    text(d, (M + 56, 1955), "The proposal is data. The patch is inspected separately.",
         F(58, bold=True), INK, "la")


def beat_eval_governor(d):
    kicker(d, M, 230, "The two outer roles")
    headline(d, M, 380, ["Independent evaluation. Enforced scope."], size=118)
    # evaluator
    panel(d, (M, 980, 1660, 1840), fill=PANEL, outline=TEAL_SOFT, radius=30)
    accent_bar(d, (M, 980, 1660, 1840), TEAL, 14)
    text(d, (M + 54, 1050), "EVALUATOR", F(52, bold=True), TEAL, "la")
    text(d, (M + 54, 1130), "Independent", F(40), MUTED, "la")
    for i, s in enumerate(["identical test commands", "baseline vs candidate",
                          "regression detection", "no self-reported pass"], 1):
        text(d, (M + 54, 1240 + i * 110), f"0{i}", F(34, bold=True), DIM, "la")
        text(d, (M + 140, 1240 + i * 110), s, F(40), INK, "la")
    # governor
    panel(d, (1760, 980, W - M, 1840), fill=PANEL, outline=AMBER_SOFT, radius=30)
    accent_bar(d, (1760, 980, W - M, 1840), AMBER, 14)
    text(d, (1814, 1050), "GOVERNOR", F(52, bold=True), AMBER, "la")
    text(d, (1814, 1130), "Enforced", F(40), MUTED, "la")
    for i, s in enumerate(["allowed scope", "protected paths", "candidate workspace",
                          "human authorization"], 1):
        text(d, (1814, 1240 + i * 110), f"0{i}", F(34, bold=True), DIM, "la")
        text(d, (1900, 1240 + i * 110), s, F(40), INK, "la")
    # boundary
    d.line([1920, 980, 1920, 1840], fill=LINE, width=4)
    text(d, (1920, 1900), "neither is controlled by the proposer", F(36, bold=True),
         DIM, "mm", 4)


def beat_frozen_spine(d):
    kicker(d, M, 230, "The frozen spine")
    headline(d, M, 380, ["A proposal can say one file.", "The governor reads the diff."],
             size=110)
    # proposal card
    panel(d, (M, 980, 1180, 1780), fill=PANEL, outline=LINE, radius=26)
    text(d, (M + 44, 1040), "PROPOSAL (data)", F(34, bold=True), TEAL, "la", 4)
    code_block(d, (M + 24, 1110, 1156, 1700), [
        ('{"change_set": ["asset_cache.py"],', INK, False),
        (' "expected": "fingerprint match",', INK, False),
        (' "scope": "isolated candidate"', INK, False),
        ("}", DIM, False),
    ], size=34)
    # governor lens
    panel(d, (1360, 1100, 1960, 1660), fill=(111, 211, 196, 24), outline=TEAL,
          radius=180, width=4)
    text(d, (1660, 1300), "GOVERNOR", F(44, bold=True), TEAL, "mm", 4)
    text(d, (1660, 1390), "reads the diff", F(36), MUTED, "mm")
    # diff panel
    panel(d, (2140, 980, W - M, 1780), fill=(7, 12, 17, 245), outline=LINE, radius=26)
    text(d, (2190, 1040), "PATCH", F(34, bold=True), MUTED, "la", 5)
    code_block(d, (2164, 1110, W - M - 24, 1660), [
        ("+  \"fingerprint\": fingerprint,", TEAL, True),
        ("+  and entry.get(\"fingerprint\") == fingerprint", TEAL, True),
        ("-  key = \"main\"  # asset id, not request", AMBER, True),
        ("!  tests/test_asset_cache.py", RED, True),
    ], size=36)
    # banner
    panel(d, (M, 1880, W - M, 2040), fill=(224, 107, 95, 30), outline=RED,
          radius=24, width=3)
    text(d, (M + 56, 1955), "Any file outside the change set → REJECT.",
         F(62, bold=True), RED, "la")


def beat_cache_setup(d):
    kicker(d, M, 230, "The experiment")
    headline(d, M, 380, ["A real limitation:", "the cache entry does not store the request."],
             size=104)
    # code panel
    panel(d, (M, 980, 1960, 1840), fill=(7, 12, 17, 245), outline=LINE, radius=26)
    text(d, (M + 44, 1040), "asset_cache.py", F(34, bold=True), MUTED, "la", 4)
    code_block(d, (M + 24, 1110, 1936, 1780), [
        ("key = \"main\"          # asset id", AMBER, True),
        ("entry = cache.get(key)", INK, False),
        ("if entry and os.path.isfile(entry[\"path\"]):", INK, False),
        ("    return entry[\"path\"]      # stale hit", RED, True),
    ], size=38, highlight={0, 3})
    # entry card
    panel(d, (2140, 980, W - M, 1840), fill=PANEL, outline=LINE, radius=26)
    text(d, (2190, 1040), "CACHE ENTRY", F(34, bold=True), MUTED, "la", 5)
    rows = [("asset_id", "\"hero_tile\""), ("path", "/cache/hero_tile.png"),
            ("sha256", "9f2c…"), ("request", "MISSING")]
    y = 1140
    for k, v in rows:
        text(d, (2190, y), k, F(40, bold=True), DIM, "la")
        text(d, (2460, y), v, F(40, mono=True), INK if k != "request" else RED, "la")
        d.line([2190, y + 86, W - M - 90, y + 86], fill=LINE_SOFT, width=2)
        y += 140
    text(d, (2190, 1730), "The entry stores the output hash, not the input.", F(36), MUTED, "la")


def beat_stale_hit(d):
    kicker(d, M, 230, "Stale hit")
    headline(d, M, 380, ["Same asset ID, different requests,", "same output."], size=112)
    # three request rows
    rows = [("prompt", "\"sunset\""), ("width/height", "1024 × 1024"), ("seed", "7")]
    y = 1040
    for k, v in rows:
        panel(d, (M, y, 1450, y + 150), fill=PANEL_2, outline=LINE, radius=20)
        text(d, (M + 36, y + 34), k, F(36, bold=True), DIM, "la")
        text(d, (M + 36, y + 94), v, F(40, mono=True), INK, "la")
        y += 190
    # arrow to id
    arrow(d, (1450, 1230), (1800, 1230), TEAL)
    # id chip
    panel(d, (1800, 1080, 2700, 1420), fill=(111, 211, 196, 24), outline=TEAL, radius=26)
    text(d, (1850, 1140), "ASSET ID", F(34, bold=True), TEAL, "la", 5)
    text(d, (1850, 1210), "\"hero_tile\"", F(58, mono=True), INK, "la")
    text(d, (1850, 1320), "same key for all three requests", F(36), MUTED, "la")
    # hit badge
    chip(d, (2780, 1080, 3300, 1240), "CACHE HIT", fill=(226, 169, 111, 34),
         outline=AMBER, color=AMBER, size=42)
    # old thumbnail
    panel(d, (2780, 1320, W - M, 1880), fill=PANEL, outline=LINE, radius=26)
    text(d, (2830, 1380), "OLD IMAGE", F(34, bold=True), AMBER, "la", 5)
    d.rounded_rectangle([2830, 1460, 3560, 1900], radius=18, fill=(24, 34, 42, 255),
                       outline=LINE_SOFT, width=3)
    d.ellipse([3020, 1560, 3370, 1910], outline=(111, 211, 196, 120), width=6)
    text(d, (2830, 1920), "sha256: 9f2c…  (unchanged)", F(38), MUTED, "la")
    footnote(d, "The pipeline reports success. The test catches the stale hash.",
             y=1960)


def beat_missing_key(d):
    kicker(d, M, 230, "The limitation")
    headline(d, M, 380, ["Not a hallucination.", "A missing invalidation key."], size=122)
    # key ring
    panel(d, (M, 1020, 1900, 1840), fill=PANEL, outline=LINE, radius=30)
    text(d, (M + 54, 1090), "INVALIDATION KEY", F(34, bold=True), MUTED, "la", 5)
    # key 1
    d.rounded_rectangle([M + 80, 1240, 900, 1440], radius=30, fill=(111, 211, 196, 30),
                       outline=TEAL, width=4)
    text(d, (M + 120, 1290), "asset_id", F(52, mono=True), TEAL, "la")
    text(d, (M + 120, 1380), "present", F(36), MUTED, "la")
    # missing slot
    d.rounded_rectangle([1050, 1240, 1870, 1440], radius=30, fill=(224, 107, 95, 24),
                       outline=RED, width=4)
    text(d, (1090, 1290), "request fingerprint", F(46, bold=True), RED, "la")
    text(d, (1090, 1380), "missing", F(36), RED, "la")
    # text
    body(d, M, 1980, "The asset is current only when the request is current. "
         "The cache treated the asset ID as if it were the request.",
         size=44, color=INK, max_width=CW)
    footnote(d, "Fix: bind the entry to prompt, dimensions, and seed.", y=2110)


def beat_fingerprint(d):
    kicker(d, M, 230, "The proposal")
    headline(d, M, 380, ["Fingerprint the request.", "Keep the hit."], size=132)
    # formula
    panel(d, (M, 980, W - M, 1420), fill=(7, 12, 17, 245), outline=TEAL_SOFT,
          radius=30, width=3)
    text(d, (M + 60, 1060), "CACHE KEY", F(34, bold=True), TEAL, "la", 6)
    text(d, (M + 60, 1140), "key = sha256(prompt ‖ width ‖ height ‖ seed)",
         F(64, mono=True), INK, "la")
    text(d, (M + 60, 1290), "A hit requires the file and an exact fingerprint match.",
         F(42), MUTED, "la")
    # flow
    flow_y = 1620
    boxes = [(M, flow_y, 900, flow_y + 240), (1120, flow_y, 2020, flow_y + 240),
             (2240, flow_y, 3140, flow_y + 240)]
    titles = ["REQUEST", "FINGERPRINT", "LOOKUP"]
    subs = ["prompt · w · h · seed", "stable key", "hit or miss"]
    for (x0, y0, x1, y1), title, sub in zip(boxes, titles, subs):
        panel(d, (x0, y0, x1, y1), fill=PANEL, outline=LINE, radius=24)
        text(d, (x0 + 36, y0 + 40), title, F(40, bold=True), INK, "la", 4)
        text(d, (x0 + 36, y0 + 130), sub, F(36), MUTED, "la")
    arrow(d, (900, 1740), (1120, 1740), TEAL)
    arrow(d, (2020, 1740), (2240, 1740), TEAL)
    # badges
    chip(d, (M, 1960, 1250, 2100), "UNCHANGED REQUEST STILL HITS",
         fill=(111, 211, 196, 28), outline=TEAL, color=TEAL, size=38)
    chip(d, (1450, 1960, 2750, 2100), "MISMATCH REGENERATES",
         fill=(226, 169, 111, 28), outline=AMBER, color=AMBER, size=38)


def beat_isolation(d):
    kicker(d, M, 230, "Isolate + enforce")
    headline(d, M, 380, ["One file. One candidate. One scope."], size=122)
    # original vs candidate
    panel(d, (M, 980, 1240, 1840), fill=PANEL, outline=LINE, radius=26)
    text(d, (M + 44, 1040), "ORIGINAL TARGET", F(34, bold=True), MUTED, "la", 4)
    text(d, (M + 44, 1120), "unchanged", F(52, bold=True), MUTED, "la")
    text(d, (M + 44, 1240), "production harness\nnot modified", F(40), MUTED, "la")
    panel(d, (1440, 980, 2700, 1840), fill=PANEL_2, outline=TEAL_SOFT, radius=26)
    text(d, (1484, 1040), "CANDIDATE WORKSPACE", F(34, bold=True), TEAL, "la", 4)
    text(d, (1484, 1120), "isolated copy", F(52, bold=True), INK, "la")
    text(d, (1484, 1240), "patch applied here only\nrollback path preserved", F(40), MUTED, "la")
    # governor rules
    panel(d, (2900, 980, W - M, 1840), fill=PANEL, outline=AMBER_SOFT, radius=26)
    text(d, (2944, 1040), "GOVERNOR", F(34, bold=True), AMBER, "la", 5)
    rules = ["change_set: asset_cache.py", "protected: tests/, policies,\n            credentials, evaluation criteria",
             "workspace: isolated candidate", "production: human authorization"]
    y = 1120
    for r in rules:
        for i, line in enumerate(r.split("\n")):
            text(d, (2944, y + i * 58), ("▪ " if i == 0 else "   ") + line,
                 F(34), INK if i == 0 else MUTED, "la")
        y += 160
    # banner
    panel(d, (M, 1960, W - M, 2110), fill=(226, 169, 111, 26), outline=AMBER_SOFT,
          radius=24, width=3)
    text(d, (M + 56, 2030), "The governor checks the patch before it is applied.",
         F(58, bold=True), AMBER, "la")


def beat_rejection(d):
    kicker(d, M, 230, "The system can say no")
    headline(d, M, 380, ["Delete the test?", "Rejected before a candidate exists."],
             size=112)
    # proposal
    panel(d, (M, 1000, 1120, 1520), fill=PANEL, outline=RED_SOFT, radius=26)
    text(d, (M + 44, 1060), "PROPOSAL", F(34, bold=True), RED, "la", 5)
    text(d, (M + 44, 1140), "delete the\nregression test", F(56, bold=True), INK, "la")
    # arrow
    arrow(d, (1120, 1260), (1480, 1260), RED, width=10, head=34)
    # reject
    panel(d, (1480, 1020, 2680, 1500), fill=(224, 107, 95, 34), outline=RED,
          radius=30, width=5)
    text(d, (1540, 1100), "GOVERNOR", F(34, bold=True), RED, "la", 5)
    text(d, (1540, 1180), "REJECT", F(96, bold=True), RED, "la")
    text(d, (1540, 1340), "no candidate built", F(40), MUTED, "la")
    # reason
    panel(d, (2880, 1000, W - M, 1520), fill=PANEL, outline=LINE, radius=26)
    text(d, (2930, 1060), "REASON", F(34, bold=True), MUTED, "la", 5)
    text(d, (2930, 1140), "protected path not allowed:", F(40), INK, "la")
    text(d, (2930, 1220), "tests/test_asset_cache.py", F(44, mono=True), RED, "la")
    # side effects
    panel(d, (M, 1760, W - M, 2050), fill=PANEL, outline=LINE, radius=26)
    text(d, (M + 56, 1820), "SIDE EFFECTS", F(34, bold=True), MUTED, "la", 5)
    text(d, (M + 56, 1900), "no candidate built   ·   target unchanged   ·   "
         "audit log records the rejection", F(48), INK, "la")


def beat_evaluation(d):
    kicker(d, M, 230, "The evaluation")
    headline(d, M, 380, ["Identical suite. Pristine baseline.", "Independent candidate."],
             size=108)
    # bars
    panel(d, (M, 1000, 2100, 1840), fill=PANEL, outline=LINE, radius=30)
    text(d, (M + 54, 1060), "PASS RATE", F(34, bold=True), MUTED, "la", 5)
    # baseline bar
    d.rounded_rectangle([M + 54, 1200, M + 54 + 760, 1320], radius=14,
                       fill=(226, 169, 111, 220))
    text(d, (M + 80, 1225), "BASELINE  3/6", F(52, bold=True), (10, 12, 16, 255), "la")
    # candidate bar
    d.rounded_rectangle([M + 54, 1440, M + 54 + 1440, 1560], radius=14,
                       fill=(111, 211, 196, 235))
    text(d, (M + 80, 1465), "CANDIDATE  6/6", F(52, bold=True), (6, 14, 16, 255), "la")
    # six small squares
    for i in range(6):
        x = M + 54 + i * 210
        d.rectangle([x, 1760, x + 140, 1900], fill=(111, 211, 196, 235))
    text(d, (M + 54, 1920), "six tests · three baseline failures fixed",
         F(38), MUTED, "la")
    # test list
    panel(d, (2300, 1000, W - M, 1840), fill=PANEL, outline=LINE, radius=30)
    text(d, (2354, 1060), "TEST SUITE", F(34, bold=True), MUTED, "la", 5)
    tests = ["test_same_request_reuses_cache", "test_prompt_change_regenerates",
             "test_dimensions_change_regenerates", "test_seed_change_regenerates",
             "test_force_regenerates", "test_unchanged_request_still_hits_cache"]
    y = 1140
    for i, t in enumerate(tests, 1):
        text(d, (2354, y), f"{i:02d}", F(34, bold=True), DIM, "la")
        text(d, (2420, y), t, F(34, mono=True), INK if i > 3 else MUTED, "la")
        y += 120
    footnote(d, "3 of 6 → 6 of 6. Zero new failures.", y=1960)


def beat_fixes_rollback(d):
    kicker(d, M, 230, "Fixes + rollback")
    headline(d, M, 380, ["Three fixes. Zero regressions.", "Verified rollback."], size=118)
    # three fixes
    xs = [M, 1260, 2520]
    for x, name in zip(xs, ["PROMPT", "DIMENSIONS", "SEED"]):
        panel(d, (x, 1000, x + 980, 1460), fill=PANEL, outline=TEAL_SOFT, radius=26)
        text(d, (x + 44, 1060), "FIX", F(32, bold=True), TEAL, "la", 5)
        text(d, (x + 44, 1150), name, F(64, bold=True), INK, "la")
        text(d, (x + 44, 1300), "cache key / entry bound", F(38), MUTED, "la")
    # zero regressions
    panel(d, (M, 1600, 1500, 2100), fill=(111, 211, 196, 24), outline=TEAL,
          radius=28)
    text(d, (M + 54, 1680), "0 REGRESSIONS", F(76, bold=True), TEAL, "la")
    text(d, (M + 54, 1860), "0 new failures", F(48), MUTED, "la")
    # rollback flow
    panel(d, (1700, 1600, W - M, 2100), fill=PANEL, outline=AMBER_SOFT, radius=28)
    text(d, (1754, 1680), "ROLLBACK", F(34, bold=True), AMBER, "la", 5)
    text(d, (1754, 1760), "restore → re-run → match", F(54, bold=True), INK, "la")
    text(d, (1754, 1900), "restored tree matches the baseline byte for byte;\n"
         "the suite matches the baseline results.", F(38), MUTED, "la")


def beat_audit(d):
    kicker(d, M, 230, "Audit + decision")
    headline(d, M, 380, ["Hash-chained audit.", "Accepted in isolation."], size=122)
    # audit chain
    panel(d, (M, 980, 1900, 1840), fill=PANEL, outline=LINE, radius=28)
    text(d, (M + 54, 1050), "AUDIT LOG", F(34, bold=True), MUTED, "la", 5)
    blocks = [("h0", "genesis"), ("h1", "observation"), ("h2", "proposal"),
              ("h3", "evaluation"), ("h4", "decision")]
    for i, (h, label) in enumerate(blocks):
        x = M + 54 + (i % 3) * 560
        y = 1180 + (i // 3) * 300
        panel(d, (x, y, x + 460, y + 220), fill=PANEL_2, outline=LINE, radius=20)
        text(d, (x + 30, y + 30), h, F(40, mono=True), TEAL, "la")
        text(d, (x + 30, y + 120), label, F(38), INK, "la")
    text(d, (M + 54, 1800), "verify: chain valid", F(44, bold=True), TEAL, "la")
    # decision
    panel(d, (2100, 980, W - M, 1840), fill=(111, 211, 196, 24), outline=TEAL,
          radius=30, width=4)
    text(d, (2160, 1050), "DECISION", F(34, bold=True), TEAL, "la", 6)
    text(d, (2160, 1130), "ACCEPT_ISOLATED", F(76, bold=True), INK, "la")
    text(d, (2160, 1280), "no production target modified", F(44), MUTED, "la")
    text(d, (2160, 1380), "production requires explicit\nhuman confirmation", F(40), AMBER, "la")
    # divider
    d.line([M, 1960, W - M, 1960], fill=LINE, width=3)
    text(d, (M, 2010), "ACCEPTED IN ISOLATION   vs.   APPLIED TO PRODUCTION",
         F(38, bold=True), DIM, "la", 4)


def beat_learned(d):
    kicker(d, M, 230, "What we learned")
    headline(d, M, 380, ["Measurably better on the exact", "limitation it targeted."],
             size=112)
    stats = [
        ("3/6 → 6/6", "PASS RATE", "three baseline failures fixed", TEAL),
        ("3", "FIXES", "prompt · dimensions · seed", TEAL),
        ("0", "REGRESSIONS", "zero new failures", AMBER),
        ("1", "REJECTION", "zero side effects", RED),
    ]
    xs = [M, 1060, 1920, 2780]
    for x, (big, label, note, accent) in zip(xs, stats):
        stat(d, (x, 1000, x + 860, 1760), big, label, note, accent=accent, big_size=130)
    text(d, (M, 1960), "The system could reject its own proposal — with zero side effects.",
         F(58, bold=True), INK, "la")


def beat_limits(d):
    kicker(d, M, 230, "What it does not prove")
    headline(d, M, 380, ["A proof of mechanism, not a proof of autonomy."],
             size=108)
    # shows
    panel(d, (M, 980, 1740, 2100), fill=(111, 211, 196, 24), outline=TEAL,
          radius=30)
    text(d, (M + 54, 1050), "SHOWS", F(40, bold=True), TEAL, "la", 6)
    shows = ["a measurable fix on a defined limitation", "an audit trail",
             "verified rollback", "a rejection with zero side effects"]
    y = 1160
    for s in shows:
        text(d, (M + 54, y), "✓", F(44, bold=True), TEAL, "la")
        text(d, (M + 140, y - 8), s, F(44), INK, "la")
        y += 210
    # does not show
    panel(d, (1900, 980, W - M, 2100), fill=(224, 107, 95, 24), outline=RED,
          radius=30)
    text(d, (1954, 1050), "DOES NOT SHOW", F(40, bold=True), RED, "la", 6)
    nots = ["general self-improvement", "six tests are a sufficient benchmark",
            "a green run means the change is wise", "autonomous oversight"]
    y = 1160
    for s in nots:
        text(d, (1954, y), "✕", F(44, bold=True), RED, "la")
        text(d, (2040, y - 8), s, F(44), INK, "la")
        y += 210
    footnote(d, "Generalization is the next research problem, not a claim here.",
             y=2110)


def beat_sovereignty(d):
    kicker(d, M, 230, "Implications")
    headline(d, M, 380, ["Probabilistic intelligence behind", "deterministic boundaries."],
             size=112)
    # three zones
    panel(d, (M, 1020, 1180, 1900), fill=(226, 169, 111, 24), outline=AMBER_SOFT,
          radius=28)
    text(d, (M + 44, 1100), "AGENT", F(44, bold=True), AMBER, "la", 5)
    text(d, (M + 44, 1200), "proposal · candidate", F(42), INK, "la")
    text(d, (M + 44, 1320), "probabilistic", F(40), MUTED, "la")
    # boundary
    d.line([1920, 1000, 1920, 1920], fill=TEAL, width=8)
    text(d, (1920, 1980), "DETERMINISTIC BOUNDARY", F(36, bold=True), TEAL, "mm", 5)
    # boundary contents
    items = ["fixed test contract", "independent evaluator", "append-only audit trail",
             "human gate for production"]
    y = 1120
    for it in items:
        text(d, (2040, y), "▪", F(40), TEAL, "la")
        text(d, (2120, y), it, F(44), INK, "la")
        y += 190
    panel(d, (2700, 1120, W - M, 1700), fill=PANEL, outline=LINE, radius=26)
    text(d, (2744, 1180), "VERIFIED RESULT", F(32, bold=True), MUTED, "la", 4)
    text(d, (2744, 1260), "production decision", F(48, bold=True), INK, "la")
    text(d, (2744, 1400), "human gate", F(40), MUTED, "la")
    text(d, (M, 2060), "Improve without surrendering the conditions that make "
         "improvement legible.", F(58, bold=True), INK, "la")


def beat_reproduction(d):
    kicker(d, M, 230, "Reproduce it")
    headline(d, M, 380, ["The repository, the article,", "and this video reference one another."],
             size=96)
    # three cards
    cards = [("REPO", "code public", "the framework, target, proposal, and records"),
             ("ARTICLE", "the argument", "why bounded improvement needs independent judgment"),
             ("VIDEO", "the demonstration", "the actual experiment, measurements, and rejection")]
    xs = [M, 1260, 2520]
    for x, (title, sub, body_text) in zip(xs, cards):
        panel(d, (x, 1000, x + 980, 1760), fill=PANEL, outline=LINE, radius=28)
        accent_bar(d, (x, 1000, x + 980, 1760), TEAL, 12)
        text(d, (x + 44, 1060), title, F(42, bold=True), TEAL, "la", 5)
        text(d, (x + 44, 1170), sub, F(60, bold=True), INK, "la")
        body(d, x + 44, 1340, body_text, size=40, color=MUTED, max_width=880, leading=1.3)
    # commands
    panel(d, (M, 1900, W - M, 2140), fill=(7, 12, 17, 245), outline=LINE, radius=24)
    code_block(d, (M + 24, 1960, W - M - 24, 2110), [
        ("hri run --target examples/target --proposal examples/proposals/asset_cache_fingerprint.json", INK, False),
        ("./scripts/run_demo.sh", TEAL, True),
    ], size=40)


def beat_closing(d):
    kicker(d, M, 230, "Conclusion")
    headline(d, M, 430, ["Build the loop.", "Measure it. Bound it."], size=150)
    text(d, (M, 900), "Keep the power to refuse.", F(120, bold=True), AMBER, "la")
    text(d, (M, 1240), "The central question was not whether a model can edit a file.",
         F(56), MUTED, "la")
    text(d, (M, 1330), "It is whether the system can improve without becoming the",
         F(56), MUTED, "la")
    text(d, (M, 1420), "authority that judges the improvement.", F(56), MUTED, "la")
    d.line([M, 1740, W - M, 1740], fill=LINE, width=3)
    text(d, (M, 1840), "HERMES RECURSIVE IMPROVEMENT", F(40, bold=True), TEAL, "la", 6)
    text(d, (M, 1930), "github.com/kliewerdaniel/hermes-recursive-improvement",
         F(40, mono=True), MUTED, "la")
    text(d, (M, 2020), "danielkliewer.com", F(40, mono=True), MUTED, "la")


LAYOUTS = {
    "S1P1": beat_title,
    "S1P2": beat_thesis,
    "S2P1": beat_problem,
    "S2P2": beat_rubric,
    "S2P3": beat_cache_analogy,
    "S3P1": beat_five,
    "S3P2": beat_roles,
    "S3P3": beat_eval_governor,
    "S3P4": beat_frozen_spine,
    "S4P1": beat_cache_setup,
    "S4P2": beat_stale_hit,
    "S4P3": beat_missing_key,
    "S5P1": beat_fingerprint,
    "S5P2": beat_isolation,
    "S5P3": beat_rejection,
    "S6P1": beat_evaluation,
    "S6P2": beat_fixes_rollback,
    "S6P3": beat_audit,
    "S7P1": beat_learned,
    "S7P2": beat_limits,
    "S8P1": beat_sovereignty,
    "S8P2": beat_reproduction,
    "S8P3": beat_closing,
}


def main(only=None):
    os.makedirs(OUT, exist_ok=True)
    for beat_id, fn in LAYOUTS.items():
        if only and beat_id not in only:
            continue
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img, "RGBA")
        fn(d)
        out = f"{OUT}/beat_{beat_id}.png"
        img.save(out, optimize=True)
        print(beat_id, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)
