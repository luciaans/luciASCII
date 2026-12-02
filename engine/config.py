"""Central configuration for lucians-ascii-motion."""

from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parents[1]
ASSETS_DIR: Path = BASE_DIR / "assets"
OUTPUT_DIR: Path = BASE_DIR / "output"

SUNSET_ASSETS_DIR: Path = ASSETS_DIR / "sunset_meadow"
REFERENCE_IMAGE: Path = SUNSET_ASSETS_DIR / "background.jpg"
MASKS_DIR: Path = SUNSET_ASSETS_DIR / "masks"

CAT_STREET_ASSETS_DIR: Path = ASSETS_DIR / "cat_street"
CAT_STREET_BG: Path = CAT_STREET_ASSETS_DIR / "background.jpg"
CAT_STREET_SPRITES_DIR: Path = CAT_STREET_ASSETS_DIR / "sprites"

# Grid & glyph rendering
DEFAULT_COLS: int = 220
DEFAULT_FPS: int = 30
CELL_W: int = 4
CELL_H: int = 8
FONT_NAME: str = "consolas"
FONT_SIZE: int = 8
DEFAULT_RAMP: str = " .'`^\",:;~-+*=?%#&@"
LEGACY_RAMP: str = " .:-=+*#%@"
BG_COLOR: tuple[int, int, int] = (7, 6, 10)
BG_DIM: float = 0.62
FG_BOOST: float = 1.25
TEXTURE_WEIGHT: float = 0.25
DITHER_STRENGTH: float = 0.75

# Source image color preprocessing (true peach-pink sky + readable shadows)
CLAHE_CLIP_LIMIT: float = 1.6
CLAHE_TILE_GRID: tuple[int, int] = (8, 8)
CLAHE_STRENGTH: float = 0.60
SATURATION: float = 1.30
WB_PINK_SHIFT: tuple[float, float, float] = (1.06, 0.99, 0.96)
DARK_GAMMA: float = 0.78
DARK_GAMMA_THRESHOLD: float = 0.40

# Legacy color mode parameters (for C-key A/B comparison)
LEGACY_CONTRAST: float = 1.15
LEGACY_SATURATION: float = 1.28
LEGACY_GAMMA: float = 0.90

VIGNETTE_STRENGTH: float = 0.18
VIGNETTE_POWER: float = 2.4

# Mask names & automatic mask heuristics (normalized coordinates 0..1)
MASK_NAMES: tuple[str, ...] = ("sky", "plane", "figure", "hair", "trees", "grass")
MASK_BLUR_SIGMA: float = 2.0
SKY_LUMA_THRESHOLD: float = 0.45
SKY_MAX_Y_RATIO: float = 0.68
DARK_LUMA_THRESHOLD: float = 0.26

PLANE_BOX: tuple[float, float, float, float] = (0.76, 0.01, 0.85, 0.08)
PLANE_DARK_DELTA: float = 0.06

FIGURE_BOX: tuple[float, float, float, float] = (0.17, 0.39, 0.36, 1.00)
HAIR_BOX: tuple[float, float, float, float] = (0.20, 0.39, 0.36, 0.59)
TREES_Y_BAND: tuple[float, float] = (0.48, 0.74)
GRASS_Y_START: float = 0.68

MASK_DEBUG_COLORS: dict[str, tuple[int, int, int]] = {
    "sky": (120, 195, 255),
    "plane": (255, 235, 110),
    "figure": (255, 110, 140),
    "hair": (220, 130, 255),
    "trees": (110, 220, 140),
    "grass": (165, 240, 110),
}
MASK_DEBUG_ALPHA: float = 0.55

# Global wind (0..1)
WIND_BASE: float = 0.35
WIND_AMP: float = 0.18
WIND_FREQ: float = 0.16
WIND_GUST_PROB_PER_SEC: float = 0.14
WIND_GUST_STRENGTH: float = 0.42
WIND_GUST_DECAY: float = 0.75
WIND_MIN: float = 0.05
WIND_MAX: float = 1.00

# Sky & cloud animation (~80% visual focus)
CLOUD_SPEED_DEFAULT: float = 1.0
CLOUD_SPEED_MIN: float = 0.0
CLOUD_SPEED_MAX: float = 3.0
CLOUD_SPEED_STEP: float = 0.2
CLOUD_NOISE_SCALE_DIV: int = 2

CLOUD_FAR_SPEED: float = 2.2
CLOUD_NEAR_SPEED: float = 5.2
CLOUD_FAR_WEIGHT: float = 0.55
CLOUD_NEAR_WEIGHT: float = 0.45
CLOUD_FAR_LUMA_AMP: float = 0.055
CLOUD_NEAR_LUMA_AMP: float = 0.075
CLOUD_GAP_FREQ: float = 0.22
CLOUD_GAP_AMP: float = 0.065

SUNSET_PULSE_FREQ: float = 0.26
SUNSET_PULSE_LUMA: float = 0.045
SUNSET_WARM_SHIFT: tuple[float, float, float] = (0.055, 0.020, -0.020)

# Small plane crossing the upper sky
PLANE_SPEED_X: float = -0.032
PLANE_SPEED_Y: float = 0.004
PLANE_RESPAWN_MIN_SEC: float = 3.5
PLANE_RESPAWN_MAX_SEC: float = 9.0
PLANE_BLINK_HZ: float = 1.8
PLANE_BLINK_DUTY: float = 0.32
PLANE_BODY_COLOR: tuple[int, int, int] = (42, 34, 40)
PLANE_BLINK_COLOR: tuple[int, int, int] = (255, 75, 95)
PLANE_GLOW_COLOR: tuple[int, int, int] = (255, 220, 195)
PLANE_START_X_NORM: float = 0.82
PLANE_END_X_NORM: float = 0.12
PLANE_MIN_Y_NORM: float = 0.04
PLANE_MAX_Y_NORM: float = 0.14

# Subtle non-sky motion (kept minimal so only sky dominates)
HAIR_SWAY_X: float = 0.25
HAIR_SWAY_Y: float = 0.05
HAIR_SWAY_FREQ: float = 1.3
TREE_SWAY_X: float = 0.12
TREE_SWAY_FREQ: float = 0.55
GRASS_WAVE_X: float = 0.18
GRASS_WAVE_Y: float = 0.04
GRASS_WAVE_FREQ: float = 1.0
GRASS_WAVE_SPATIAL: float = 0.14
GRAIN_LUMA_THRESHOLD: float = 0.22
GRAIN_STRENGTH: float = 0.022

# Dust / light motes
PARTICLE_COUNT_DEFAULT: int = 60
PARTICLE_COUNT_MIN: int = 0
PARTICLE_COUNT_MAX: int = 240
PARTICLE_COUNT_STEP: int = 15
PARTICLE_CHARS: tuple[str, ...] = (".", ",", "'", "*")
PARTICLE_SPEED_X: float = 3.4
PARTICLE_SPEED_Y: float = -0.45
PARTICLE_DRIFT_AMP: float = 0.35
PARTICLE_ALPHA_MIN: float = 0.28
PARTICLE_ALPHA_MAX: float = 0.82
PARTICLE_COLOR: tuple[int, int, int] = (255, 224, 196)

# Terminal-style transparent HUD
HUD_FONT_SIZE: int = 13
HUD_PADDING: int = 10
HUD_LINE_GAP: int = 4
HUD_BG_ALPHA: int = 125
HUD_BG_COLOR: tuple[int, int, int] = (10, 8, 14)
HUD_TEXT_COLOR: tuple[int, int, int] = (242, 224, 210)
HUD_ACCENT_COLOR: tuple[int, int, int] = (255, 194, 162)
HUD_REC_COLOR: tuple[int, int, int] = (255, 95, 95)
HUD_HANDLE: str = "@lucians.ascii"
WINDOW_TITLE: str = "lucians-ascii-motion"

# Export
EXPORT_DEFAULT_SECONDS: float = 10.0
GIF_MAX_FPS: int = 15
MP4_FOURCC: str = "mp4v"
