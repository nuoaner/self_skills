---
name: pixel-gif-sticker-pack
description: Make Chinese or multilingual animated chat sticker GIF packs from an authorized character, mascot, rendered 3D reference, or prepared pose frames. Deliver transparent GIFs, a checked ZIP, and a playable MP4 preview. Choose between quick motion accents and genuine pose-by-pose animation.
---

# Animated chat sticker packs

Keep the authorized reference, recognizable face and accessories, language, exact count, and target platform. Use a neutral front or three-quarter render for a GLB. For a set, map each caption to an expression and motion; a duplicated pose with new text is not a new design.

## Choose the motion route

- **Accent:** For large packs or simple beats, use one static pose per caption with a small procedural motion. Usually generate one transparent, text-free 4×4 atlas at a time with generous gutters. Review actual cell order and occupancy before splitting. Do not describe this route as character animation.
- **Frames:** Reserve for gestures where the head, hand, or expression must actually change pose. First approve one still and one state as a pilot. Generate states separately against the same character reference, using text-free key poses (e.g. 收到: rest → hand up → salute/hold → return). Keep a common canvas and anchor, such as the feet or torso, across the entire row; do not scale or center poses individually. Give bright foreground colors a contrasting key only when true transparency cannot be generated.

## Prepare and assemble

1. **Plan** one entry per sticker in the manifest: ID, caption, mode, ordered source frames and timing. Keep captions out of the source art and render them locally with a verified font.
2. **Clean and review** each state before export. Cut transparent atlas cells using explicit boxes. If poses touch the crop boundary, are empty, have fused silhouettes, or drift in identity, reject or fix that state, not the entire batch. Inspect edges on light and dark backgrounds. For flat chroma inputs only, an already available local tool such as sprite-gen `cutout` may be used on prepared assets; compare the output with the reference so key removal does not eat skin, hair or accessories. Never install another dependency or switch to a paid/cloud generation provider just to satisfy this shortcut.
3. **Preflight, then compose** with [the exporter](scripts/export_pack.py), Python 3.10+, Pillow and FFmpeg/ffprobe. Use the [v2 manifest](references/manifest.md). Run `--check-only` on larger batches before choosing to render. It checks inputs without writing artifacts or running FFmpeg. Run `scripts/selfcheck.py --font <font>` for an offline synthetic export regression when changing the skill. The exporter does not call image/video services. Use the same scale/offset across a frame set, and keep caption position fixed. Keep source art and internal records outside the shareable GIF ZIP.
4. **Review** the exported GIFs and the MP4 decoded from them. Require actual pose changes for Frames, a readable face and caption at chat size, stable identity/anchor, transparent edges, safe margins, and a natural seam. Machine checks verify count, decoded motion, timing, alpha, margins, ZIP, and MP4 frame count; they do not certify visual quality or messaging-platform acceptance. Repair only the failing entry and rerun the checks.

Deliver one transparent, looping GIF per entry, the ZIP of GIFs, and a separate MP4 preview. Default to 320 × 320 and around two seconds per sticker when no platform specification is given. Report what was actually verified; if a user wants a different size or platform, don't claim compatibility from the default export.

Design reference: [sprite-gen atlas workflow](https://github.com/aldegad/sprite-gen/blob/42a5a497358b1647b2ac6d5b1a80d3dffdcaacf4/docs/atlas-workflow.md). Borrowed staged workflow and review boundaries, not its provider tooling or game atlas format.

Process references: [read-only evidence before action](https://github.com/ivaquero/skills/tree/master/skill-inspect), [probe before expensive processing](https://github.com/ivaquero/skills/tree/master/media-merge), and [validate exported artifacts separately from visual checks](https://github.com/ivaquero/skills/tree/master/drawio2vsdx). No third-party code is bundled.
