#!/usr/bin/env python3
"""Probe ordered local video clips, with no writes or transcoding."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from shutil import which
import subprocess
import sys

VIDEO = ("codec_name", "profile", "level", "width", "height", "pix_fmt",
         "field_order", "sample_aspect_ratio", "r_frame_rate", "avg_frame_rate",
         "time_base", "color_range", "color_space", "color_transfer", "color_primaries")
AUDIO = ("codec_name", "profile", "sample_rate", "channels", "channel_layout", "time_base")


def signature(stream, keys):
    return tuple(stream.get(key) for key in (*keys, "extradata_hash"))


def probe(tool, path):
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"Not a local file: {path}")
    process = subprocess.run(
        [tool, "-v", "error", "-protocol_whitelist", "file", "-show_format",
         "-show_streams", "-show_data_hash", "sha256", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", check=True, timeout=20,
    )
    result = json.loads(process.stdout)
    streams = result.get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    if len(videos) != 1:
        raise ValueError(f"{path.name}: expected one main video track, found {len(videos)}")
    v = videos[0]
    duration = Decimal(result["format"]["duration"])
    if not duration.is_finite() or duration <= 0:
        raise ValueError(f"{path.name}: missing usable duration")
    ordinary = (
        len(audio) <= 1 and len(streams) == 1 + len(audio)
        and v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p"
        and v.get("field_order") == "progressive" and v.get("color_transfer") not in {"smpte2084", "arib-std-b67"}
        and not v.get("side_data_list") and not v.get("tags", {}).get("rotate")
        and v.get("avg_frame_rate") == v.get("r_frame_rate")
        and v.get("avg_frame_rate") not in {None, "0/0"} and v.get("extradata_hash")
        and all(a.get("codec_name") == "aac" and a.get("extradata_hash") for a in audio)
    )
    return {
        "file": str(path), "seconds": str(duration),
        "video": {k: v.get(k) for k in VIDEO},
        "audio": [{k: a.get(k) for k in AUDIO} for a in audio],
        "other_stream_count": len(streams) - 1 - len(audio),
        "copy_candidate": bool(ordinary),
    }, (signature(v, VIDEO), tuple(signature(a, AUDIO) for a in audio))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clips", type=Path, nargs="+", help="Local files in playback order")
    args = parser.parse_args()
    if len(args.clips) < 2:
        parser.error("provide at least two video clips")
    tool = which("ffprobe")
    if not tool:
        parser.exit(1, "FFprobe is required; no dependency was installed.\n")
    try:
        items = [probe(tool, path) for path in args.clips]
    except (OSError, ValueError, KeyError, InvalidOperation, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Probe failed: {getattr(exc, 'stderr', None) or exc}\n")
    rows, signatures = zip(*items)
    candidate = all(r["copy_candidate"] for r in rows) and all(s == signatures[0] for s in signatures)
    print(json.dumps({
        "clips": rows,
        "total_seconds": str(sum(Decimal(r["seconds"]) for r in rows)),
        "decision": "try_stream_copy_then_validate" if candidate else "inspect_differences_or_normalize",
        "status": "read_only_no_export",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
