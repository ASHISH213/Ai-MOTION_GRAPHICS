---
name: agy-motion-reel
description: >-
  Builds broadcast-grade, beat-synced procedural motion graphics videos and
  showreels (16:9 widescreen or 9:16 vertical Shorts/Reels) using HTML5 Canvas
  2D/3D, procedural Python/NumPy stereo audio synthesis, headless Chrome CDP
  rendering, and FFmpeg H.264 encoding. Use this skill when the user asks for
  a motion graphics video, showreel, kinetic typography reel, product launch
  teaser, or animated vertical Short without external paid video APIs.
---

# agy-motion-reel

End-to-end workflow for producing studio-grade, beat-synced procedural motion
graphics videos with zero external npm dependencies (or optionally alongside
Remotion).

## Core Architecture

1. **Audio First (`audio_gen.py`)**: Synthesize a stereo `48 kHz` WAV soundtrack
   (`soundtrack.wav`) locked to a clean BPM (`120 BPM` = exact `0.5s` beat /
   `2.0s` bar) and export per-frame RMS envelopes (`beat_data.json` at `60 FPS`)
   for `energy`, `kick`, `snare`, `bass`, `lead`, and `drop`.
2. **Deterministic Canvas Engine (`showreel.html` / `showreel_shorts.html`)**:
   Expose `window.renderFrame(frameIdx)` so every frame `0..N-1` is 100%
   reproducible, synced to `window.BEAT_DATA`, and previewable interactively in
   any browser.
3. **Styleframe QA Before Full Render**: Always capture 12–16 keyframes with
   `--preview` and inspect them visually before rendering all frames.
4. **Headless Chrome CDP Render (`render.mjs`)**: Render crisp frames via local
   Chrome DevTools Protocol + Node 24's built-in `WebSocket`.
5. **FFmpeg Encode**: Mux image sequence + WAV into `H.264 High Profile`
   (`yuv420p`, `CRF 20`, `-maxrate 18M -bufsize 36M`, AAC `256k`, `+faststart`).

## Visual Design Rules

- **Cohesive Palette (avoid rainbow gradients)**: Pick 1 deep base (`#07080B`),
  1 editorial flip surface (`#F4F1EA` bone white), 1 hero accent (`#FF3B1F`
  vermilion), and at most 1–2 restrained secondary accents (`#3BF0FF`, `#D6FF3F`).
- **Typography**: Use crisp geometric sans (`Bahnschrift`, `Segoe UI`),
  monospaced technical HUD (`Consolas`), and optional editorial italic serif
  (`Georgia`) for contrast. Never rely on slow CDN fonts during headless renders.
- **No Linear Motion**: Always drive reveals with `easeOutExpo`, `easeOutBack`,
  `easeInOutQuint`, or damped springs, paired with `ctx.clip()` track-matte
  baseline masks and staggered character offsets (`0.015–0.035s`).
- **Motivated Transitions**: Connect every scene via portal zooms, diagonal
  shutter wipes, iris apertures, RGB glitch slices, shockwaves, or impact
  flashes—never lazy fade-to-black cuts.
- **Restrained Cinema Polish**:
  - Beat-reactive micro zoom punch (`1 + 0.011 * kick`) and drop camera shake.
  - Skip additive `screen` chromatic aberration on light-mode scenes.
  - Pre-bake small `256×256` analog film grain tiles (fast + cohesive texture).
  - Hide viewfinder HUD during dense quad-screens, brutalist drop cuts, and the
    final resolve/end card.

## Aspect Ratios & Safe Zones

| Format | Dimensions | Focal Center | Safe Zone Padding |
|---|---|---|---|
| Landscape Showreel | `1920×1080` (`16:9`) | `(960, 540)` | `76px` sides, `68px` top/bottom |
| Vertical Shorts/Reels | `1080×1920` (`9:16`) | `(540, 900)` | Top `130px`, Bottom `260px`, Sides `78px` |

> Never crop a 16:9 layout to make 9:16. Re-compose grids, stack UI cards
> vertically, orient flowing ribbons along the Y-axis, and tighten wordmark
> tracking to fit `1080px` width cleanly.

## Standard 20-Second Pacing Template (120 BPM · 10 Bars)

1. `0.0–2.0s` **Hook Ignition**: Laser sweep, reticle, masked hero title.
2. `2.0–4.5s` **Editorial Typography Flip**: High-contrast light-mode grid + beat slams.
3. `4.5–7.0s` **Geometric Morph & Bezier Craft**: Continuous polygon morph + easing graph.
4. `7.0–9.5s` **3D Procedural Space**: Projected helix → voxel monolith with depth sorting.
5. `9.5–12.0s` **UI & Micro-Motion**: Sparkline KPI, rings, audio equalizer, cursor click ripples.
6. `12.0–14.5s` **Liquid Harmonics & Riser**: Additive silk ribbons + contour waves + tension build.
7. `14.5–17.0s` **Hyper-Cut Drop**: `0.25s` poster cuts → live `2×2` quad-screen showcase.
8. `17.0–20.0s` **Signature Resolve**: Minimal emblem, tracked wordmark, dust motes, bell-chord fade.

## Execution Commands

```powershell
# 1. Generate soundtrack + per-frame beat envelopes
python audio_gen.py

# 2. Preview keyframes first (16:9 or 9:16)
node render.mjs --html=showreel.html --w=1920 --h=1080 --preview --out=output/preview
node render.mjs --html=showreel_shorts.html --w=1080 --h=1920 --preview --out=output/preview_9x16

# 3. Full 60 FPS frame render (1200 frames)
node render.mjs --html=showreel.html --w=1920 --h=1080 --out=output/frames
node render.mjs --html=showreel_shorts.html --w=1080 --h=1920 --out=output/frames_9x16

# 4. Encode final H.264 MP4 (update ffmpeg path as needed)
ffmpeg -y -framerate 60 -i "output/frames_9x16/frame_%04d.jpg" -i "output/soundtrack.wav" `
  -c:v libx264 -profile:v high -level 4.2 -pix_fmt yuv420p -crf 20 -maxrate 18M -bufsize 36M `
  -preset fast -c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest -t 20 "showreel_shorts_9x16.mp4"
```

## Verification Checklist

- [ ] Inspect every styleframe for HUD/element overlap, clipping, and contrast.
- [ ] Confirm audio-visual hits (UI click ripples, drop cuts, end resolve) land on exact timestamps.
- [ ] Watch and listen to the final encoded MP4 (video + audio layers) before delivery.
- [ ] Delete temporary `output/frames*` and `output/.chrome_profile` folders after verification.
- [ ] Note: With heavy per-frame film grain at 60 FPS, always cap bitrate (`-crf 20 -maxrate 18M -bufsize 36M`) to avoid bloated 150+ Mbps files.
