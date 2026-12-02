"""Vectorized sky-first motion effects: smooth horizontal parallax clouds, sunset pulse, plane."""

from __future__ import annotations

import math
import cv2
import numpy as np

from engine import config
from engine.renderer import compute_luma


def _build_seamless_sky_tile(rgb: np.ndarray, sky_mask: np.ndarray) -> np.ndarray:
    """Inpaint non-sky foreground out of the sky layer and mirror horizontally for seamless drift."""
    non_sky_u8 = (sky_mask < 0.75).astype(np.uint8) * 255
    non_sky_u8 = cv2.dilate(non_sky_u8, np.ones((5, 5), dtype=np.uint8), iterations=2)
    rgb_u8 = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)
    if np.any(non_sky_u8):
        clean_sky = cv2.inpaint(rgb_u8, non_sky_u8, inpaintRadius=16, flags=cv2.INPAINT_TELEA)
    else:
        clean_sky = rgb_u8
    sky_f = clean_sky.astype(np.float32) / 255.0
    # Mirror horizontally so scrolling left -> right has zero seam
    return np.concatenate([sky_f, sky_f[:, ::-1, :]], axis=1)


def _smooth_cloud_roll(
    nx: np.ndarray,
    ny: np.ndarray,
    shift_x: float,
    scale_x: float,
    scale_y: float,
) -> np.ndarray:
    """Soft unidirectional horizontal cloud density modulation in [-1, 1] without wavy warping."""
    x = (nx - shift_x) * scale_x
    y = ny * scale_y
    v1 = np.sin(x * 6.283 + y * 1.8) * np.cos(y * 3.141 + 0.5)
    v2 = np.sin(x * 11.3 - y * 2.4 + 1.1) * 0.45
    return ((v1 + v2) / 1.45).astype(np.float32)


class MotionEngine:
    """Smooth horizontal sky parallax + sunset glow + plane, with calm grounded foreground."""

    def __init__(
        self,
        base_rgb: np.ndarray,
        masks: dict[str, np.ndarray],
        char_to_idx: dict[str, int],
        seed: int = 17,
        loop_period: float | None = None,
    ) -> None:
        self.rows, self.cols = base_rgb.shape[:2]
        self.masks = masks
        self.rng = np.random.default_rng(seed)
        self.loop_period = loop_period if (loop_period is not None and loop_period > 0.0) else None

        def _snap_freq(freq: float) -> float:
            if self.loop_period is None:
                return freq
            cycles = max(1, round(freq * self.loop_period / (2.0 * math.pi)))
            return cycles * (2.0 * math.pi / self.loop_period)

        self._gap_freq = _snap_freq(config.CLOUD_GAP_FREQ)
        self._sunset_freq = _snap_freq(config.SUNSET_PULSE_FREQ)
        self._hair_freq = _snap_freq(config.HAIR_SWAY_FREQ)
        self._tree_freq = _snap_freq(config.TREE_SWAY_FREQ)
        self._grass_freq = _snap_freq(config.GRASS_WAVE_FREQ)

        self.base_rgb = base_rgb.copy()
        self.sky_mask = masks["sky"]
        self.hair_mask = masks["hair"]
        self.trees_mask = masks["trees"]
        self.grass_mask = masks["grass"]

        # Seamless horizontally tileable clean sky texture (rows, 2*cols, 3)
        self.sky_tile = _build_seamless_sky_tile(base_rgb, self.sky_mask)
        self.tile_w = float(self.sky_tile.shape[1])

        yy, xx = np.mgrid[0:self.rows, 0:self.cols].astype(np.float32)
        self.map_x_base = xx
        self.map_y_base = yy
        self.nx = xx / max(self.cols - 1, 1)
        self.ny = yy / max(self.rows - 1, 1)

        div = max(1, config.CLOUD_NOISE_SCALE_DIV)
        self.low_h = max(4, self.rows // div)
        self.low_w = max(4, self.cols // div)
        ly, lx = np.mgrid[0:self.low_h, 0:self.low_w].astype(np.float32)
        self.low_nx = lx / max(self.low_w - 1, 1)
        self.low_ny = ly / max(self.low_h - 1, 1)

        self.warm_shift = np.array(config.SUNSET_WARM_SHIFT, dtype=np.float32).reshape(1, 1, 3)

        self.wind: float = config.WIND_BASE
        self._gust: float = 0.0
        self.cloud_speed: float = config.CLOUD_SPEED_DEFAULT
        self._cloud_phase: float = 0.0

        self.plane_active: bool = True
        self.plane_x: float = config.PLANE_START_X_NORM
        self.plane_y: float = config.PLANE_MIN_Y_NORM + 0.015
        self.plane_wait: float = 0.0
        self._plane_body_idx = char_to_idx.get("=", char_to_idx.get("-", 0))
        self._plane_wing_idx = char_to_idx.get("+", char_to_idx.get("*", 0))
        self._plane_nose_idx = char_to_idx.get(">", char_to_idx.get("-", 0))
        self._plane_blink_idx = char_to_idx.get("*", char_to_idx.get(".", 0))
        self._plane_body_u8 = np.array(config.PLANE_BODY_COLOR, dtype=np.uint8)
        self._plane_blink_u8 = np.array(config.PLANE_BLINK_COLOR, dtype=np.uint8)

    def set_base_rgb(self, new_base_rgb: np.ndarray) -> None:
        """Swap underlying color grid (used by C-key color mode toggle) without resetting motion."""
        self.base_rgb = new_base_rgb.copy()
        self.sky_tile = _build_seamless_sky_tile(self.base_rgb, self.sky_mask)

    def set_cloud_speed(self, speed: float) -> None:
        """Clamp and update cloud speed multiplier."""
        self.cloud_speed = float(np.clip(speed, config.CLOUD_SPEED_MIN, config.CLOUD_SPEED_MAX))

    def _update_wind(self, dt: float, t: float) -> None:
        """Update global wind (0..1) with slow waves and occasional gusts."""
        if self.loop_period is not None:
            w = 2.0 * math.pi / self.loop_period
            wave = (math.sin(t * w) + 0.45 * math.sin(t * 2.0 * w + 1.1)) / 1.45
            self.wind = float(
                np.clip(config.WIND_BASE + config.WIND_AMP * wave, config.WIND_MIN, config.WIND_MAX)
            )
            return
        if self.rng.random() < config.WIND_GUST_PROB_PER_SEC * dt:
            self._gust = max(self._gust, float(self.rng.uniform(0.5, 1.0) * config.WIND_GUST_STRENGTH))
        self._gust *= math.exp(-dt * config.WIND_GUST_DECAY)
        wave = (
            math.sin(t * config.WIND_FREQ)
            + 0.5 * math.sin(t * config.WIND_FREQ * 0.43 + 1.3)
        ) / 1.5
        self.wind = float(
            np.clip(config.WIND_BASE + config.WIND_AMP * wave + self._gust, config.WIND_MIN, config.WIND_MAX)
        )

    def _update_plane(self, dt: float) -> None:
        """Move small plane slowly across upper sky, then respawn after random pause."""
        if self.plane_active:
            self.plane_x += config.PLANE_SPEED_X * dt
            self.plane_y += config.PLANE_SPEED_Y * dt
            if self.plane_x < config.PLANE_END_X_NORM or self.plane_x > 1.02:
                self.plane_active = False
                self.plane_wait = float(
                    self.rng.uniform(config.PLANE_RESPAWN_MIN_SEC, config.PLANE_RESPAWN_MAX_SEC)
                )
        else:
            self.plane_wait -= dt
            if self.plane_wait <= 0.0:
                self.plane_active = True
                self.plane_x = 0.96
                self.plane_y = float(
                    self.rng.uniform(config.PLANE_MIN_Y_NORM, config.PLANE_MAX_Y_NORM)
                )

    def _stamp_plane_at(
        self,
        px: int,
        py: int,
        t: float,
        overlay_idx: np.ndarray,
        overlay_rgb: np.ndarray,
        blink_hz: float = config.PLANE_BLINK_HZ,
    ) -> None:
        """Stamp plane glyph silhouette and blinking wingtip light at (px, py)."""
        if 2 <= px < self.cols - 2 and 1 <= py < self.rows - 1:
            overlay_idx[py, px] = self._plane_wing_idx
            overlay_rgb[py, px] = self._plane_body_u8
            overlay_idx[py, px + 1] = self._plane_body_idx
            overlay_rgb[py, px + 1] = self._plane_body_u8
            overlay_idx[py, px - 1] = self._plane_body_idx
            overlay_rgb[py, px - 1] = self._plane_body_u8
            if ((t * blink_hz) % 1.0) < config.PLANE_BLINK_DUTY:
                overlay_idx[py, px - 2] = self._plane_blink_idx
                overlay_rgb[py, px - 2] = self._plane_blink_u8

    def stamp_loop_plane(
        self,
        t: float,
        overlay_idx: np.ndarray,
        overlay_rgb: np.ndarray,
    ) -> None:
        """Stamp plane cleanly across the middle of a seamless loop (off-screen at t=0 and t=T)."""
        period = self.loop_period or 12.0
        pad = min(1.0, period * 0.1)
        if not (pad <= t <= period - pad):
            return
        u = (t - pad) / max(period - 2.0 * pad, 1e-4)
        px = int(round((0.98 - 0.96 * u) * (self.cols - 1)))
        py = int(round((0.06 + 0.04 * u) * (self.rows - 1)))
        self._stamp_plane_at(px, py, t, overlay_idx, overlay_rgb, blink_hz=1.5)

    def step(
        self,
        dt: float,
        t: float,
        overlay_idx: np.ndarray,
        overlay_rgb: np.ndarray,
        *,
        draw_plane: bool = True,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Advance simulation by dt and return animated (rgb, luma) grids."""
        self._update_wind(dt, t)
        if draw_plane:
            self._update_plane(dt)
        self._cloud_phase += dt * self.cloud_speed
        cp = self._cloud_phase

        # 1. SKY: Pure horizontal left -> right two-layer parallax drift (ZERO wavy distortion)
        far_x = np.mod(self.map_x_base - cp * config.CLOUD_FAR_SPEED, self.tile_w).astype(np.float32)
        near_x = np.mod(self.map_x_base - cp * config.CLOUD_NEAR_SPEED, self.tile_w).astype(np.float32)
        sky_far = cv2.remap(
            self.sky_tile, far_x, self.map_y_base,
            interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP,
        )
        sky_near = cv2.remap(
            self.sky_tile, near_x, self.map_y_base,
            interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP,
        )
        sky_drifted = (
            sky_far * config.CLOUD_FAR_WEIGHT + sky_near * config.CLOUD_NEAR_WEIGHT
        )

        # Gentle brightness/gap breathing & warm sunset pulse in the sky
        far_roll_low = _smooth_cloud_roll(
            self.low_nx, self.low_ny, (cp * config.CLOUD_FAR_SPEED) / self.cols, 1.0, 1.0
        )
        near_roll_low = _smooth_cloud_roll(
            self.low_nx, self.low_ny, (cp * config.CLOUD_NEAR_SPEED) / self.cols, 1.7, 1.4
        )
        far_roll = cv2.resize(far_roll_low, (self.cols, self.rows), interpolation=cv2.INTER_LINEAR)
        near_roll = cv2.resize(near_roll_low, (self.cols, self.rows), interpolation=cv2.INTER_LINEAR)

        cloud_luma = far_roll * config.CLOUD_FAR_LUMA_AMP + near_roll * config.CLOUD_NEAR_LUMA_AMP
        gap_breath = math.sin(t * self._gap_freq) * config.CLOUD_GAP_AMP * np.clip(far_roll, 0.0, 1.0)
        sunset_pulse = math.sin(t * self._sunset_freq)
        sky_luma_delta = cloud_luma + gap_breath + sunset_pulse * config.SUNSET_PULSE_LUMA

        sky_final = np.clip(
            sky_drifted + sky_luma_delta[..., None] + (self.warm_shift * sunset_pulse),
            0.0,
            1.0,
        )

        # 2. FOREGROUND: Grounded silhouette, trees & grass (ultra-subtle hair/grass breath only)
        hair_dx = np.sin(t * self._hair_freq + self.ny * 8.0) * config.HAIR_SWAY_X * self.wind * self.hair_mask
        tree_dx = np.sin(t * self._tree_freq + self.nx * 10.0) * config.TREE_SWAY_X * self.wind * self.trees_mask
        grass_t = t * self._grass_freq if self.loop_period is not None else t * self._grass_freq * (0.5 + self.wind)
        grass_phase = self.nx * (self.cols * config.GRASS_WAVE_SPATIAL) - grass_t
        grass_dx = np.sin(grass_phase) * config.GRASS_WAVE_X * self.wind * self.grass_mask

        fg_x = (self.map_x_base + hair_dx + tree_dx + grass_dx).astype(np.float32)
        fg_rgb = cv2.remap(
            self.base_rgb, fg_x, self.map_y_base,
            interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101,
        )

        # Composite drifting sky cleanly behind grounded foreground via soft sky_mask
        sm = self.sky_mask[..., None]
        rgb = np.clip(fg_rgb * (1.0 - sm) + sky_final * sm, 0.0, 1.0)

        # 3. SUBTLE FILM GRAIN FLICKER IN DARK AREAS
        luma = compute_luma(rgb)
        dark_weight = np.clip(
            (config.GRAIN_LUMA_THRESHOLD - luma) / max(config.GRAIN_LUMA_THRESHOLD, 1e-4),
            0.0,
            1.0,
        )
        grain = self.rng.uniform(-1.0, 1.0, size=(self.rows, self.cols)).astype(np.float32)
        luma = np.clip(luma + grain * config.GRAIN_STRENGTH * dark_weight, 0.0, 1.0)

        # 4. SMALL ANIMATED PLANE + BLINKING LIGHT (clearly visible bright silhouette)
        if draw_plane and self.plane_active:
            px = int(round(self.plane_x * (self.cols - 1)))
            py = int(round(self.plane_y * (self.rows - 1)))
            self._stamp_plane_at(px, py, t, overlay_idx, overlay_rgb)

        return rgb, luma
