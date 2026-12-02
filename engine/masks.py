"""Automatic and file-backed soft float32 masks for motion regions."""

from __future__ import annotations

from pathlib import Path
import cv2
import numpy as np
from PIL import Image

from engine import config
from engine.renderer import compute_luma


def _soft_blur(mask: np.ndarray, sigma: float = config.MASK_BLUR_SIGMA) -> np.ndarray:
    """Apply soft Gaussian feathering to a float32 mask in [0, 1]."""
    if sigma <= 0.0:
        return np.clip(mask, 0.0, 1.0).astype(np.float32)
    blurred = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), sigmaX=sigma, sigmaY=sigma)
    return np.clip(blurred, 0.0, 1.0).astype(np.float32)


def _box_mask(rows: int, cols: int, box: tuple[float, float, float, float]) -> np.ndarray:
    """Create binary float32 mask for normalized (x0, y0, x1, y1) box."""
    x0, y0, x1, y1 = box
    yy, xx = np.mgrid[0:rows, 0:cols].astype(np.float32)
    nx = xx / max(cols - 1, 1)
    ny = yy / max(rows - 1, 1)
    return ((nx >= x0) & (nx <= x1) & (ny >= y0) & (ny <= y1)).astype(np.float32)


def generate_auto_masks(raw_rgb: np.ndarray, blur_sigma: float = config.MASK_BLUR_SIGMA) -> dict[str, np.ndarray]:
    """Generate soft float32 masks (0..1) from position, brightness, and color."""
    rows, cols = raw_rgb.shape[:2]
    luma = compute_luma(raw_rgb)
    yy = np.linspace(0.0, 1.0, rows, dtype=np.float32)[:, None]

    # 1. Plane: darker detail inside upper-right plane box relative to local sky median
    plane_region = _box_mask(rows, cols, config.PLANE_BOX) > 0.5
    plane_raw = np.zeros((rows, cols), dtype=np.float32)
    if np.any(plane_region):
        local_med = float(np.median(luma[plane_region]))
        plane_hits = plane_region & (luma < (local_med - config.PLANE_DARK_DELTA))
        plane_raw = plane_hits.astype(np.float32)
        kernel = np.ones((3, 3), dtype=np.uint8)
        plane_raw = cv2.dilate(plane_raw, kernel, iterations=1)

    # 2. Figure: dark silhouette in left-foreground box
    fig_box = _box_mask(rows, cols, config.FIGURE_BOX) > 0.5
    fig_raw = (fig_box & (luma <= config.DARK_LUMA_THRESHOLD)).astype(np.float32)

    # 3. Hair: upper head/hair portion of the figure
    hair_box = _box_mask(rows, cols, config.HAIR_BOX) > 0.5
    hair_raw = (hair_box & (luma <= config.DARK_LUMA_THRESHOLD)).astype(np.float32)

    # 4. Sky: bright warm pixels above treeline, excluding plane and figure
    warm_sky = raw_rgb[..., 0] >= (raw_rgb[..., 2] - 0.05)
    sky_raw = (
        (luma >= config.SKY_LUMA_THRESHOLD)
        & warm_sky
        & (yy <= config.SKY_MAX_Y_RATIO)
        & (fig_raw < 0.5)
    ).astype(np.float32)
    # Fill tiny interior holes in sky (like faint cloud creases) while keeping silhouette crisp
    sky_raw = np.clip(sky_raw * (1.0 - plane_raw), 0.0, 1.0)

    # 5. Trees: dark horizon band below sky, excluding figure
    ty0, ty1 = config.TREES_Y_BAND
    trees_raw = (
        (yy >= ty0)
        & (yy <= ty1)
        & (luma < config.SKY_LUMA_THRESHOLD)
        & (fig_raw < 0.5)
    ).astype(np.float32)

    # 6. Grass: lower foreground field, excluding figure
    grass_raw = (
        (yy >= config.GRASS_Y_START)
        & (fig_raw < 0.5)
    ).astype(np.float32)

    return {
        "sky": _soft_blur(sky_raw, blur_sigma),
        "plane": _soft_blur(plane_raw, max(0.8, blur_sigma * 0.5)),
        "figure": _soft_blur(fig_raw, max(0.8, blur_sigma * 0.5)),
        "hair": _soft_blur(hair_raw, max(1.0, blur_sigma * 0.65)),
        "trees": _soft_blur(trees_raw, blur_sigma),
        "grass": _soft_blur(grass_raw, blur_sigma * 1.2),
    }


def load_masks(
    raw_rgb: np.ndarray,
    masks_dir: Path = config.MASKS_DIR,
) -> dict[str, np.ndarray]:
    """Load masks from PNG overrides in assets/masks/<name>.png, falling back to auto masks."""
    rows, cols = raw_rgb.shape[:2]
    masks = generate_auto_masks(raw_rgb)
    for name in config.MASK_NAMES:
        override_path = masks_dir / f"{name}.png"
        if override_path.is_file():
            img = Image.open(override_path).convert("L").resize(
                (cols, rows), Image.Resampling.BILINEAR
            )
            masks[name] = (np.asarray(img, dtype=np.float32) / 255.0).clip(0.0, 1.0)
    return masks


def build_mask_debug_grid(
    base_rgb: np.ndarray,
    masks: dict[str, np.ndarray],
) -> np.ndarray:
    """Blend color-coded mask overlays onto the base grid for M-key debug view."""
    out = base_rgb * (1.0 - config.MASK_DEBUG_ALPHA * 0.6)
    for name in config.MASK_NAMES:
        mask = masks[name][..., None]
        color = np.array(config.MASK_DEBUG_COLORS[name], dtype=np.float32) / 255.0
        out = out * (1.0 - mask * config.MASK_DEBUG_ALPHA) + color * (mask * config.MASK_DEBUG_ALPHA)
    return np.clip(out, 0.0, 1.0).astype(np.float32)
