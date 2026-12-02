"""Shared headless MP4/GIF export and framing helpers."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

from engine import config


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def open_mp4_writer(path: Path, width: int, height: int, fps: int) -> cv2.VideoWriter:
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


def frame_for_vertical(frame_rgb: np.ndarray) -> np.ndarray:
    """Center square/landscape frame onto a 1080x1920 dark vertical canvas."""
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


def save_gif(frames_rgb: list[np.ndarray], path: Path, fps: int) -> None:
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
