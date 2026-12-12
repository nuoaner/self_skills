# Manifest v2

Run from the skill folder:

```sh
python3 scripts/export_pack.py ./work/manifest.json --font /path/to/CJK.ttf --out ./work/delivery
```

Paths are relative to the manifest directory. Inputs must already be transparent PNGs or transparent cells cut from an atlas. The exporter does not infer a grid, recover clipped pixels, or perform color keying. Use ordered, equal-sized, registered source cells for a single motion. Crop is optional, uses half-open pixel coordinates `[left, top, right, bottom]`, and refuses foreground touching the crop edge. Make narrower or taller poses on a common canvas rather than auto-fitting each frame. If the source is not pixel art, set `"pixel_art": false` to allow smoother resampling.

```json
{
  "version": 2,
  "expected_count": 2,
  "stickers": [
    {
      "id": "yay",
      "caption": "好耶",
      "mode": "accent",
      "motion": "bounce",
      "duration_ms": 2000,
      "frames": [{"file": "atlas.png", "crop": [0, 0, 160, 160]}]
    },
    {
      "id": "roger",
      "caption": "收到",
      "mode": "frames",
      "frames": [
        {"file": "roger/rest.png", "duration_ms": 360},
        {"file": "roger/raise.png", "duration_ms": 240},
        {"file": "roger/hold.png", "duration_ms": 760},
        {"file": "roger/raise.png", "duration_ms": 240},
        {"file": "roger/rest.png", "duration_ms": 400}
      ]
    }
  ]
}
```

- Use 1–100 unique IDs and captions. IDs are lowercase ASCII, digits, underscores or hyphens; captions are nonempty single lines.
- Accent takes one still and an optional motion preset (`bounce`, `float`, `sway`); its total duration is a multiple of 200 ms. Frames needs at least 3 distinct source poses. Each frame duration is 40–2000 ms in 20 ms steps; total duration is 400–8000 ms.
- GIF supports binary transparency. During export, alpha below 128 becomes transparent; inspect fine hair and semi-transparent effects after decoding. Use brief captions and verify actual glyphs in the preview. Named glyphs are not guaranteed merely because the font loads.
- Export requires a fresh output directory. It writes individual GIFs, `stickers.zip`, `preview.mp4`, and `qa.json`. The ZIP contains only the GIFs. `qa.json` is an internal machine check, not visual sign-off.
- This is a v2 format. Do not pass a v1 manifest unchanged: map each old still/cell to an `accent` entry and preserve its caption. The upgraded package is independently usable; the prior skill remains a fallback for an old preset or manifest.

## Read-only and offline checks

```bash
python scripts/export_pack.py manifest.json --font path/to/font.ttc --check-only
python scripts/selfcheck.py --font path/to/font.ttc
```

Preflight checks sources and composes in memory; it does not write a pack or verify rendered GIF/MP4. The self-check instead uses temporary synthetic inputs and confirms two export modes, archive integrity, preview duration, and rejection of a clipped drawing. It does not validate actual character art, fonts for arbitrary captions, or platform playback.
