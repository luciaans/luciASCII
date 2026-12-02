"""Minimal transparent terminal-style monospace HUD overlay."""

from __future__ import annotations

import pygame

from engine import config


class TerminalHud:
    """Renders compact transparent monospace telemetry in screen corners."""

    def __init__(self) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.font = pygame.font.SysFont(config.FONT_NAME, config.HUD_FONT_SIZE)
        self.visible: bool = True

    def _draw_box(
        self,
        surface: pygame.Surface,
        lines: list[tuple[str, tuple[int, int, int]]],
        anchor: str,
    ) -> None:
        rendered = [self.font.render(text, True, color) for text, color in lines]
        box_w = max(s.get_width() for s in rendered) + config.HUD_PADDING * 2
        box_h = (
            sum(s.get_height() for s in rendered)
            + config.HUD_LINE_GAP * (len(rendered) - 1)
            + config.HUD_PADDING * 2
        )

        panel = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        panel.fill((*config.HUD_BG_COLOR, config.HUD_BG_ALPHA))

        y = config.HUD_PADDING
        for surf in rendered:
            panel.blit(surf, (config.HUD_PADDING, y))
            y += surf.get_height() + config.HUD_LINE_GAP

        sw, sh = surface.get_size()
        margin = config.HUD_PADDING
        if anchor == "topright":
            pos = (sw - box_w - margin, margin)
        else:
            pos = (margin, sh - box_h - margin)
        surface.blit(panel, pos)

    def draw(
        self,
        surface: pygame.Surface,
        fps: float,
        wind: float,
        cloud_speed: float,
        particles: int,
        letters: int,
        paused: bool = False,
        recording: bool = False,
        mask_debug: bool = False,
        legacy_color: bool = False,
        stats_line: str | None = None,
    ) -> None:
        """Draw top-right FPS badge and bottom-left status lines when visible."""
        if not self.visible:
            return

        status_tags: list[str] = []
        if paused:
            status_tags.append("PAUSED")
        if mask_debug:
            status_tags.append("MASKS")
        if legacy_color:
            status_tags.append("LEGACY")
        fps_text = f"{fps:4.1f} FPS" + (f"  [{' '.join(status_tags)}]" if status_tags else "")
        top_lines: list[tuple[str, tuple[int, int, int]]] = [(fps_text, config.HUD_TEXT_COLOR)]
        if recording:
            top_lines.append(("● REC", config.HUD_REC_COLOR))
        self._draw_box(surface, top_lines, anchor="topright")

        if stats_line is None:
            wind_pct = int(round(wind * 100.0))
            cloud_pct = int(round((cloud_speed / max(config.CLOUD_SPEED_MAX, 1e-4)) * 100.0))
            stats_line = (
                f"wind {wind_pct:02d}%  clouds {cloud_pct:02d}%  "
                f"particles {particles:03d}  letters {letters:04d}"
            )
        bottom_lines = [
            (config.HUD_HANDLE, config.HUD_ACCENT_COLOR),
            (stats_line, config.HUD_TEXT_COLOR),
        ]
        self._draw_box(surface, bottom_lines, anchor="bottomleft")
