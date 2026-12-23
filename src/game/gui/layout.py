"""Screen geometry and window scaling."""

import os

import pygame

from .config import DESIGN_H, DESIGN_W


class Layout:
    """
    Every pixel size in one place, scaled from the DESIGN_W x DESIGN_H design by a single factor,
    so the game looks the same on a 1080p laptop and a 2560x1600 monitor.
    """

    def __init__(self, scale: float) -> None:
        """Compute all pixel sizes for the given scale."""
        def s(value: float) -> int:
            """Scale a design size to pixels, at least 1."""
            return max(1, round(value * scale))

        self.scale: float = scale
        self.width, self.height = s(DESIGN_W), s(DESIGN_H)
        self.window: tuple[int, int] = (self.width, self.height)
        self.center_x: int = self.width // 2

        self.card_size: tuple[int, int] = (s(90), s(126))
        self.card_w, self.card_h = self.card_size
        self.card_step: int = s(72)
        self.card_radius: int = s(8)
        self.shadow_dx, self.shadow_dy = s(3), s(5)
        self.deck_pos: tuple[int, int] = (self.width - s(150), s(40))
        self.stack_offset: int = s(2)

        self.dealer_label_y: int = s(36)
        self.dealer_y: int = s(72)
        self.dealer_max_width: int = s(900)

        self.panel_y: int = s(290)
        self.panel_h: int = s(280)
        self.panel_max_w: int = s(380)
        self.panel_margin: int = s(24)
        self.panel_pad: int = s(14)
        self.panel_radius: int = s(14)
        self.panel_border: int = s(3)
        self.name_dy: int = s(26)
        self.cards_dy: int = s(54)
        self.total_dy: int = s(26)
        self.result_dy: int = s(68)

        self.status_y: int = s(612)
        self.button_y: int = s(668)
        self.button_w, self.button_h, self.button_gap = s(170), s(58), s(24)
        self.button_radius: int = s(8)
        self.button_depth: int = s(4)
        self.button_press: int = s(2)

        self.menu_title_y, self.menu_sub_y, self.menu_hint_y = s(240), s(340), s(510)
        self.menu_button_y: int = s(400)
        self.menu_button_w, self.menu_button_h, self.menu_button_gap = s(200), s(70), s(36)

        self.font_size, self.font_big_size, self.font_title_size = s(24), s(34), s(76)

    def hand_positions(self, count: int, center_x: int, max_width: int) -> list[int]:
        """Left x of each card, shrinking the spacing so the row fits in max_width."""
        step = self.card_step
        if count > 1 and step * (count - 1) + self.card_w > max_width:
            step = max(1, (max_width - self.card_w) // (count - 1))
        start_x = center_x - (step * (count - 1) + self.card_w) // 2
        return [start_x + i * step for i in range(count)]


def choose_scale() -> float:
    """Largest scale at which the window fits the desktop (BLACKJACK_SCALE overrides it)."""
    override = os.environ.get("BLACKJACK_SCALE")
    if override:
        return float(override)
    info = pygame.display.Info()
    scale = min(info.current_w * 0.92 / DESIGN_W, info.current_h * 0.88 / DESIGN_H)
    return max(0.6, min(scale, 2.0))
