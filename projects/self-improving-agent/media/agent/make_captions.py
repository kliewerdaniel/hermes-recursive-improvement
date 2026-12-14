#!/usr/bin/env python3
"""Build burned-in captions from the sentence-level narration timeline: SRT + 4K ASS."""
import json, textwrap

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/projects/self-improving-agent/media/agent"
n = json.load(open(f"{ROOT}/narration.json"))
sentences = n["sentences"]


def fmt_srt(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_ass(t):
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def wrap(text, width=72, max_lines=3):
    words = text.split()
    lines, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        if len(trial) <= width:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    while len(lines) > max_lines and width > 40:
        width -= 8
        lines = wrap(text, width, max_lines)
    return lines[:max_lines]


srt, ass = [], ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 3840",
                "PlayResY: 2160", "WrapStyle: 2", "", "[V4+ Styles]",
                "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
                "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
                "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
                "Alignment, MarginL, MarginR, MarginV, Encoding",
                "Style: Default,HelveticaNeue,72,&H00FFFFFF,&H000000FF,&H00000000,"
                "&H96000000,0,0,0,0,100,100,0,0,3,4,2,2,80,80,120,1", "", "[Events]",
                "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
                "Effect, Text"]

for i, s in enumerate(sentences, 1):
    start, dur = float(s["start"]), float(s["duration"])
    end = start + dur
    text = " ".join(str(s["text"]).split())
    lines = wrap(text, 72, 3)
    srt.append(f"{i}\n{fmt_srt(start)} --> {fmt_srt(end)}\n" + "\n".join(lines) + "\n")
    ass.append(f"Dialogue: 0,{fmt_ass(start)},{fmt_ass(end)},Default,,0,0,0,,"
               + "\\N".join(lines))

open(f"{ROOT}/captions.srt", "w").write("\n".join(srt))
open(f"{ROOT}/captions.ass", "w").write("\n".join(ass) + "\n")
print(f"captions: {len(sentences)} sentences, {ROOT}/captions.srt, {ROOT}/captions.ass")
