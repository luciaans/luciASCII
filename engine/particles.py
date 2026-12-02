"""Vectorized floating dust/light mote particle system."""

from __future__ import annotations

import numpy as np

from engine import config


class ParticleSystem:
    """Manages subtle wind-driven floating dust/light particles on the cell grid."""

    def __init__(
        self,
        rows: int,
        cols: int,
        char_indices: list[int],
        count: int = config.PARTICLE_COUNT_DEFAULT,
        seed: int = 42,
    ) -> None:
        self.rows = rows
        self.cols = cols
        self.rng = np.random.default_rng(seed)
        self.char_pool = np.array(char_indices, dtype=np.int32)
        self.max_count = config.PARTICLE_COUNT_MAX
        self.count = int(np.clip(count, config.PARTICLE_COUNT_MIN, self.max_count))

        self.x = self.rng.uniform(0.0, float(cols), size=self.max_count).astype(np.float32)
        self.y = self.rng.uniform(0.0, float(rows), size=self.max_count).astype(np.float32)
        self.speed = self.rng.uniform(0.55, 1.35, size=self.max_count).astype(np.float32)
        self.phase = self.rng.uniform(0.0, float(2.0 * np.pi), size=self.max_count).astype(np.float32)
        self.chars = self.rng.choice(self.char_pool, size=self.max_count)
        self.base_color = np.array(config.PARTICLE_COLOR, dtype=np.float32) / 255.0

    def set_count(self, new_count: int) -> None:
        """Clamp and update active particle count."""
        self.count = int(np.clip(new_count, config.PARTICLE_COUNT_MIN, self.max_count))

    def step(self, dt: float, t: float, wind: float) -> None:
        """Advance active particles slowly along wind with gentle vertical drift."""
        n = self.count
        if n <= 0:
            return
        wind_factor = 0.4 + wind
        self.x[:n] = (self.x[:n] + config.PARTICLE_SPEED_X * wind_factor * self.speed[:n] * dt) % self.cols
        vy = config.PARTICLE_SPEED_Y + np.sin(t * 0.9 + self.phase[:n]) * config.PARTICLE_DRIFT_AMP
        self.y[:n] = (self.y[:n] + vy * self.speed[:n] * dt) % self.rows

    def stamp(
        self,
        t: float,
        overlay_idx: np.ndarray,
        overlay_rgb: np.ndarray,
        cell_rgb: np.ndarray,
    ) -> None:
        """Stamp active particles into cell overlay buffers (fully vectorized)."""
        n = self.count
        if n <= 0:
            return
        ix = self.x[:n].astype(np.int32) % self.cols
        iy = self.y[:n].astype(np.int32) % self.rows
        twinkle = 0.5 + 0.5 * np.sin(t * 1.4 + self.phase[:n])
        alpha = (
            config.PARTICLE_ALPHA_MIN
            + (config.PARTICLE_ALPHA_MAX - config.PARTICLE_ALPHA_MIN) * twinkle
        )[:, None]
        bg = cell_rgb[iy, ix]
        blended = np.clip(bg * (1.0 - alpha) + self.base_color * alpha, 0.0, 1.0)
        overlay_idx[iy, ix] = self.chars[:n]
        overlay_rgb[iy, ix] = (blended * 255.0).astype(np.uint8)

    def stamp_loop(
        self,
        t: float,
        period: float,
        overlay_idx: np.ndarray,
        overlay_rgb: np.ndarray,
        cell_rgb: np.ndarray,
    ) -> None:
        """Stamp particles with exact loop period and staggered fade-in/out across wraps."""
        n = self.count
        if n <= 0:
            return
        offsets = (self.phase[:n] / (2.0 * np.pi)) * period
        age = (t + offsets) % period
        vx = config.PARTICLE_SPEED_X * 0.75 * self.speed[:n]
        vy = config.PARTICLE_SPEED_Y * self.speed[:n]
        ix = (self.x[:n] + vx * age).astype(np.int32) % self.cols
        iy = (
            self.y[:n]
            + vy * age
            + np.sin(2.0 * np.pi * age / period) * config.PARTICLE_DRIFT_AMP * 2.0
        ).astype(np.int32) % self.rows
        env = np.sin(np.pi * age / period)
        twinkle = 0.5 + 0.5 * np.sin(2.0 * np.pi * age / period * 2.0 + self.phase[:n])
        alpha = (
            (
                config.PARTICLE_ALPHA_MIN
                + (config.PARTICLE_ALPHA_MAX - config.PARTICLE_ALPHA_MIN) * twinkle
            )
            * env
        )[:, None]
        bg = cell_rgb[iy, ix]
        blended = np.clip(bg * (1.0 - alpha) + self.base_color * alpha, 0.0, 1.0)
        overlay_idx[iy, ix] = self.chars[:n]
        overlay_rgb[iy, ix] = (blended * 255.0).astype(np.uint8)
