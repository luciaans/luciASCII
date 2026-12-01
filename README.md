<div align="center">

```text
 mmmm                             ##        mm       mmmm       mmmm    mmmmmm    mmmmmm  
 ""##                             ""       ####    m#""""#    ##""""#   ""##""    ""##""  
   ##      ##    ##   m#####m   ####       ####    ##m       ##"          ##        ##    
   ##      ##    ##  ##"    "     ##      ##  ##    "####m   ##           ##        ##    
   ##      ##    ##  ##           ##      ######        "##  ##m          ##        ##    
   ##mmm   ##mmm###  "##mmmm#  mmm##mmm  m##  ##m  #mmmmm#"   ##mmmm#   mm##mm    mm##mm  
    """"    """" ""    """""   """"""""  ""    ""   """""       """"    """"""    """"""  
```

**Living scenes rendered in colored ASCII.**

<p align="center">
  <a href="https://instagram.com/lucians.ascii"><img src="https://img.shields.io/badge/CREATOR-@LUCIANS.ASCII-E4405F?style=for-the-badge&logo=instagram&logoColor=white" alt="Creator @lucians.ascii" /></a>
  <img src="https://img.shields.io/badge/PYTHON-3.10+-000000?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/NUMPY-VECTORIZED-013243?style=for-the-badge&logo=numpy&logoColor=white" alt="NumPy Vectorized" />
  <img src="https://img.shields.io/badge/OPENCV-FX_%26_VIDEO-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white" alt="OpenCV FX & Video" />
  <br />
  <img src="https://img.shields.io/badge/PYGAME-REAL--TIME-2EA44F?style=for-the-badge" alt="Pygame Real-Time" />
  <img src="https://img.shields.io/badge/TERMINAL-TRUE--COLOR_ANSI-FF6B6B?style=for-the-badge" alt="True-Color ANSI Terminal" />
  <img src="https://img.shields.io/badge/EXPORT-H.264_MP4_%26_GIF-1B1F23?style=for-the-badge" alt="Export H.264 MP4 & GIF" />
</p>

Real-time colored ASCII motion engine in Python with interactive window playback, live true-color terminal mode, and seamless headless H.264 MP4 &amp; GIF export.

</div>

---

## Showcase

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/previews/sunset_meadow.jpg" alt="Sunset Meadow ASCII Motion" width="100%" />
      <br />
      <strong>1. Sunset Meadow</strong> (<code>lucians-ascii-motion/main.py</code>)
      <br />
      <sub>Misty golden sunset with two-layer parallax clouds, blinking airplane silhouette, mask-driven hair/tree/grass sway, live true-color ANSI terminal playback (<code>--terminal</code>), and seamless loop export in square (<code>1080×1080</code>) or vertical (<code>1080×1920</code>) format.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/previews/cat_street.jpg" alt="7-Cat Afternoon Street ASCII Motion" width="100%" />
      <br />
      <strong>2. 7-Cat Afternoon Street</strong> (<code>lucians-ascii-motion/cat_room.py</code>)
      <br />
      <sub>35mm golden-hour 1:1 street scene featuring 7 animated cats (including Evil Larry peeking from behind the tree trunk), swaying tree canopy, diagonal sunbeam, drifting leaves, and seamless 30-second loop export in square (<code>1080×1080</code>) or vertical (<code>1080×1920</code>) format.</sub>
    </td>
  </tr>
</table>

---

## Project Structure

```text
luciASCII/
├── docs/
│   └── previews/                 # Lightweight preview thumbnails (720x720) for README
│       ├── sunset_meadow.jpg
│       └── cat_street.jpg
└── lucians-ascii-motion/
    ├── main.py                   # Scene 1: Sunset Meadow + ANSI terminal + video/GIF exporter
    ├── cat_room.py               # Scene 2: 7-Cat Afternoon Street (1:1 & vertical export)
    ├── config.py                 # Grid size, character ramp, color grading, and paths
    ├── requirements.txt          # Python dependencies
    ├── README.md                 # Module documentation & manual mask guide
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

## Running & Exporting Scenes

Run these commands from inside `lucians-ascii-motion/`:

### 1. Sunset Meadow (`main.py`)

```bash
# Open interactive window
python main.py

# Play live true-color ANSI art directly in the terminal
python main.py --terminal

# Export seamless 1080x1080 H.264 MP4 loop (10s @ 30 FPS)
python main.py --cols 270 --fps 30 --seconds 10 --loop --export output/sunset_feed.mp4

# Export seamless 1080x1920 vertical H.264 MP4 loop (10s @ 30 FPS)
python main.py --cols 270 --fps 30 --seconds 10 --loop --reels --export output/sunset_reels.mp4
```

### 2. 7-Cat Afternoon Street (`cat_room.py`)

```bash
# Open interactive window
python cat_room.py

# Export seamless 1080x1080 H.264 MP4 loop (30s @ 30 FPS)
python cat_room.py --cols 270 --fps 30 --seconds 30 --export output/cat_street_feed_30s.mp4

# Export seamless 1080x1920 vertical H.264 MP4 loop (30s @ 30 FPS)
python cat_room.py --cols 270 --fps 30 --seconds 30 --reels --export output/cat_street_reels_30s.mp4
```

---

## Keyboard Controls

| Key | Action |
|---|---|
| `SPACE` | Pause / resume animation |
| `UP` / `DOWN` | Increase / decrease cloud speed (`main.py`) |
| `LEFT` / `RIGHT` | Decrease / increase particle count (`main.py`) |
| `M` | Toggle mask debug overlay (`main.py`) |
| `C` | Toggle true-color mode vs classic color mode |
| `H` | Show / hide HUD overlay |
| `S` | Save PNG screenshot to `output/` |
| `R` | Start / stop MP4 video recording to `output/` |
| `ESC` | Quit |

---

## Adding New ASCII Scenes

1. Place your background photo and any sprite GIF/PNG assets inside `lucians-ascii-motion/assets/`.
2. Create a new scene script in `lucians-ascii-motion/` (using `cat_room.py` as a template) wired to `AsciiRenderer`, `TerminalHud`, `_open_mp4_writer`, and `_frame_for_reels`.
3. Render heavy videos locally into `lucians-ascii-motion/output/` (ignored by Git), and save a compact preview JPEG under `docs/previews/`.
4. Add the new preview and CLI usage to the Showcase table in `README.md`, then commit and push.

---

<div align="center">
  <sub>by Lucians (<strong>@lucians.ascii</strong>)</sub>
</div>
