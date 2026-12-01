# lucians-ascii-motion

> Full showcase and repository overview live in [../README.md](../README.md).

Real-time colored ASCII motion art engine in Python (`pygame` + `numpy` + `opencv-python` + `pillow`) powering two scenes: **Sunset Meadow** (`sunset_meadow.py`) and **7-Cat Afternoon Street** (`cat_street.py`).

## Key Features

- **Vectorized ASCII Renderer (`src/renderer.py`)**: builds a glyph atlas once via `pygame.font`, then composites every frame with NumPy and OpenCV in true-color (`bg`/`fg`) or classic color mode (`C`).
- **Sunset Meadow (`sunset_meadow.py`)**: smooth float `0..1` masks for `sky`, `plane`, `figure`, `hair`, `trees`, and `grass`, paired with two-layer parallax clouds, blinking beacon lights, shared wind gusts, live `--terminal` true-color ANSI output, and `--loop` export.
- **7-Cat Afternoon Street (`cat_street.py`)**: 35mm golden-hour 1:1 street scene with 7 animated cats (including Evil Larry peeking behind the tree trunk), swaying tree canopy, diagonal sunbeam, falling leaves, and automatic cycle scaling so longer exports (e.g. `--seconds 30`) preserve snappy motion speed.
- **Headless MP4 & GIF Export**: render H.264 `.mp4` (`1080×1080` at `--cols 270`, or centered `1080×1920` vertical canvas with `--reels`) and animated `.gif` (`sunset_meadow.py`) without opening a GUI window.

## Installation

```bash
cd lucians-ascii-motion
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## Running Locally

```bash
# Scene 1: Sunset Meadow
python sunset_meadow.py
python sunset_meadow.py --terminal
python sunset_meadow.py --cols 220 --fps 30

# Scene 2: 7-Cat Afternoon Street
python cat_street.py
python cat_street.py --cols 270 --fps 30
```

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

## Custom Reference Photo & Manual Masks (`sunset_meadow.py`)

1. Replace `assets/reference.jpg` or pass `--image path/to/photo.jpg`.
2. Export auto-generated masks to PNG for manual touch-ups:
   ```bash
   python tools/make_masks.py
   ```
3. Edit the grayscale masks in `assets/masks/` (`sky.png`, `plane.png`, `figure.png`, `hair.png`, `trees.png`, `grass.png`). White (`255`) = full motion, black (`0`) = static.
4. Re-run `python sunset_meadow.py`. Any PNG present in `assets/masks/<name>.png` overrides the automatic mask.

## Headless Video & GIF Export

```bash
# Sunset Meadow - seamless 1080x1080 & 1080x1920 H.264 MP4 loops
python sunset_meadow.py --cols 270 --fps 30 --seconds 10 --loop --export output/sunset_feed.mp4
python sunset_meadow.py --cols 270 --fps 30 --seconds 10 --loop --reels --export output/sunset_vertical.mp4

# Sunset Meadow - animated GIF
python sunset_meadow.py --export output/sunset_meadow.gif --seconds 6 --gif

# 7-Cat Afternoon Street - 30s 1080x1080 & 1080x1920 H.264 MP4 loops
python cat_street.py --cols 270 --fps 30 --seconds 30 --export output/cat_street_feed_30s.mp4
python cat_street.py --cols 270 --fps 30 --seconds 30 --reels --export output/cat_street_vertical_30s.mp4
```
