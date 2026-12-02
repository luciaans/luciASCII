"""1:1 square Feed-style animated true-color ASCII street scene with 4 animated cats."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from engine import config
from engine.hud import TerminalHud
from engine.renderer import AsciiRenderer, compute_luma, grade_legacy, sample_cell_grid
from engine.video import frame_for_vertical, open_mp4_writer, timestamp

LOOP_SECONDS_DEFAULT: float = 9.0
CAT_EXTRA_CHARS: tuple[str, ...] = config.PARTICLE_CHARS + ("~", ">", "+", "-", "*")


@dataclass
class CatActor:
    """Animated cat sprite positioned on the street grid."""

    rgb_frames: list[np.ndarray]
    alpha_frames: list[np.ndarray]
    rows: int
    cols: int
    x_center: float
    y_bottom: float
    cycles_per_loop: int
    hop_amp: float = 0.45
    sway_amp: float = 0.0
    bob_freq_mult: int = 8
    cat_count: int = 1
    occlude_x_min: float | None = None
    peek_x_hidden: float | None = None
    draw_shadow: bool = True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="1:1 Feed-style animated ASCII multi-cat street scene.")
    parser.add_argument(
        "--bg-path",
        type=Path,
        default=config.CAT_STREET_BG,
        help="Path to street background photo.",
    )
    parser.add_argument("--cols", type=int, default=config.DEFAULT_COLS, help="Grid width in columns.")
    parser.add_argument("--fps", type=int, default=config.DEFAULT_FPS, help="Target frames per second.")
    parser.add_argument("--export", type=Path, default=None, help="Headless H.264 MP4 export path.")
    parser.add_argument("--seconds", type=float, default=LOOP_SECONDS_DEFAULT, help="Export duration in seconds.")
    parser.add_argument("--reels", action="store_true", help="Frame exported video on a 1080x1920 IG Reels canvas.")
    return parser.parse_args()


def _load_square_bg(bg_path: Path, cols: int) -> np.ndarray:
    """Crop a 1:1 square from the street photo framing window, tree, and right sidewalk."""
    if not bg_path.is_file():
        raise FileNotFoundError(f"Background photo not found: {bg_path}")

    with Image.open(bg_path) as img:
        rgb_img = img.convert("RGB")
        w, h = rgb_img.size
        side = min(w, h)
        x0 = int((w - side) * 0.56)
        y0 = (h - side) // 2
        crop = rgb_img.crop((x0, y0, x0 + side, y0 + side))
        rows = max(16, int(round(cols * config.CELL_W / config.CELL_H)))
        return sample_cell_grid(np.asarray(crop, dtype=np.uint8), rows, cols)


def _grade_street_bg(raw_rgb: np.ndarray) -> np.ndarray:
    """35mm sunlit golden-hour grade: soft CLAHE, clean shadows, and gentle highlight roll-off."""
    rgb_u8 = np.clip(raw_rgb * 255.0, 0.0, 255.0).astype(np.uint8)
    lab = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2LAB)
    clahe = cv2.createCLAHE(clipLimit=1.4, tileGridSize=(8, 8))
    lab[..., 0] = clahe.apply(lab[..., 0])
    clahe_rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB).astype(np.float32) / 255.0

    out = raw_rgb * 0.65 + clahe_rgb * 0.35
    out = np.power(np.clip(out, 1e-6, 1.0), 0.84, dtype=np.float32)

    luma = compute_luma(out)[..., None]
    out = np.clip(luma + (out - luma) * 1.24, 0.0, 1.0)

    # Balanced split-tone without lavender cast, plus soft filmic highlight compression
    shadow_tint = np.array((-0.008, 0.004, 0.012), dtype=np.float32).reshape(1, 1, 3)
    hi_tint = np.array((0.032, 0.016, -0.014), dtype=np.float32).reshape(1, 1, 3)
    out = np.clip(out + (1.0 - luma) * shadow_tint + luma * hi_tint, 0.0, 1.0)
    out = np.where(out > 0.78, 0.78 + (out - 0.78) * 0.55, out)
    out = np.clip((out - 0.026) / (1.0 - 0.026), 0.0, 1.0)
    return out.astype(np.float32)


def load_sprite_frames(
    gif_path: Path,
    target_rows: int,
    brightness_boost: float = 1.0,
    sat_scale: float = 1.15,
    rotate_deg: float = 0.0,
) -> tuple[list[np.ndarray], list[np.ndarray], int, int]:
    """Load RGBA GIF frames trimmed to union bounding box, scaled cleanly to 4x8 cell aspect."""
    if not gif_path.is_file():
        raise FileNotFoundError(f"Sprite GIF not found: {gif_path}")

    raw_frames: list[Image.Image] = []
    min_x, min_y = 10**9, 10**9
    max_x, max_y = -1, -1

    with Image.open(gif_path) as im:
        n_frames = getattr(im, "n_frames", 1)
        for i in range(n_frames):
            im.seek(i)
            rgba = im.convert("RGBA")
            if rotate_deg != 0.0:
                rgba = rgba.rotate(rotate_deg, resample=Image.Resampling.BICUBIC, expand=True)
            raw_frames.append(rgba)
            alpha_arr = np.asarray(rgba.getchannel("A"))
            ys, xs = np.nonzero(alpha_arr > 20)
            if xs.size > 0:
                min_x = min(min_x, int(xs.min()))
                min_y = min(min_y, int(ys.min()))
                max_x = max(max_x, int(xs.max()))
                max_y = max(max_y, int(ys.max()))

    if max_x < min_x or max_y < min_y:
        min_x, min_y = 0, 0
        max_x, max_y = raw_frames[0].width - 1, raw_frames[0].height - 1

    bbox = (min_x, min_y, max_x + 1, max_y + 1)
    bbox_w = max(1, bbox[2] - bbox[0])
    bbox_h = max(1, bbox[3] - bbox[1])
    target_cols = max(
        8,
        int(round(target_rows * (bbox_w / bbox_h) * (config.CELL_H / config.CELL_W))),
    )

    rgb_frames: list[np.ndarray] = []
    alpha_frames: list[np.ndarray] = []
    warm_bal = np.array((1.05, 1.00, 0.93), dtype=np.float32).reshape(1, 1, 3)
    foot_rows = max(1, int(round(target_rows * 0.20)))
    foot_ramp = np.ones((target_rows, 1, 1), dtype=np.float32)
    foot_ramp[-foot_rows:, 0, 0] = np.linspace(1.0, 0.86, foot_rows, dtype=np.float32)

    for rgba in raw_frames:
        cropped = rgba.crop(bbox).resize((target_cols, target_rows), Image.Resampling.BILINEAR)
        arr = np.asarray(cropped, dtype=np.float32) / 255.0
        rgb = arr[..., :3]
        alpha = np.clip((arr[..., 3] - 0.12) / 0.88, 0.0, 1.0).astype(np.float32)

        rgb = np.power(np.clip(rgb, 1e-6, 1.0), 0.78, dtype=np.float32)
        if brightness_boost != 1.0:
            rgb = np.clip(rgb * brightness_boost, 0.0, 1.0)
        luma = compute_luma(rgb)[..., None]
        rgb = np.clip(luma + (rgb - luma) * sat_scale, 0.0, 1.0)
        rgb = np.clip((rgb - 0.45) * 1.05 + 0.46, 0.0, 1.0)
        rgb = np.clip(rgb * warm_bal * foot_ramp, 0.0, 1.0)

        rgb_frames.append(rgb)
        alpha_frames.append(alpha)

    return rgb_frames, alpha_frames, target_rows, target_cols


class CatFeedScene:
    """1:1 sunlit street scene with lush swaying tree canopy, falling leaves, and 4 animated cats."""

    def __init__(
        self,
        raw_bg_rgb: np.ndarray,
        char_to_idx: dict[str, int],
        loop_period: float = LOOP_SECONDS_DEFAULT,
    ) -> None:
        self.rows, self.cols = raw_bg_rgb.shape[:2]
        self.char_to_idx = char_to_idx
        self.loop_period = max(loop_period, 1e-3)
        self.period_mult: int = max(1, int(round(self.loop_period / LOOP_SECONDS_DEFAULT)))
        self.legacy_color = False

        self.true_rgb = _grade_street_bg(raw_bg_rgb)
        self.legacy_rgb = grade_legacy(raw_bg_rgb)

        yy, xx = np.mgrid[0:self.rows, 0:self.cols].astype(np.float32)
        self.map_x = xx
        self.map_y = yy
        self.nx = xx / max(self.cols - 1, 1)
        self.ny = yy / max(self.rows - 1, 1)

        # Complete tree canopy mask (bright leaves + shaded inner canopy)
        r_ch, g_ch, b_ch = raw_bg_rgb[..., 0], raw_bg_rgb[..., 1], raw_bg_rgb[..., 2]
        luma_raw = compute_luma(raw_bg_rgb)
        bright_leaves = (g_ch > b_ch * 1.02) & (g_ch >= r_ch * 0.78) & (self.ny < 0.66)
        shaded_canopy = (luma_raw < 0.28) & (self.ny < 0.56) & (self.nx > 0.06) & (self.nx < 0.94)
        foliage_closed = cv2.morphologyEx(
            (bright_leaves | shaded_canopy).astype(np.uint8),
            cv2.MORPH_CLOSE,
            np.ones((5, 5), dtype=np.uint8),
        ).astype(np.float32)
        self.foliage_mask = np.clip(
            cv2.GaussianBlur(foliage_closed, (0, 0), sigmaX=2.2, sigmaY=2.2), 0.0, 1.0
        )

        # Warm sunlit highlights & shop-window glow mask
        luma_bg = compute_luma(self.true_rgb)
        warm_raw = (
            (r_ch > b_ch * 1.10) & (luma_bg > 0.34) & (self.ny > 0.14)
        ).astype(np.float32)
        self.warm_glow_mask = np.clip(
            cv2.GaussianBlur(warm_raw, (0, 0), sigmaX=2.2, sigmaY=2.2), 0.0, 1.0
        )

        # Diagonal golden-hour sunbeam from top-right through tree canopy down onto sidewalk cats
        beam_coord = (self.nx - 0.84) + (self.ny - 0.04) * 0.42
        ray1 = np.exp(-((beam_coord + 0.04) / 0.16) ** 2)
        ray2 = 0.60 * np.exp(-((beam_coord - 0.22) / 0.11) ** 2)
        vert_fade = np.clip((self.ny - 0.03) / 0.22, 0.0, 1.0) * np.clip(1.08 - self.ny * 0.35, 0.0, 1.0)
        self.sunbeam = np.clip((ray1 + ray2) * vert_fade, 0.0, 1.0).astype(np.float32)

        # All-ground staggered placement + Evil Larry peeking from behind tree trunk
        specs = [
            ("larry.gif",   int(round(self.rows * 0.145)), 0.268, 0.728, 1, 0.20, 0.0, 2, 1, 0.316, 0.390, False, 1.42, 0.22, 14.0),
            ("uni.gif",     int(round(self.rows * 0.19)),  0.14,  0.895, 4, 0.35, 0.0, 8, 1, None,  None,  True,  1.0,  1.15, 0.0),
            ("dumb.gif",    int(round(self.rows * 0.135)), 0.34,  0.865, 1, 0.55, 0.5, 6, 1, None,  None,  True,  1.0,  1.15, 0.0),
            ("tabby.gif",   int(round(self.rows * 0.155)), 0.56,  0.910, 3, 0.35, 0.0, 6, 1, None,  None,  True,  1.0,  1.15, 0.0),
            ("feeding.gif", int(round(self.rows * 0.175)), 0.77,  0.86,  2, 0.30, 0.0, 6, 1, None,  None,  True,  1.0,  1.15, 0.0),
            ("duo.gif",     int(round(self.rows * 0.13)),  0.84,  0.992, 4, 0.35, 0.0, 8, 2, None,  None,  True,  1.0,  1.15, 0.0),
        ]
        self.cats: list[CatActor] = []
        for fname, t_rows, xc, yb, cycles, hop_a, sway_a, bob_f, c_cnt_val, occ_x, peek_x, sh_flag, b_boost, s_scale, rot_d in specs:
            rgbs, alphas, r_cnt, c_cnt = load_sprite_frames(
                config.CAT_STREET_SPRITES_DIR / fname,
                t_rows,
                brightness_boost=b_boost,
                sat_scale=s_scale,
                rotate_deg=rot_d,
            )
            scaled_cycles = max(1, int(round(cycles * (self.loop_period / LOOP_SECONDS_DEFAULT))))
            self.cats.append(
                CatActor(
                    rgb_frames=rgbs,
                    alpha_frames=alphas,
                    rows=r_cnt,
                    cols=c_cnt,
                    x_center=xc,
                    y_bottom=yb,
                    cycles_per_loop=scaled_cycles,
                    hop_amp=hop_a,
                    sway_amp=sway_a,
                    bob_freq_mult=bob_f,
                    cat_count=c_cnt_val,
                    occlude_x_min=occ_x,
                    peek_x_hidden=peek_x,
                    draw_shadow=sh_flag,
                )
            )
        self.total_cats: int = sum(c.cat_count for c in self.cats)

        # 14 falling green/gold leaves from canopy + 24 warm dust motes (38 total periodic particles)
        rng = np.random.default_rng(77)
        self.leaf_x0 = rng.uniform(0.08, 0.92, size=14)
        self.leaf_y0 = rng.uniform(0.14, 0.55, size=14)
        self.leaf_vx = rng.uniform(0.08, 0.18, size=14)
        self.leaf_vy = rng.uniform(0.55, 0.82, size=14)
        self.leaf_phase = rng.uniform(0.0, 2.0 * math.pi, size=14)
        self.leaf_chars = rng.choice(["~", "*", ",", "'"], size=14)
        self.leaf_colors = [
            np.array((155, 224, 118), dtype=np.float32) / 255.0,
            np.array((245, 212, 128), dtype=np.float32) / 255.0,
        ]

        self.mote_x0 = rng.uniform(0.04, 0.96, size=24)
        self.mote_y0 = rng.uniform(0.06, 0.92, size=24)
        self.mote_vx = rng.uniform(0.06, 0.14, size=24)
        self.mote_vy = rng.uniform(0.03, 0.09, size=24)
        self.mote_phase = rng.uniform(0.0, 2.0 * math.pi, size=24)
        self.mote_chars = rng.choice(["*", "+", ".", "'"], size=24)
        self.mote_color = np.array((255, 232, 188), dtype=np.float32) / 255.0

    def step(
        self,
        t: float,
        overlay_idx: np.ndarray,
        overlay_rgb: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Advance 1:1 street + 4-cat scene to time t (seamless periodic loop)."""
        T = self.loop_period
        tau = (t % T) / T
        w1 = 2.0 * math.pi * tau * self.period_mult

        # 1. Visibly swaying & rustling tree canopy
        wind = 0.60 + 0.40 * math.sin(w1 * 3.0)
        leaf_dx = (
            (
                np.sin(w1 * 2.0 + self.ny * 4.5) * 1.45
                + np.sin(w1 * 5.0 + self.nx * 14.0 + self.ny * 12.0) * 0.75
            )
            * wind
            * self.foliage_mask
        ).astype(np.float32)
        leaf_dy = (
            np.cos(w1 * 4.0 + self.nx * 10.0 + self.ny * 6.0) * 0.50 * wind * self.foliage_mask
        ).astype(np.float32)

        base = self.legacy_rgb if self.legacy_color else self.true_rgb
        rgb = cv2.remap(
            base,
            self.map_x + leaf_dx,
            self.map_y + leaf_dy,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT_101,
        )

        # Dappled sunlight shimmer on lit leaves + breathing golden shop/sunlight glow
        luma_now = compute_luma(rgb)
        dapple = np.sin(w1 * 4.0 + self.nx * 12.0 - self.ny * 8.0) * 0.055
        rgb = np.clip(rgb + (dapple * self.foliage_mask * luma_now)[..., None], 0.0, 1.0)

        glow_pulse = 0.045 * math.sin(w1 * 2.0 + 0.4)
        warm_tint = np.array([1.0, 0.86, 0.62], dtype=np.float32).reshape(1, 1, 3)
        rgb = np.clip(rgb + self.warm_glow_mask[..., None] * warm_tint * glow_pulse, 0.0, 1.0)

        # 2. Composite all cats with optional trunk occlusion, peeking & contact shadows
        for cat in self.cats:
            f_idx = int(tau * cat.cycles_per_loop * len(cat.rgb_frames)) % len(cat.rgb_frames)
            bounce = int(round(cat.hop_amp * (0.5 - 0.5 * math.cos(w1 * cat.bob_freq_mult))))
            sway_c = int(round(cat.sway_amp * math.sin(w1 * 3.0)))

            if cat.peek_x_hidden is not None:
                u = float(np.clip((math.sin(w1 * 2.0 - 0.4) + 0.15) / 0.45, 0.0, 1.0))
                peek = u * u * (3.0 - 2.0 * u)
                x_norm = cat.peek_x_hidden + (cat.x_center - cat.peek_x_hidden) * peek
                x_ctr_col = int(round(self.cols * x_norm)) + sway_c
            else:
                x_ctr_col = int(round(self.cols * cat.x_center)) + sway_c

            y_bot_row = int(round(self.rows * cat.y_bottom)) - bounce
            cy0 = max(0, y_bot_row - cat.rows)
            cy1 = min(self.rows, y_bot_row)
            cx0 = max(0, x_ctr_col - cat.cols // 2)
            cx1 = min(self.cols, cx0 + cat.cols)
            if cy1 <= cy0 or cx1 <= cx0:
                continue

            if cat.draw_shadow:
                sh_cx = x_ctr_col / max(self.cols - 1, 1)
                sh_cy = min(0.985, (y_bot_row + 0.3) / max(self.rows - 1, 1))
                sh_rx = (self.nx - sh_cx) / max(cat.cols / max(self.cols, 1) * 0.48, 1e-3)
                sh_ry = (self.ny - sh_cy) / 0.022
                shadow = np.exp(-(sh_rx * sh_rx + sh_ry * sh_ry) * 1.9) * max(0.15, 0.36 - 0.04 * bounce)
                rgb = np.clip(rgb * (1.0 - shadow[..., None]), 0.0, 1.0)

            src_y0 = cy0 - (y_bot_row - cat.rows)
            src_x0 = cx0 - (x_ctr_col - cat.cols // 2)
            c_rgb = cat.rgb_frames[f_idx][src_y0 : src_y0 + (cy1 - cy0), src_x0 : src_x0 + (cx1 - cx0)]
            c_alpha = cat.alpha_frames[f_idx][src_y0 : src_y0 + (cy1 - cy0), src_x0 : src_x0 + (cx1 - cx0)][..., None]
            if cat.occlude_x_min is not None:
                occ = np.clip((cat.occlude_x_min - self.nx[cy0:cy1, cx0:cx1]) / 0.012, 0.0, 1.0)[..., None]
                c_alpha = c_alpha * occ
            patch = rgb[cy0:cy1, cx0:cx1]
            rgb[cy0:cy1, cx0:cx1] = np.clip(patch * (1.0 - c_alpha) + c_rgb * c_alpha, 0.0, 1.0)

        # Unify street + cats under a gently breathing diagonal golden afternoon sunbeam
        ray_amp = 0.052 + 0.018 * math.sin(w1 * 1.0 + 0.8)
        rgb = np.clip(
            rgb + self.sunbeam[..., None] * np.array([1.0, 0.86, 0.58], dtype=np.float32) * ray_amp,
            0.0,
            1.0,
        )

        # 3. Drifting green/gold leaves falling from canopy + warm dust motes
        for idx, (lx, ly, lvx, lvy, lp, lch) in enumerate(
            zip(self.leaf_x0, self.leaf_y0, self.leaf_vx, self.leaf_vy, self.leaf_phase, self.leaf_chars)
        ):
            age = (tau * self.period_mult + lp / (2.0 * math.pi)) % 1.0
            env = math.sin(math.pi * age)
            if env <= 0.12:
                continue
            lr = int(round((ly + age * lvy) * (self.rows - 1)))
            lc = int(round(((lx + age * lvx + 0.028 * math.sin(w1 * 3.0 + lp)) % 0.96 + 0.02) * (self.cols - 1)))
            if 0 <= lr < self.rows and 0 <= lc < self.cols:
                alpha = 0.35 + 0.55 * env
                col = self.leaf_colors[idx % len(self.leaf_colors)]
                blended = np.clip(rgb[lr, lc] * (1.0 - alpha) + col * alpha, 0.0, 1.0)
                overlay_idx[lr, lc] = self.char_to_idx.get(str(lch), 0)
                overlay_rgb[lr, lc] = (blended * 255.0).astype(np.uint8)

        for mx, my, mvx, mvy, mp, mch in zip(
            self.mote_x0, self.mote_y0, self.mote_vx, self.mote_vy, self.mote_phase, self.mote_chars
        ):
            age = (tau * self.period_mult + mp / (2.0 * math.pi)) % 1.0
            env = math.sin(math.pi * age)
            if env <= 0.15:
                continue
            mr = int(round(((my + age * mvy) % 0.94 + 0.02) * (self.rows - 1)))
            mc = int(round(((mx + age * mvx + 0.015 * math.sin(w1 * 2.0 + mp)) % 0.96 + 0.02) * (self.cols - 1)))
            if 0 <= mr < self.rows and 0 <= mc < self.cols and overlay_idx[mr, mc] < 0:
                alpha = 0.25 + 0.50 * env
                blended = np.clip(rgb[mr, mc] * (1.0 - alpha) + self.mote_color * alpha, 0.0, 1.0)
                overlay_idx[mr, mc] = self.char_to_idx.get(str(mch), 0)
                overlay_rgb[mr, mc] = (blended * 255.0).astype(np.uint8)

        return rgb, compute_luma(rgb)


def _create_scene_and_renderer(args: argparse.Namespace) -> tuple[AsciiRenderer, CatFeedScene]:
    raw_bg_rgb = _load_square_bg(args.bg_path, args.cols)
    rows, cols = raw_bg_rgb.shape[:2]
    renderer = AsciiRenderer(rows, cols, extra_chars=CAT_EXTRA_CHARS)
    scene = CatFeedScene(
        raw_bg_rgb,
        renderer.char_to_idx,
        loop_period=args.seconds,
    )
    return renderer, scene


def run_export(args: argparse.Namespace) -> None:
    """Headless offline H.264 MP4 export for the 1:1 Feed 4-cat ASCII street scene."""
    import os

    os.environ["SDL_VIDEODRIVER"] = "dummy"
    import pygame

    pygame.init()
    renderer, scene = _create_scene_and_renderer(args)
    rows, cols = renderer.rows, renderer.cols
    hud = TerminalHud()
    surface = pygame.Surface((renderer.width_px, renderer.height_px))
    ov_idx = np.full((rows, cols), -1, dtype=np.int32)
    ov_rgb = np.zeros((rows, cols, 3), dtype=np.uint8)

    total_frames = max(1, int(round(args.seconds * args.fps)))
    dt = 1.0 / float(args.fps)
    out_w, out_h = (1080, 1920) if args.reels else (renderer.width_px, renderer.height_px)
    writer = open_mp4_writer(args.export, out_w, out_h, args.fps)

    try:
        for i in range(total_frames):
            t = i * dt
            ov_idx.fill(-1)
            rgb, luma = scene.step(t, ov_idx, ov_rgb)
            frame_rgb = renderer.render_frame(rgb, luma, ov_idx, ov_rgb)
            renderer.blit_to_surface(frame_rgb, surface)
            wind_val = 0.55 + 0.25 * math.sin(2.0 * math.pi * t * scene.period_mult / max(args.seconds, 1e-3))
            hud.draw(
                surface,
                fps=float(args.fps),
                wind=wind_val,
                cloud_speed=1.0,
                particles=38,
                letters=renderer.last_letter_count,
                stats_line=(
                    f"breeze {int(round(wind_val * 100.0)):02d}%  cats {scene.total_cats:02d}  "
                    f"leaves {len(scene.leaf_x0):03d}  letters {renderer.last_letter_count:04d}"
                ),
            )
            out_rgb = pygame.surfarray.array3d(surface).swapaxes(0, 1)
            if args.reels:
                out_rgb = frame_for_vertical(out_rgb)
            writer.write(cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR))
    finally:
        writer.release()
        pygame.quit()

    print(f"Exported Cat Feed MP4: {args.export} ({total_frames} frames @ {args.fps} fps)")


def run_window(args: argparse.Namespace) -> None:
    """Interactive real-time 1:1 pygame window for the animated 4-cat ASCII street scene."""
    import pygame

    pygame.init()
    renderer, scene = _create_scene_and_renderer(args)
    rows, cols = renderer.rows, renderer.cols
    hud = TerminalHud()

    screen = pygame.display.set_mode((renderer.width_px, renderer.height_px))
    pygame.display.set_caption(config.WINDOW_TITLE)
    clock = pygame.time.Clock()
    ov_idx = np.full((rows, cols), -1, dtype=np.int32)
    ov_rgb = np.zeros((rows, cols, 3), dtype=np.uint8)

    paused = False
    running = True
    dirty = True
    sim_time = 0.0
    recorder: cv2.VideoWriter | None = None
    record_path: Path | None = None
    last_frame = np.zeros((renderer.height_px, renderer.width_px, 3), dtype=np.uint8)
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        while running:
            dt = min(clock.tick(args.fps) / 1000.0, 0.1)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_c:
                        scene.legacy_color = not scene.legacy_color
                        dirty = True
                    elif event.key == pygame.K_h:
                        hud.visible = not hud.visible
                    elif event.key == pygame.K_s:
                        shot_path = config.OUTPUT_DIR / f"cat_feed_{timestamp()}.png"
                        pygame.image.save(screen, str(shot_path))
                        print(f"Saved screenshot: {shot_path}")
                    elif event.key == pygame.K_r:
                        if recorder is None:
                            record_path = config.OUTPUT_DIR / f"cat_feed_{timestamp()}.mp4"
                            recorder = open_mp4_writer(
                                record_path, renderer.width_px, renderer.height_px, args.fps
                            )
                            print(f"Recording started: {record_path}")
                        else:
                            recorder.release()
                            recorder = None
                            print(f"Recording saved: {record_path}")

            if not paused or dirty:
                if not paused:
                    sim_time += dt
                ov_idx.fill(-1)
                rgb, luma = scene.step(sim_time, ov_idx, ov_rgb)
                last_frame = renderer.render_frame(
                    rgb, luma, ov_idx, ov_rgb, legacy_mode=scene.legacy_color
                )
                dirty = False

            renderer.blit_to_surface(last_frame, screen)
            wind_val = 0.55 + 0.25 * math.sin(2.0 * math.pi * sim_time * scene.period_mult / scene.loop_period)
            hud.draw(
                screen,
                fps=clock.get_fps(),
                wind=wind_val,
                cloud_speed=1.0,
                particles=38,
                letters=renderer.last_letter_count,
                paused=paused,
                recording=recorder is not None,
                legacy_color=scene.legacy_color,
                stats_line=(
                    f"breeze {int(round(wind_val * 100.0)):02d}%  cats {scene.total_cats:02d}  "
                    f"leaves {len(scene.leaf_x0):03d}  letters {renderer.last_letter_count:04d}"
                ),
            )
            pygame.display.flip()

            if recorder is not None:
                rec_rgb = pygame.surfarray.array3d(screen).swapaxes(0, 1)
                recorder.write(cv2.cvtColor(rec_rgb, cv2.COLOR_RGB2BGR))
    finally:
        if recorder is not None:
            recorder.release()
            print(f"Recording saved: {record_path}")
        pygame.quit()


def main() -> None:
    args = parse_args()
    if args.export is not None:
        run_export(args)
    else:
        run_window(args)


if __name__ == "__main__":
    main()
