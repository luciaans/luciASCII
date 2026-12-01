"""Entry point for lucians-ascii-motion real-time ASCII art animation."""

from __future__ import annotations

import argparse
from datetime import datetime
import math
import os
from pathlib import Path
import shutil
import sys
import time
import cv2
import numpy as np
from PIL import Image

import config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Real-time colored ASCII motion from reference photo.")
    parser.add_argument("--image", type=Path, default=config.REFERENCE_IMAGE, help="Reference image path.")
    parser.add_argument("--cols", type=int, default=None, help="Grid width in columns.")
    parser.add_argument("--fps", type=int, default=config.DEFAULT_FPS, help="Target frames per second.")
    parser.add_argument("--ramp", type=str, default=config.DEFAULT_RAMP, help="Brightness character ramp.")
    parser.add_argument("--export", type=Path, default=None, help="Headless export path (.mp4 or .gif).")
    parser.add_argument("--seconds", type=float, default=config.EXPORT_DEFAULT_SECONDS, help="Export duration in seconds.")
    parser.add_argument("--gif", action="store_true", help="Export animated GIF (headless).")
    parser.add_argument("--loop", action="store_true", help="Export a mathematically seamless loop.")
    parser.add_argument("--reels", action="store_true", help="Frame exported video on a 1080x1920 vertical IG Reels canvas.")
    parser.add_argument("--terminal", action="store_true", help="Render live true-color ANSI animation in the terminal.")
    return parser.parse_args()


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _open_mp4_writer(path: Path, width: int, height: int, fps: int) -> cv2.VideoWriter:
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        writer = cv2.VideoWriter(
            str(path),
            cv2.CAP_MSMF,
            cv2.VideoWriter_fourcc(*"H264"),
            float(fps),
            (width, height),
        )
        if writer.isOpened():
            return writer
        writer.release()
    fourcc = cv2.VideoWriter_fourcc(*config.MP4_FOURCC)
    writer = cv2.VideoWriter(str(path), fourcc, float(fps), (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"Failed to open video writer for {path}")
    return writer


def _frame_for_reels(frame_rgb: np.ndarray) -> np.ndarray:
    """Center square/landscape frame onto a 1080x1920 dark IG Reels canvas."""
    fh, fw = frame_rgb.shape[:2]
    target_w, target_h = 1080, 1920
    if fw != target_w or fh > target_h:
        scale = min(target_w / max(fw, 1), target_h / max(fh, 1))
        nw = max(1, int(round(fw * scale)))
        nh = max(1, int(round(fh * scale)))
        interp = (
            cv2.INTER_NEAREST
            if (scale >= 1.0 and abs(scale - round(scale)) < 1e-6)
            else (cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LANCZOS4)
        )
        frame_rgb = cv2.resize(frame_rgb, (nw, nh), interpolation=interp)
        fh, fw = frame_rgb.shape[:2]
    canvas = np.full((target_h, target_w, 3), config.BG_COLOR, dtype=np.uint8)
    y0 = (target_h - fh) // 2
    x0 = (target_w - fw) // 2
    canvas[y0 : y0 + fh, x0 : x0 + fw] = frame_rgb
    return canvas


def _save_gif(frames_rgb: list[np.ndarray], path: Path, fps: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = max(20, int(round(1000.0 / max(fps, 1))))
    pil_frames = [Image.fromarray(f).quantize(colors=128, method=Image.Quantize.FASTOCTREE) for f in frames_rgb]
    pil_frames[0].save(
        path,
        save_all=True,
        append_images=pil_frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
    )


def run_export(args: argparse.Namespace) -> None:
    """Headless offline export to MP4 and/or GIF without opening a window."""
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    import pygame
    from src.renderer import AsciiRenderer, load_reference_grid, preprocess_true_color
    from src.masks import load_masks
    from src.effects import MotionEngine
    from src.particles import ParticleSystem
    from src.hud import TerminalHud

    pygame.init()
    cols = args.cols or config.DEFAULT_COLS
    raw_rgb, _ = load_reference_grid(args.image, cols)
    rows, cols = raw_rgb.shape[:2]
    masks = load_masks(raw_rgb)
    true_rgb = preprocess_true_color(raw_rgb, masks["sky"], masks["figure"])
    renderer = AsciiRenderer(rows, cols, ramp=args.ramp)

    total_frames = max(1, int(round(args.seconds * args.fps)))
    dt = 1.0 / float(args.fps)
    period = total_frames * dt

    engine = MotionEngine(
        true_rgb,
        masks,
        renderer.char_to_idx,
        loop_period=period if args.loop else None,
    )
    p_indices = [renderer.char_to_idx[c] for c in config.PARTICLE_CHARS]
    particles = ParticleSystem(rows, cols, p_indices)
    hud = TerminalHud()

    surface = pygame.Surface((renderer.width_px, renderer.height_px))
    ov_idx = np.full((rows, cols), -1, dtype=np.int32)
    ov_rgb = np.zeros((rows, cols, 3), dtype=np.uint8)

    mp4_path: Path | None = None
    gif_path: Path | None = None
    if args.export is not None:
        if args.export.suffix.lower() == ".gif":
            gif_path = args.export
        else:
            mp4_path = args.export
            if args.gif:
                gif_path = args.export.with_suffix(".gif")
    elif args.gif:
        gif_path = config.OUTPUT_DIR / f"lucians_{_timestamp()}.gif"

    out_w, out_h = (1080, 1920) if args.reels else (renderer.width_px, renderer.height_px)
    writer = (
        _open_mp4_writer(mp4_path, out_w, out_h, args.fps)
        if mp4_path is not None
        else None
    )
    gif_frames: list[np.ndarray] = []
    gif_stride = max(1, int(round(args.fps / config.GIF_MAX_FPS)))

    try:
        if args.loop:
            from src.renderer import compute_luma

            overlap = max(1, min(total_frames // 2, int(round(3.0 * args.fps))))
            rgb_buf: list[np.ndarray] = []
            winds: list[float] = []
            for k in range(total_frames + overlap):
                rgb_k, _ = engine.step(dt, k * dt, ov_idx, ov_rgb, draw_plane=False)
                rgb_buf.append(rgb_k)
                winds.append(engine.wind)

            rgb_loop: list[np.ndarray] = []
            for k in range(total_frames):
                if k < overlap:
                    w = 0.5 - 0.5 * math.cos(math.pi * k / overlap)
                    blended = np.clip(rgb_buf[total_frames + k] * (1.0 - w) + rgb_buf[k] * w, 0.0, 1.0)
                    rgb_loop.append(blended.astype(np.float32))
                else:
                    rgb_loop.append(rgb_buf[k])

            for i in range(total_frames):
                t = i * dt
                rgb = rgb_loop[i]
                luma = compute_luma(rgb)
                dark_weight = np.clip(
                    (config.GRAIN_LUMA_THRESHOLD - luma) / max(config.GRAIN_LUMA_THRESHOLD, 1e-4),
                    0.0,
                    1.0,
                )
                grain = engine.rng.uniform(-1.0, 1.0, size=(rows, cols)).astype(np.float32)
                luma = np.clip(luma + grain * config.GRAIN_STRENGTH * dark_weight, 0.0, 1.0)

                ov_idx.fill(-1)
                engine.stamp_loop_plane(t, ov_idx, ov_rgb)
                particles.stamp_loop(t, period, ov_idx, ov_rgb, rgb)
                frame_rgb = renderer.render_frame(rgb, luma, ov_idx, ov_rgb)
                renderer.blit_to_surface(frame_rgb, surface)
                hud.draw(
                    surface,
                    fps=float(args.fps),
                    wind=winds[i],
                    cloud_speed=engine.cloud_speed,
                    particles=particles.count,
                    letters=renderer.last_letter_count,
                )
                out_rgb = pygame.surfarray.array3d(surface).swapaxes(0, 1)
                if args.reels:
                    out_rgb = _frame_for_reels(out_rgb)
                if writer is not None:
                    writer.write(cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR))
                if gif_path is not None and (i % gif_stride == 0):
                    gif_frames.append(out_rgb)
        else:
            for i in range(total_frames):
                t = i * dt
                ov_idx.fill(-1)
                rgb, luma = engine.step(dt, t, ov_idx, ov_rgb)
                particles.step(dt, t, engine.wind)
                particles.stamp(t, ov_idx, ov_rgb, rgb)
                frame_rgb = renderer.render_frame(rgb, luma, ov_idx, ov_rgb)
                renderer.blit_to_surface(frame_rgb, surface)
                hud.draw(
                    surface,
                    fps=float(args.fps),
                    wind=engine.wind,
                    cloud_speed=engine.cloud_speed,
                    particles=particles.count,
                    letters=renderer.last_letter_count,
                )
                out_rgb = pygame.surfarray.array3d(surface).swapaxes(0, 1)
                if args.reels:
                    out_rgb = _frame_for_reels(out_rgb)
                if writer is not None:
                    writer.write(cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR))
                if gif_path is not None and (i % gif_stride == 0):
                    gif_frames.append(out_rgb)
    finally:
        if writer is not None:
            writer.release()
        pygame.quit()

    if mp4_path is not None:
        print(f"Exported MP4: {mp4_path} ({total_frames} frames @ {args.fps} fps)")
    if gif_path is not None and gif_frames:
        gif_fps = max(1, args.fps // gif_stride)
        _save_gif(gif_frames, gif_path, gif_fps)
        print(f"Exported GIF: {gif_path} ({len(gif_frames)} frames @ {gif_fps} fps)")


def run_window(args: argparse.Namespace) -> None:
    """Interactive real-time pygame window with keyboard controls."""
    import pygame
    from src.renderer import AsciiRenderer, load_reference_grid, preprocess_true_color
    from src.masks import build_mask_debug_grid, load_masks
    from src.effects import MotionEngine
    from src.particles import ParticleSystem
    from src.hud import TerminalHud

    pygame.init()
    cols = args.cols or config.DEFAULT_COLS
    raw_rgb, legacy_rgb = load_reference_grid(args.image, cols)
    rows, cols = raw_rgb.shape[:2]
    masks = load_masks(raw_rgb)
    true_rgb = preprocess_true_color(raw_rgb, masks["sky"], masks["figure"])
    renderer = AsciiRenderer(rows, cols, ramp=args.ramp)
    engine = MotionEngine(true_rgb, masks, renderer.char_to_idx)
    p_indices = [renderer.char_to_idx[c] for c in config.PARTICLE_CHARS]
    particles = ParticleSystem(rows, cols, p_indices)
    hud = TerminalHud()
    mask_debug_grid = build_mask_debug_grid(true_rgb, masks)

    screen = pygame.display.set_mode((renderer.width_px, renderer.height_px))
    pygame.display.set_caption(config.WINDOW_TITLE)
    clock = pygame.time.Clock()

    ov_idx = np.full((rows, cols), -1, dtype=np.int32)
    ov_rgb = np.zeros((rows, cols, 3), dtype=np.uint8)

    paused = False
    mask_debug = False
    legacy_color = False
    running = True
    sim_time = 0.0
    recorder: cv2.VideoWriter | None = None
    record_path: Path | None = None
    last_frame = renderer.render_frame(true_rgb)

    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        while running:
            dt = clock.tick(args.fps) / 1000.0
            dt = min(dt, 0.1)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_UP:
                        engine.set_cloud_speed(engine.cloud_speed + config.CLOUD_SPEED_STEP)
                    elif event.key == pygame.K_DOWN:
                        engine.set_cloud_speed(engine.cloud_speed - config.CLOUD_SPEED_STEP)
                    elif event.key == pygame.K_RIGHT:
                        particles.set_count(particles.count + config.PARTICLE_COUNT_STEP)
                    elif event.key == pygame.K_LEFT:
                        particles.set_count(particles.count - config.PARTICLE_COUNT_STEP)
                    elif event.key == pygame.K_m:
                        mask_debug = not mask_debug
                    elif event.key == pygame.K_c:
                        legacy_color = not legacy_color
                        engine.set_base_rgb(legacy_rgb if legacy_color else true_rgb)
                    elif event.key == pygame.K_h:
                        hud.visible = not hud.visible
                    elif event.key == pygame.K_s:
                        shot_path = config.OUTPUT_DIR / f"screenshot_{_timestamp()}.png"
                        pygame.image.save(screen, str(shot_path))
                        print(f"Saved screenshot: {shot_path}")
                    elif event.key == pygame.K_r:
                        if recorder is None:
                            record_path = config.OUTPUT_DIR / f"recording_{_timestamp()}.mp4"
                            recorder = _open_mp4_writer(
                                record_path, renderer.width_px, renderer.height_px, args.fps
                            )
                            print(f"Recording started: {record_path}")
                        else:
                            recorder.release()
                            recorder = None
                            print(f"Recording saved: {record_path}")

            if mask_debug:
                last_frame = renderer.render_frame(mask_debug_grid, apply_vignette=False)
            elif not paused:
                sim_time += dt
                ov_idx.fill(-1)
                rgb, luma = engine.step(dt, sim_time, ov_idx, ov_rgb)
                particles.step(dt, sim_time, engine.wind)
                particles.stamp(sim_time, ov_idx, ov_rgb, rgb)
                last_frame = renderer.render_frame(
                    rgb, luma, ov_idx, ov_rgb, legacy_mode=legacy_color
                )

            renderer.blit_to_surface(last_frame, screen)
            hud.draw(
                screen,
                fps=clock.get_fps(),
                wind=engine.wind,
                cloud_speed=engine.cloud_speed,
                particles=particles.count,
                letters=renderer.last_letter_count,
                paused=paused,
                recording=recorder is not None,
                mask_debug=mask_debug,
                legacy_color=legacy_color,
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


def _format_ansi_frame(
    rgb: np.ndarray,
    luma: np.ndarray | None,
    vignette: np.ndarray,
    chars: list[str],
    ramp_indices: np.ndarray,
    legacy_indices: np.ndarray,
    overlay_idx: np.ndarray | None = None,
    overlay_rgb: np.ndarray | None = None,
    legacy_mode: bool = False,
    apply_vignette: bool = True,
    bayer: np.ndarray | None = None,
) -> str:
    """Format (rows, cols, 3) float32 grid into a 24-bit true-color ANSI frame string."""
    from src.renderer import AsciiRenderer, compute_luma

    grid_rgb = rgb * vignette[..., None] if apply_vignette else rgb
    grid_luma = compute_luma(grid_rgb) if luma is None else (
        luma * vignette if apply_vignette else luma
    )

    if legacy_mode:
        r_idx = np.clip(
            (grid_luma * (len(legacy_indices) - 1) + 0.5).astype(np.int32),
            0,
            len(legacy_indices) - 1,
        )
        char_idx = legacy_indices[r_idx]
        fg_grid = np.clip(grid_rgb * 255.0, 0.0, 255.0).astype(np.uint8)
        bg_grid = np.broadcast_to(np.array(config.BG_COLOR, dtype=np.uint8), fg_grid.shape).copy()
    else:
        grad = AsciiRenderer._local_gradient_mag(grid_luma)
        dither = (
            bayer * (config.DITHER_STRENGTH / max(len(ramp_indices) - 1, 1))
            if bayer is not None
            else 0.0
        )
        tone = np.clip(grid_luma + grad * config.TEXTURE_WEIGHT + dither, 0.0, 1.0)
        r_idx = np.clip(
            (tone * (len(ramp_indices) - 1) + 0.5).astype(np.int32),
            0,
            len(ramp_indices) - 1,
        )
        char_idx = ramp_indices[r_idx]
        fg_grid = np.clip(grid_rgb * (config.FG_BOOST * 255.0), 0.0, 255.0).astype(np.uint8)
        bg_grid = np.clip(grid_rgb * (config.BG_DIM * 255.0), 0.0, 255.0).astype(np.uint8)

    if overlay_idx is not None and overlay_rgb is not None:
        mask = overlay_idx >= 0
        if np.any(mask):
            char_idx[mask] = overlay_idx[mask]
            fg_grid[mask] = overlay_rgb[mask]

    idx_rows = char_idx.tolist()
    fg_rows = fg_grid.tolist()
    bg_rows = bg_grid.tolist()

    lines: list[str] = []
    for row_idx, row_fg, row_bg in zip(idx_rows, fg_rows, bg_rows):
        parts: list[str] = []
        prev_color: tuple[int, int, int, int, int, int] | None = None
        for ci, (fr, fg, fb), (br, bg, bb) in zip(row_idx, row_fg, row_bg):
            color = (fr, fg, fb, br, bg, bb)
            if color != prev_color:
                parts.append(f"\x1b[38;2;{fr};{fg};{fb};48;2;{br};{bg};{bb}m")
                prev_color = color
            parts.append(chars[ci])
        lines.append("".join(parts))
    return "\x1b[H" + "\x1b[0m\n".join(lines) + "\x1b[0m"


def run_terminal(args: argparse.Namespace) -> None:
    """Render live 24-bit true-color ASCII animation directly inside a terminal."""
    from src.renderer import (
        load_reference_grid,
        make_bayer_dither,
        make_vignette,
        preprocess_true_color,
    )
    from src.masks import build_mask_debug_grid, load_masks
    from src.effects import MotionEngine
    from src.particles import ParticleSystem

    try:
        import msvcrt
    except ImportError:
        msvcrt = None

    term_cols, term_rows = shutil.get_terminal_size((120, 40))
    max_rows = max(8, term_rows - 1)
    max_cols = max(20, term_cols)
    if args.cols is not None:
        cols = args.cols
    else:
        with Image.open(args.image) as img:
            img_w, img_h = img.size
        # shortcut: grid sized once from startup terminal dimensions; upgrade to SIGWINCH/resize handling if resizing mid-run
        fit_cols = int((max_rows - 0.5) * (img_w / img_h) * (config.CELL_H / config.CELL_W))
        cols = max(20, min(max_cols, fit_cols))

    raw_rgb, legacy_rgb = load_reference_grid(args.image, cols)
    rows, cols = raw_rgb.shape[:2]
    masks = load_masks(raw_rgb)
    true_rgb = preprocess_true_color(raw_rgb, masks["sky"], masks["figure"])

    ramp = args.ramp if len(args.ramp) >= 2 else config.DEFAULT_RAMP
    chars: list[str] = []
    char_to_idx: dict[str, int] = {}
    for ch in list(ramp) + list(config.LEGACY_RAMP) + list(config.PARTICLE_CHARS + (">", "+", "-", "*")):
        if ch not in char_to_idx:
            char_to_idx[ch] = len(chars)
            chars.append(ch)
    ramp_indices = np.array([char_to_idx[c] for c in ramp], dtype=np.int32)
    legacy_indices = np.array([char_to_idx[c] for c in config.LEGACY_RAMP], dtype=np.int32)
    vignette = make_vignette(rows, cols)
    bayer = make_bayer_dither(rows, cols)

    engine = MotionEngine(true_rgb, masks, char_to_idx)
    p_indices = [char_to_idx[c] for c in config.PARTICLE_CHARS]
    particles = ParticleSystem(rows, cols, p_indices)
    mask_debug_grid = build_mask_debug_grid(true_rgb, masks)

    ov_idx = np.full((rows, cols), -1, dtype=np.int32)
    ov_rgb = np.zeros((rows, cols, 3), dtype=np.uint8)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    paused = False
    mask_debug = False
    legacy_color = False
    running = True
    dirty = True
    sim_time = 0.0
    target_dt = 1.0 / max(args.fps, 1)
    last_t = time.perf_counter()
    fps_ema = float(args.fps)
    last_rgb = true_rgb
    last_luma: np.ndarray | None = None
    last_frame = ""

    sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[2J")
    sys.stdout.flush()

    try:
        while running:
            frame_start = time.perf_counter()
            dt = min(frame_start - last_t, 0.1)
            last_t = frame_start
            if dt > 0.0:
                fps_ema = 0.9 * fps_ema + 0.1 * (1.0 / dt)

            if msvcrt is not None:
                while msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        if msvcrt.kbhit():
                            msvcrt.getwch()
                        continue
                    if ch in ("q", "Q", "\x1b", "\x03"):
                        running = False
                        break
                    elif ch == " ":
                        paused = not paused
                        dirty = True
                    elif ch in ("c", "C"):
                        legacy_color = not legacy_color
                        engine.set_base_rgb(legacy_rgb if legacy_color else true_rgb)
                        if not mask_debug:
                            last_rgb = legacy_rgb if legacy_color else true_rgb
                            last_luma = None
                        dirty = True
                    elif ch in ("m", "M"):
                        mask_debug = not mask_debug
                        dirty = True
                    elif ch in ("+", "="):
                        engine.set_cloud_speed(engine.cloud_speed + config.CLOUD_SPEED_STEP)
                        dirty = True
                    elif ch in ("-", "_"):
                        engine.set_cloud_speed(engine.cloud_speed - config.CLOUD_SPEED_STEP)
                        dirty = True

            if not running:
                break

            if mask_debug and dirty:
                last_frame = _format_ansi_frame(
                    mask_debug_grid,
                    None,
                    vignette,
                    chars,
                    ramp_indices,
                    legacy_indices,
                    apply_vignette=False,
                )
                dirty = False
            elif not mask_debug and (not paused or dirty):
                if not paused:
                    sim_time += dt
                    ov_idx.fill(-1)
                    last_rgb, last_luma = engine.step(dt, sim_time, ov_idx, ov_rgb)
                    particles.step(dt, sim_time, engine.wind)
                    particles.stamp(sim_time, ov_idx, ov_rgb, last_rgb)
                last_frame = _format_ansi_frame(
                    last_rgb,
                    last_luma,
                    vignette,
                    chars,
                    ramp_indices,
                    legacy_indices,
                    ov_idx,
                    ov_rgb,
                    legacy_mode=legacy_color,
                    bayer=bayer,
                )
                dirty = False

            wind_pct = int(round(engine.wind * 100.0))
            cloud_pct = int(round((engine.cloud_speed / max(config.CLOUD_SPEED_MAX, 1e-4)) * 100.0))
            tags = " [PAUSED]" if paused else ""
            if mask_debug:
                tags += " [MASKS]"
            if legacy_color:
                tags += " [LEGACY]"
            status = (
                f"{config.HUD_HANDLE} | {fps_ema:4.1f} FPS | "
                f"wind {wind_pct:02d}% clouds {cloud_pct:02d}%{tags} | "
                f"SPACE pause C color M masks +/- speed Q quit"
            )[:term_cols]

            sys.stdout.write(f"{last_frame}\n\x1b[0m{status}\x1b[K")
            sys.stdout.flush()

            elapsed = time.perf_counter() - frame_start
            if elapsed < target_dt:
                time.sleep(target_dt - elapsed)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()


def main() -> None:
    args = parse_args()
    if args.terminal:
        run_terminal(args)
    elif args.export is not None or args.gif:
        run_export(args)
    else:
        run_window(args)


if __name__ == "__main__":
    main()
