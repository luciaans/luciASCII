"""Vectorized ASCII glyph-atlas renderer with true-color preprocessing and A/B legacy toggle."""

from __future__ import annotations

from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import pygame

from engine import config


def compute_luma(rgb: np.ndarray) -> np.ndarray:
    """Compute Rec.601 luminance for an RGB float32 array in [0, 1]."""
    return (
        0.299 * rgb[..., 0]
        + 0.587 * rgb[..., 1]
        + 0.114 * rgb[..., 2]
    ).astype(np.float32)


def sample_cell_grid(img_rgb_u8: np.ndarray, rows: int, cols: int) -> np.ndarray:
    """Sample each cell using a small 3x3 average around cell center (no wide blur)."""
    h, w = img_rgb_u8.shape[:2]
    cy = np.clip(((np.arange(rows) + 0.5) * h / rows).astype(np.int32), 1, h - 2)
    cx = np.clip(((np.arange(cols) + 0.5) * w / cols).astype(np.int32), 1, w - 2)
    acc = np.zeros((rows, cols, 3), dtype=np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            acc += img_rgb_u8[np.ix_(cy + dy, cx + dx)]
    return (acc / (9.0 * 255.0)).astype(np.float32)


def preprocess_true_color(
    raw_rgb: np.ndarray,
    sky_mask: np.ndarray,
    figure_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Apply LAB CLAHE on sky, 1.3x saturation, warm-pink white balance, and dark-area gamma."""
    # Ensure RGB uint8 before OpenCV LAB conversion
    rgb_u8 = np.clip(raw_rgb * 255.0, 0.0, 255.0).astype(np.uint8)
    lab = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2LAB)
    clahe = cv2.createCLAHE(
        clipLimit=config.CLAHE_CLIP_LIMIT,
        tileGridSize=config.CLAHE_TILE_GRID,
    )
    lab[..., 0] = clahe.apply(lab[..., 0])
    clahe_rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB).astype(np.float32) / 255.0

    # Blend CLAHE strictly in sky area to reveal cloud gradations
    sky_w = np.clip(sky_mask * config.CLAHE_STRENGTH, 0.0, 1.0)[..., None]
    out = raw_rgb * (1.0 - sky_w) + clahe_rgb * sky_w

    # Boost saturation cleanly around luminance
    luma = compute_luma(out)[..., None]
    out = np.clip(luma + (out - luma) * config.SATURATION, 0.0, 1.0)

    # Subtle warm-pink white balance shift
    wb = np.array(config.WB_PINK_SHIFT, dtype=np.float32).reshape(1, 1, 3)
    out = np.clip(out * wb, 0.0, 1.0)

    # Apply dark-area gamma lift while keeping figure silhouette deep
    luma2 = compute_luma(out)
    dark_w = np.clip(
        (config.DARK_GAMMA_THRESHOLD - luma2) / max(config.DARK_GAMMA_THRESHOLD, 1e-4),
        0.0,
        1.0,
    )
    if figure_mask is not None:
        dark_w = dark_w * (1.0 - np.clip(figure_mask, 0.0, 1.0))
    dark_w = dark_w[..., None]
    dark_lifted = np.power(np.clip(out, 1e-6, 1.0), config.DARK_GAMMA, dtype=np.float32)
    return np.clip(out * (1.0 - dark_w) + dark_lifted * dark_w, 0.0, 1.0).astype(np.float32)


def grade_legacy(raw_rgb: np.ndarray) -> np.ndarray:
    """Previous dark-background grading kept for C-key A/B comparison."""
    graded = (raw_rgb - 0.5) * config.LEGACY_CONTRAST + 0.5
    graded = np.clip(graded, 0.0, 1.0)
    luma = compute_luma(graded)[..., None]
    graded = np.clip(luma + (graded - luma) * config.LEGACY_SATURATION, 0.0, 1.0)
    return np.power(graded, config.LEGACY_GAMMA, dtype=np.float32)


def make_vignette(rows: int, cols: int) -> np.ndarray:
    """Build subtle edge vignette multiplier (rows, cols) in [0, 1]."""
    yy, xx = np.mgrid[0:rows, 0:cols].astype(np.float32)
    nx = (xx / max(cols - 1, 1)) * 2.0 - 1.0
    ny = (yy / max(rows - 1, 1)) * 2.0 - 1.0
    dist = np.sqrt(nx * nx + ny * ny) / np.sqrt(2.0)
    vig = 1.0 - config.VIGNETTE_STRENGTH * np.power(dist, config.VIGNETTE_POWER)
    return np.clip(vig, 0.0, 1.0).astype(np.float32)


def make_bayer_dither(rows: int, cols: int) -> np.ndarray:
    """Build static tiled 4x4 Bayer ordered-dither matrix in [-0.5, 0.5)."""
    bayer4 = (
        np.array(
            [
                [0, 8, 2, 10],
                [12, 4, 14, 6],
                [3, 11, 1, 9],
                [15, 7, 13, 5],
            ],
            dtype=np.float32,
        )
        / 16.0
        - 0.5
    )
    return np.tile(bayer4, ((rows + 3) // 4, (cols + 3) // 4))[:rows, :cols]


def load_reference_grid(
    image_path: Path,
    cols: int,
    cell_w: int = config.CELL_W,
    cell_h: int = config.CELL_H,
) -> tuple[np.ndarray, np.ndarray]:
    """Load RGB reference image into aspect-corrected cell grid using 3x3 center sampling."""
    img = Image.open(image_path).convert("RGB")
    img_w, img_h = img.size
    rows = max(1, int(round(cols * (img_h / img_w) * (cell_w / cell_h))))
    img_rgb_u8 = np.asarray(img, dtype=np.uint8)
    raw_rgb = sample_cell_grid(img_rgb_u8, rows, cols)
    # Default graded grid (caller can apply preprocess_true_color once sky mask is ready)
    return raw_rgb, grade_legacy(raw_rgb)


class AsciiRenderer:
    """Pre-renders a glyph atlas once and composites frames with vectorized numpy/OpenCV."""

    def __init__(
        self,
        rows: int,
        cols: int,
        ramp: str = config.DEFAULT_RAMP,
        cell_w: int = config.CELL_W,
        cell_h: int = config.CELL_H,
        extra_chars: tuple[str, ...] = config.PARTICLE_CHARS + (">", "+", "-", "*"),
        font_size: int = config.FONT_SIZE,
        bg_dim: float = config.BG_DIM,
        fg_boost: float = config.FG_BOOST,
    ) -> None:
        if not pygame.font.get_init():
            pygame.font.init()

        self.rows = rows
        self.cols = cols
        self.cell_w = cell_w
        self.cell_h = cell_h
        self.font_size = font_size
        self.bg_dim = bg_dim
        self.fg_boost = fg_boost
        self.width_px = cols * cell_w
        self.height_px = rows * cell_h
        self.ramp = ramp if len(ramp) >= 2 else config.DEFAULT_RAMP
        self.legacy_ramp = config.LEGACY_RAMP

        # Build deduplicated charset covering main ramp, legacy ramp, and overlay glyphs
        self.chars: list[str] = []
        self.char_to_idx: dict[str, int] = {}
        for ch in list(self.ramp) + list(self.legacy_ramp) + list(extra_chars):
            if ch not in self.char_to_idx:
                self.char_to_idx[ch] = len(self.chars)
                self.chars.append(ch)

        self.ramp_indices = np.array([self.char_to_idx[c] for c in self.ramp], dtype=np.int32)
        self.legacy_indices = np.array([self.char_to_idx[c] for c in self.legacy_ramp], dtype=np.int32)
        self.space_idx: int = self.char_to_idx.get(" ", -1)

        self.atlas: np.ndarray = self._build_glyph_atlas()
        self._bg_u8: np.ndarray = np.full(
            (self.height_px, self.width_px, 3), config.BG_COLOR, dtype=np.uint8
        )
        self._alpha3: np.ndarray = np.empty(
            (self.height_px, self.width_px, 3), dtype=np.uint8
        )
        self.vignette: np.ndarray = make_vignette(rows, cols)
        self._bayer: np.ndarray = make_bayer_dither(rows, cols)
        self.last_letter_count: int = 0

    def _build_glyph_atlas(self) -> np.ndarray:
        """Render each unique glyph once into a (N, cell_h, cell_w) uint8 mask atlas."""
        font = pygame.font.SysFont(config.FONT_NAME, self.font_size)
        atlas = np.zeros((len(self.chars), self.cell_h, self.cell_w), dtype=np.uint8)
        for idx, ch in enumerate(self.chars):
            if ch == " ":
                continue
            glyph_surf = font.render(ch, True, (255, 255, 255))
            cell_surf = pygame.Surface((self.cell_w, self.cell_h), pygame.SRCALPHA)
            gw, gh = glyph_surf.get_size()
            ox = (self.cell_w - gw) // 2
            oy = (self.cell_h - gh) // 2
            cell_surf.blit(glyph_surf, (ox, oy))
            atlas[idx] = pygame.surfarray.array_alpha(cell_surf).T
        return atlas

    @staticmethod
    def _local_gradient_mag(luma: np.ndarray) -> np.ndarray:
        """Fast vectorized finite-difference gradient magnitude for local cloud texture."""
        gx = np.zeros_like(luma)
        gy = np.zeros_like(luma)
        gx[:, 1:-1] = 0.5 * (luma[:, 2:] - luma[:, :-2])
        gy[1:-1, :] = 0.5 * (luma[2:, :] - luma[:-2, :])
        return np.sqrt(gx * gx + gy * gy)

    def render_frame(
        self,
        rgb: np.ndarray,
        luma: np.ndarray | None = None,
        overlay_idx: np.ndarray | None = None,
        overlay_rgb: np.ndarray | None = None,
        apply_vignette: bool = True,
        legacy_mode: bool = False,
    ) -> np.ndarray:
        """Render (rows, cols, 3) float32 grid into (H_px, W_px, 3) uint8 RGB image."""
        grid_rgb = rgb * self.vignette[..., None] if apply_vignette else rgb
        grid_luma = compute_luma(grid_rgb) if luma is None else (
            luma * self.vignette if apply_vignette else luma
        )

        if legacy_mode:
            r_idx = np.clip(
                (grid_luma * (len(self.legacy_indices) - 1) + 0.5).astype(np.int32),
                0,
                len(self.legacy_indices) - 1,
            )
            char_idx = self.legacy_indices[r_idx]
            fg_grid = np.clip(grid_rgb * 255.0, 0.0, 255.0).astype(np.uint8)
        else:
            # Combine brightness + local gradient magnitude + ordered Bayer dither for smooth clouds
            grad = self._local_gradient_mag(grid_luma)
            dither = self._bayer * (config.DITHER_STRENGTH / max(len(self.ramp_indices) - 1, 1))
            tone = np.clip(grid_luma + grad * config.TEXTURE_WEIGHT + dither, 0.0, 1.0)
            r_idx = np.clip(
                (tone * (len(self.ramp_indices) - 1) + 0.5).astype(np.int32),
                0,
                len(self.ramp_indices) - 1,
            )
            char_idx = self.ramp_indices[r_idx]
            fg_grid = np.clip(grid_rgb * (self.fg_boost * 255.0), 0.0, 255.0).astype(np.uint8)

        bg_grid = np.clip(grid_rgb * (self.bg_dim * 255.0), 0.0, 255.0).astype(np.uint8)

        if overlay_idx is not None and overlay_rgb is not None:
            mask = overlay_idx >= 0
            if np.any(mask):
                char_idx[mask] = overlay_idx[mask]
                fg_grid[mask] = overlay_rgb[mask]

        if self.space_idx >= 0:
            self.last_letter_count = int(np.count_nonzero(char_idx != self.space_idx))
        else:
            self.last_letter_count = self.rows * self.cols

        # Vectorized glyph atlas alpha expansion
        alpha_2d = (
            self.atlas[char_idx]
            .transpose(0, 2, 1, 3)
            .reshape(self.height_px, self.width_px)
        )
        self._alpha3[..., 0] = alpha_2d
        self._alpha3[..., 1] = alpha_2d
        self._alpha3[..., 2] = alpha_2d

        # 1-pixel-per-cell foreground & background scaled up with NEAREST
        fg_2d = cv2.resize(
            fg_grid, (self.width_px, self.height_px), interpolation=cv2.INTER_NEAREST
        )
        fg_masked = cv2.multiply(fg_2d, self._alpha3, scale=1.0 / 255.0)

        if legacy_mode:
            return cv2.max(fg_masked, self._bg_u8)

        bg_2d = cv2.resize(
            bg_grid, (self.width_px, self.height_px), interpolation=cv2.INTER_NEAREST
        )
        inv_alpha = cv2.bitwise_not(self._alpha3)
        bg_masked = cv2.multiply(bg_2d, inv_alpha, scale=1.0 / 255.0)
        return cv2.add(fg_masked, bg_masked)

    @staticmethod
    def blit_to_surface(frame_rgb: np.ndarray, surface: pygame.Surface) -> None:
        """Blit (H, W, 3) uint8 RGB frame directly onto a pygame Surface."""
        pygame.pixelcopy.array_to_surface(surface, frame_rgb.swapaxes(0, 1))
