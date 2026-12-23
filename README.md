# Ai MOTION GRAPHICS — Procedural Motion Design Showreel (16:9 & 9:16)

Broadcast-grade, beat-synced **20-second motion graphics showreels** built 100% procedurally with **zero paid video APIs** and **zero npm dependencies**:

- **16:9 Widescreen Showreel:** `showreel_2026.mp4` (`1920×1080`, `60 FPS`, `20.00s`, H.264 High Profile + 256 kbps AAC stereo)
- **9:16 Vertical Shorts/Reels:** `showreel_shorts_9x16.mp4` (`1080×1920`, `60 FPS`, `20.00s`, re-composed for mobile safe zones)
- **Reusable Agent Skill:** `agy_motion-reel.md` and `.agents/skills/agy-motion-reel/SKILL.md`

---

## 8 Beat-Synced Scenes (120 BPM · 10 Bars)

| Time | Scene | Highlights |
|---|---|---|
| `00:00 – 00:02` | **01 · Kinetic Ignition** | Laser sweep, Swiss reticle, masked `MOTION` → `REEL '26` slam, portal transition |
| `00:02 – 00:04.5` | **02 · Editorial Swiss Typography** | Bone-white flip, hollow scrolling marquees, drafting rails, beat-synced word slams |
| `00:04.5 – 00:07` | **03 · Geometric Morph & Bezier Craft** | Polygon morphing with echo trails, spring satellites, live animated Bezier handle graph |
| `00:07 – 00:09.5` | **04 · Real-Time 3D Sculpture** | Perspective-projected helix morphing into a 3×3×3 voxel monolith with face shading |
| `00:09.5 – 00:12` | **05 · Product UI & Micro-Motion** | KPI counter, drawing Bezier sparkline, progress rings, audio equalizer, cursor click ripples |
| `00:12 – 00:14.5` | **06 · Liquid Silk Flow** | Additive harmonic aurora ribbons, topographic contour rings, chromatic serif `Flow`, riser |
| `00:14.5 – 00:17` | **07 · Hyper-Cut Drop** | `0.25s` brutalist poster cuts (`DESIGN` / `ANIMATE` / `CODE` / `RENDER` / `60 FPS`) → `2×2` quad-screen |
| `00:17 – 00:20` | **08 · Signature Resolve** | Celestial aperture emblem, tracked `ANTIGRAVITY` wordmark, dust motes, bell-chord fade |

---

## Project Files

| File | Purpose |
|---|---|
| `audio_gen.py` | Procedural 48 kHz stereo soundtrack & SFX generator (`output/soundtrack.wav` + `output/beat_data.json`) |
| `showreel.html` | Self-contained `1920×1080` Canvas 2D/3D engine with interactive play/scrub preview |
| `showreel_shorts.html` | Re-composed `1080×1920` vertical Canvas engine with YouTube Shorts/Reels safe zones |
| `render.mjs` | Zero-dependency Node 24 + headless Chrome CDP frame renderer (`--html`, `--w`, `--h`, `--out`, `--preview`) |
| `agy_motion-reel.md` | Standalone reusable skill/playbook |
| `.agents/skills/agy-motion-reel/SKILL.md` | Auto-discoverable Antigravity workspace skill |

---

## Reproduce / Render Yourself

**Requirements:** Node.js 22+ (for built-in `WebSocket`), Python 3.10+ (`numpy`, `pillow`), Google Chrome, FFmpeg.

```powershell
# 1. Generate stereo soundtrack + 60 FPS beat envelopes
python audio_gen.py

# 2. Preview 15 keyframe styleframes (fast QA)
node render.mjs --html=showreel.html --w=1920 --h=1080 --preview --out=output/preview
node render.mjs --html=showreel_shorts.html --w=1080 --h=1920 --preview --out=output/preview_9x16

# 3. Render all 1200 frames (60 FPS)
node render.mjs --html=showreel.html --w=1920 --h=1080 --out=output/frames
node render.mjs --html=showreel_shorts.html --w=1080 --h=1920 --out=output/frames_9x16

# 4. Encode final MP4s (bitrate-capped for crisp grain without bloat)
ffmpeg -y -framerate 60 -i "output/frames/frame_%04d.jpg" -i "output/soundtrack.wav" `
  -c:v libx264 -profile:v high -level 4.2 -pix_fmt yuv420p -crf 20 -maxrate 18M -bufsize 36M `
  -preset fast -c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest -t 20 "showreel_2026.mp4"

ffmpeg -y -framerate 60 -i "output/frames_9x16/frame_%04d.jpg" -i "output/soundtrack.wav" `
  -c:v libx264 -profile:v high -level 4.2 -pix_fmt yuv420p -crf 20 -maxrate 18M -bufsize 36M `
  -preset fast -c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest -t 20 "showreel_shorts_9x16.mp4"
```

---

## Using the `agy-motion-reel` Skill

- **This workspace:** Already discovered via `.agents/skills/agy-motion-reel/SKILL.md`.
- **Global (all projects):** Copy `.agents/skills/agy-motion-reel/` into `~/.gemini/config/skills/agy-motion-reel/`.
