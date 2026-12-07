---
name: clip-assembly-preflight
description: Inspect and assemble ordered local video clips into one MP4 for course recordings, demos, or vlogs. Use when asked to join clips, compare clip parameters, preserve audio, or decide whether to stream-copy or normalize. Not for creative editing, subtitle creation, or audio-only mixes.
---

# Assemble clips without guessing

1. Collect only the named local clips, in intended playback order. For a folder, list the proposed order; do not guess if filenames or groups are ambiguous.
2. Run `python scripts/probe_clips.py clip1.mp4 clip2.mp4` from this package, using actual source paths. It only probes files; it does not install tools, write media, or contact a service. Report duration, frame size, frame rate, codecs, and audio presence. Resolve grouping, missing narration, or a desired crop with the user before encoding. If the order and delivery are already explicit, continue without an extra confirmation.
3. Choose a route. Try stream copy only if the report says candidate. Write to a fresh temporary destination, using a correctly escaped FFmpeg concat-demuxer list of the ordered local paths. If headers differ, the source has extra tracks, an interlaced/HDR/rotated input, missing timing info, or variable rates, don't assume copy is safe merely because a player opens the result. Preserve extras or pause rather than dropping them silently.
4. When normalization is needed for ordinary SDR footage, choose an explicit output resolution and rate, keep aspect ratio via scale and pad, then encode H.264/yuv420p with AAC stereo at 48 kHz. Normalize clips individually before joining. If a clip has no audio while others do, only add silence after confirming no narration is missing. Never overwrite sources or an existing output.
5. Decode the entire candidate with `ffmpeg -v error -xerror -i OUTPUT.mp4 -f null -`. Compare its duration to the sum of clip durations; unexpectedly missing/duplicated time or wrong audio prevents delivery. Check frames and listen on both sides of each seam before calling the result verified. Label decode, timing, and manual inspection separately.

Design reference: [ivaquero's media-merge](https://github.com/ivaquero/skills/tree/master/media-merge). This adaptation implements the read-only probe and assembly checklist, not the upstream transcoding engine.
