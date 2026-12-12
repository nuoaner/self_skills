#!/usr/bin/env python3
"""Run an offline, synthetic sticker export regression in a temporary directory."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


def check(condition, label):
    if not condition:
        raise RuntimeError(label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, required=True)
    font = parser.parse_args().font.resolve()
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RuntimeError("Pillow is required; no installation was attempted.") from exc
    missing = [tool for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
    check(not missing, "Missing dependency: " + ", ".join(missing))
    ImageFont.truetype(str(font), 28)
    exporter = Path(__file__).with_name("export_pack.py")
    with tempfile.TemporaryDirectory(prefix="sticker-selfcheck-") as scratch:
        root = Path(scratch)
        for i in range(3):
            image = Image.new("RGBA", (96, 96))
            draw = ImageDraw.Draw(image)
            draw.rectangle((30, 24, 60, 74), fill="navy")
            draw.rectangle((58, 52 - i * 14, 72, 61 - i * 14), fill="orange")
            image.save(root / f"pose-{i}.png")
        entries = [
            {"id": "yay", "caption": "好耶", "mode": "accent", "frames": [{"file": "pose-0.png"}]},
            {"id": "roger", "caption": "收到", "mode": "frames",
             "frames": [{"file": f"pose-{i}.png", "duration_ms": 400} for i in (0, 1, 2, 1, 0)]},
        ]
        manifest = root / "manifest.json"
        data = {"version": 2, "expected_count": 2, "stickers": entries}

        def run(*args):
            manifest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(exporter), str(manifest), "--font", str(font), *args],
                cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=60,
            )

        out = root / "pack"
        ready = run("--check-only")
        check(ready.returncode == 0 and "Input preflight passed" in ready.stdout, ready.stderr)
        check({p.name for p in root.iterdir()} == {"manifest.json", *(f"pose-{i}.png" for i in range(3))},
              "Preflight wrote unexpected files")
        result = run("--out", str(out))
        check(result.returncode == 0, result.stderr)
        check({p.name for p in out.iterdir()} == {"yay.gif", "roger.gif", "preview.mp4", "stickers.zip", "qa.json"},
              "Missing or unexpected outputs")
        qa = json.loads((out / "qa.json").read_text(encoding="utf-8"))
        check([(gif["id"], gif["duration_ms"]) for gif in qa["stickers"]] == [("yay", 2000), ("roger", 2000)],
              "Wrong GIF timings or names")
        check(qa["stickers"][1]["distinct_art_frames"] >= 3 and qa["visual_review"] == "required",
              "True pose changes or manual-review status lost")
        with zipfile.ZipFile(out / "stickers.zip") as archive:
            check(archive.namelist() == ["yay.gif", "roger.gif"] and archive.testzip() is None, "Broken ZIP")
            for name in archive.namelist():
                check(archive.read(name) == (out / name).read_bytes(), "ZIP content mismatch")
        frames = subprocess.check_output(
            ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
             "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(out / "preview.mp4")],
            text=True, timeout=20,
        ).strip()
        check(frames == "200", f"Expected 200 preview frames, got {frames}")
        entries[0]["frames"][0]["crop"] = [30, 20, 90, 80]
        for args in [("--check-only",), ("--out", str(root / "rejected"))]:
            rejected = run(*args)
            check(rejected.returncode != 0 and "touches the crop boundary" in rejected.stderr,
                  "A clipped pose wasn't rejected")
        check(not (root / "rejected").exists(), "Rejected export left a deliverable")
    print("PASS: read-only preflight, two GIFs, ZIP, 200-frame MP4, rejected clipped pose.")
    print("Synthetic test only; real artwork and platform playback were not tested.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"FAIL: {exc}") from None
