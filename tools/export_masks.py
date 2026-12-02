"""Export auto-generated masks to assets/sunset_meadow/masks/<name>.png for manual editing."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import numpy as np
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from engine import config
from engine.masks import generate_auto_masks


def export_masks(image_path: Path, out_dir: Path) -> None:
    """Generate and save full-resolution grayscale PNG masks."""
    img = Image.open(image_path).convert("RGB")
    raw_rgb = np.asarray(img, dtype=np.float32) / 255.0
    # Scale blur sigma from cell units to full image resolution
    sigma_px = config.MASK_BLUR_SIGMA * (img.width / config.DEFAULT_COLS)
    masks = generate_auto_masks(raw_rgb, blur_sigma=sigma_px)

    out_dir.mkdir(parents=True, exist_ok=True)
    for name, mask in masks.items():
        path = out_dir / f"{name}.png"
        Image.fromarray((mask * 255.0).clip(0, 255).astype(np.uint8), mode="L").save(path)
        cov = float(mask.mean() * 100.0)
        print(f"Saved {path} (coverage {cov:.1f}%)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Export automatic motion masks as PNGs.")
    parser.add_argument("--image", type=Path, default=config.REFERENCE_IMAGE, help="Reference image path.")
    parser.add_argument("--out", type=Path, default=config.MASKS_DIR, help="Output directory for masks.")
    args = parser.parse_args()
    export_masks(args.image, args.out)


if __name__ == "__main__":
    main()
