<div align="center">

<p align="center">
  <img src="docs/banner-manga.svg" alt="luciASCII" width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/PYTHON-3.10+-000000?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/NUMPY-VECTORIZED-013243?style=for-the-badge&logo=numpy&logoColor=white" alt="NumPy Vectorized" />
  <img src="https://img.shields.io/badge/OPENCV-FX_%26_VIDEO-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white" alt="OpenCV FX & Video" />
  <br />
  <img src="https://img.shields.io/badge/PYGAME-REAL--TIME-2EA44F?style=for-the-badge" alt="Pygame Real-Time" />
  <img src="https://img.shields.io/badge/TERMINAL-TRUE--COLOR_ANSI-FF6B6B?style=for-the-badge" alt="True-Color ANSI Terminal" />
  <img src="https://img.shields.io/badge/EXPORT-H.264_MP4_%26_GIF-1B1F23?style=for-the-badge" alt="Export H.264 MP4 & GIF" />
</p>

Real-time colored ASCII motion engine in Python with interactive window playback, live true-color terminal mode, and seamless H.264 MP4 &amp; GIF export.

</div>

---

## Showcase

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/previews/sunset_meadow.jpg" alt="Sunset Meadow ASCII Motion" width="100%" />
      <br /><br />
      <strong>Sunset Meadow</strong>
      <br />
      <code>lucians-ascii-motion/sunset_meadow.py</code>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/previews/cat_street.jpg" alt="7-Cat Afternoon Street ASCII Motion" width="100%" />
      <br /><br />
      <strong>7-Cat Afternoon Street</strong>
      <br />
      <code>lucians-ascii-motion/cat_street.py</code>
    </td>
  </tr>
</table>

---

## Features

- **Vectorized Glyph Renderer**: builds the ASCII glyph atlas once via `pygame.font`, then composites every frame in NumPy and OpenCV with true-color cell blending or classic color mode.
- **Mask-Driven Motion**: drives sky parallax, foliage sway, wind gusts, sunbeams, and animated sprites through smooth `0..1` float masks without warping static elements.
- **Live True-Color ANSI Terminal**: stream real-time 24-bit colored ASCII animation directly inside any modern terminal (`--terminal`).
- **Seamless Loop & Headless Export**: export bit-accurate periodic loops as H.264 `.mp4` (`1080×1080` square or `1080×1920` vertical canvas) or animated `.gif` without opening a GUI window.

---

## Project Structure

```text
luciASCII/
├── docs/
│   ├── banner-manga.svg          # Monochrome manga-ink ASCII header banner
│   └── previews/                 # Lightweight 720x720 scene previews for README
│       ├── sunset_meadow.jpg
│       └── cat_street.jpg
└── lucians-ascii-motion/
    ├── sunset_meadow.py          # Scene 1: Sunset Meadow + ANSI terminal + video/GIF exporter
    ├── cat_street.py             # Scene 2: 7-Cat Afternoon Street (1:1 & vertical export)
    ├── config.py                 # Grid size, character ramp, color grading, and paths
    ├── requirements.txt          # Python dependencies
    ├── README.md                 # Engine notes & manual mask guide
    ├── src/
    │   ├── renderer.py           # Vectorized ASCII glyph renderer & true-color grading
    │   ├── effects.py            # Mask-driven motion effects & global wind gusts
    │   ├── masks.py              # Automatic mask generator & manual PNG loader
    │   ├── particles.py          # Light particles & film grain
    │   └── hud.py                # Translucent terminal HUD overlay
    ├── tools/
    │   └── make_masks.py         # Export generated masks to assets/masks/*.png
    ├── assets/                   # Reference photos & animated cat GIF sprites
    └── output/                   # Local rendered videos & screenshots (git-ignored)
```

---

## Quick Start

```bash
git clone https://github.com/luciaans/luciASCII.git
cd luciASCII/lucians-ascii-motion

python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

---

## Usage & Export

Run these commands from inside `lucians-ascii-motion/`:

### 1. Sunset Meadow (`sunset_meadow.py`)

```bash
# Open interactive window
python sunset_meadow.py

# Stream live true-color ANSI art directly in the terminal
python sunset_meadow.py --terminal

# Export seamless 1080x1080 H.264 MP4 loop (10s @ 30 FPS)
python sunset_meadow.py --cols 270 --fps 30 --seconds 10 --loop --export output/sunset_feed.mp4

# Export seamless 1080x1920 vertical H.264 MP4 loop (10s @ 30 FPS)
python sunset_meadow.py --cols 270 --fps 30 --seconds 10 --loop --reels --export output/sunset_vertical.mp4

# Export animated GIF
python sunset_meadow.py --export output/sunset_meadow.gif --seconds 6 --gif
```

### 2. 7-Cat Afternoon Street (`cat_street.py`)

```bash
# Open interactive window
python cat_street.py

# Export seamless 1080x1080 H.264 MP4 loop (30s @ 30 FPS)
python cat_street.py --cols 270 --fps 30 --seconds 30 --export output/cat_street_feed_30s.mp4

# Export seamless 1080x1920 vertical H.264 MP4 loop (30s @ 30 FPS)
python cat_street.py --cols 270 --fps 30 --seconds 30 --reels --export output/cat_street_vertical_30s.mp4
```

### CLI Flags

| Flag | Applies To | Description |
|---|---|---|
| `--cols` | Both scenes | Grid width in ASCII columns (`270` outputs exact `1080×1080` square video) |
| `--fps` | Both scenes | Target frame rate |
| `--seconds` | Both scenes | Export duration in seconds |
| `--export` | Both scenes | Headless output path (`.mp4`, or `.gif` in `sunset_meadow.py`) |
| `--reels` | Both scenes | Center square render on a `1080×1920` dark vertical canvas |
| `--loop` | `sunset_meadow.py` | Force exact seamless loop boundary across duration |
| `--gif` | `sunset_meadow.py` | Export animated GIF alongside or instead of MP4 |
| `--terminal` | `sunset_meadow.py` | Play live true-color ANSI output in the terminal |
| `--image` | `sunset_meadow.py` | Custom reference photo path |
| `--bg-path` | `cat_street.py` | Custom street background photo path |
| `--ramp` | `sunset_meadow.py` | Custom ASCII brightness character ramp |

---

## Keyboard Controls

| Key | Action |
|---|---|
| `SPACE` | Pause / resume animation |
| `UP` / `DOWN` | Increase / decrease cloud speed (`sunset_meadow.py`) |
| `LEFT` / `RIGHT` | Decrease / increase particle count (`sunset_meadow.py`) |
| `M` | Toggle mask debug overlay (`sunset_meadow.py`) |
| `C` | Toggle true-color mode vs classic color mode |
| `H` | Show / hide HUD overlay |
| `S` | Save PNG screenshot to `output/` |
| `R` | Start / stop MP4 video recording to `output/` |
| `ESC` | Quit |

---

## Adding a New Scene

1. Place your background image and any sprite GIF/PNG assets inside `lucians-ascii-motion/assets/`.
2. Create a new scene script in `lucians-ascii-motion/` using `cat_street.py` as a reference template wired to `AsciiRenderer`, `TerminalHud`, `_open_mp4_writer`, and `_frame_for_reels`.
3. Render local `.mp4` exports into `lucians-ascii-motion/output/` (git-ignored) and save a `720×720` preview JPEG under `docs/previews/`.
4. Add the preview and script name to the Showcase table in `README.md`, then commit and push.

---

<div align="center">
  <sub>luciASCII — ASCII motion art in Python</sub>
</div>
