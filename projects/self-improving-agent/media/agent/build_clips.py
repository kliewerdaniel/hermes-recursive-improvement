#!/usr/bin/env python3
"""Build one 4K/30 EffectCraft comp per narration beat and render it.

Each comp: atmospheric 4K plate (slow push-in) + transparent graphic overlay
(slow settle, fade-in). Output: clips/beat_<ID>.mp4, H.264, 3840x2160, 30 fps.
"""
import json, os, subprocess, sys

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/projects/self-improving-agent/media/agent"
BUILD = f"{ROOT}/build"
CLIPS = f"{ROOT}/clips"
EC = "/Users/danielkliewer/Projects/effectcraft/target/release/effectcraft-cli"
W, H, FPS = 3840, 2160, 30
BITRATE = 25000

BG = {
    "S1": "scene_01_title.jpg",
    "S2": "scene_02_problem.jpg",
    "S3": "scene_03_architecture.jpg",
    "S4": "scene_04_experiment.jpg",
    "S5": "scene_05_proposal.jpg",
    "S6": "scene_06_evaluation.jpg",
    "S7": "scene_07_result.jpg",
    "S8": "scene_08_implications.jpg",
}


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def main():
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(CLIPS, exist_ok=True)
    D = json.load(open(f"{ROOT}/narration.json"))
    beats = D["beats"]
    # unique media, imported once
    bg_paths = sorted({f"{ROOT}/backgrounds/{BG[b['scene']]}" for b in beats})
    g_paths = sorted({f"{ROOT}/graphics/beat_{b['id']}.png" for b in beats})
    bg_items = {p: i for i, p in enumerate(bg_paths)}
    g_items = {p: i for i, p in enumerate(g_paths)}

    lines = ["(function () {", "  var proj = app.newProject();",
             f"  var W = {W}, H = {H}, FPS = {FPS};",
             "  var items = {};",
             "  function item(path) {",
             "    if (!items[path]) items[path] = app.project.importFile(new ImportOptions(new File(path)));",
             "    return items[path];",
             "  }"]
    for b in beats:
        bid = b["id"]
        dur = float(b["duration"])
        bg = f"{ROOT}/backgrounds/{BG[b['scene']]}"
        g = f"{ROOT}/graphics/beat_{bid}.png"
        lines += [
            f"  var c_{bid} = proj.items.addComp(\"{bid}\", W, H, 1, {dur:.6f}, FPS);",
            f"  var bg_{bid} = c_{bid}.layers.add(item({json.dumps(bg)}), {dur:.6f});",
            f"  bg_{bid}.property(\"Transform\").property(\"Position\").setValue([W/2, H/2, 0]);",
            f"  bg_{bid}.property(\"Transform\").property(\"Scale\").setValueAtTime(0, [100, 100]);",
            f"  bg_{bid}.property(\"Transform\").property(\"Scale\").setValueAtTime({dur:.6f}, [102, 102]);",
            f"  var g_{bid} = c_{bid}.layers.add(item({json.dumps(g)}), {dur:.6f});",
            f"  g_{bid}.property(\"Transform\").property(\"Position\").setValue([W/2, H/2, 0]);",
            f"  g_{bid}.property(\"Transform\").property(\"Scale\").setValueAtTime(0, [104, 104]);",
            f"  g_{bid}.property(\"Transform\").property(\"Scale\").setValueAtTime({dur:.6f}, [100, 100]);",
            f"  g_{bid}.property(\"Transform\").property(\"Opacity\").setValueAtTime(0, 0);",
            f"  g_{bid}.property(\"Transform\").property(\"Opacity\").setValueAtTime(0.8, 100);",
            f"  g_{bid}.property(\"Transform\").property(\"Opacity\").setValueAtTime({dur:.6f}, 100);",
        ]
    lines += ["  proj.save(new File(%s));" % json.dumps(f"{BUILD}/film.ecproj"), '  return "ok";', "})();"]
    jsx = f"{BUILD}/build.jsx"
    open(jsx, "w").write("\n".join(lines) + "\n")
    r = subprocess.run([EC, "script", jsx, "--save-as", f"{BUILD}/film.ecproj"],
                       capture_output=True, text=True)
    print("script exit", r.returncode, (r.stdout or "").strip()[-300:], (r.stderr or "").strip()[-300:])
    if r.returncode != 0 or not os.path.exists(f"{BUILD}/film.ecproj"):
        raise SystemExit("project build failed")

    manifest = []
    for b in beats:
        bid = b["id"]
        out = f"{CLIPS}/beat_{bid}.mp4"
        if os.path.exists(out):
            try:
                d = probe_duration(out)
                if abs(d - float(b["duration"])) <= 0.20 and os.path.getsize(out) > 1_000_000:
                    print("skip", bid, round(d, 2))
                    manifest.append({"id": bid, "duration": d, "file": out,
                                     "bytes": os.path.getsize(out)})
                    continue
            except Exception:
                pass
            os.remove(out)
        r = subprocess.run([EC, "--project", f"{BUILD}/film.ecproj", "render",
                            "--comp", bid, "--out", out, "--format", "h264",
                            "--fps", str(FPS), "--resolution", "full",
                            "--bitrate", str(BITRATE)],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out):
            print("RENDER FAIL", bid, r.stderr[-500:], r.stdout[-500:])
            raise SystemExit(1)
        d = probe_duration(out)
        if abs(d - float(b["duration"])) > 0.20:
            print("DURATION MISMATCH", bid, d, b["duration"])
            raise SystemExit(1)
        print("rendered", bid, round(d, 2), round(os.path.getsize(out) / 1e6, 1), "MB", flush=True)
        manifest.append({"id": bid, "duration": d, "file": out,
                         "bytes": os.path.getsize(out)})
    json.dump({"fps": FPS, "width": W, "height": H, "clips": manifest,
               "total": round(sum(c["duration"] for c in manifest), 3)},
              open(f"{BUILD}/clips_manifest.json", "w"), indent=2)
    print("DONE", len(manifest), "clips", round(sum(c["duration"] for c in manifest), 2), "s")


if __name__ == "__main__":
    main()
