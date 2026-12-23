"""Menu screens."""

from typing import TYPE_CHECKING

import pygame

from ..round import MAX_PLAYERS
from .config import GOLD, GREY, TEXT_COLOR
from .layout import Layout


class MenuViewMixin:
    """Drawing of the setup and single-player menus."""

    # Provided by Game, declared here for type checkers.
    L: Layout
    mat: pygame.Surface
    font: pygame.font.Font
    font_big: pygame.font.Font
    font_title: pygame.font.Font
    state: str
    num_human_players: int
    num_bots: int

    if TYPE_CHECKING:
        def _text(self, screen: pygame.Surface, font: pygame.font.Font, text: str,
                  color: tuple[int, int, int], center: tuple[int, int]) -> None:
            """Draw centred text (implemented by Game)."""

    def _draw_menu(self, screen: pygame.Surface) -> None:
        """Draw the setup menu or the single-player menu."""
        L = self.L
        screen.blit(self.mat, (0, 0))
        self._text(screen, self.font_title, "Blackjack", GOLD, (L.center_x, L.menu_title_y))
        if self.state == "setup":
            self._text(screen, self.font, "Configure your table", TEXT_COLOR, (L.center_x, L.menu_sub_y))
            scale = L.scale
            self._text(screen, self.font, "Human players", TEXT_COLOR, (L.center_x, round(370 * scale)))
            self._text(screen, self.font_big, str(self.num_human_players), GOLD, (L.center_x, round(429 * scale)))
            self._text(screen, self.font, "Algorithmic bots", TEXT_COLOR, (L.center_x, round(465 * scale)))
            self._text(screen, self.font_big, str(self.num_bots), GOLD, (L.center_x, round(524 * scale)))
            total = self.num_human_players + self.num_bots
            self._text(screen, self.font, f"Total seats: {total}/{MAX_PLAYERS}", GREY, (L.center_x, round(590 * scale)))
            self._text(screen, self.font, "At least one human; four seats maximum", GREY,
                       (L.center_x, round(630 * scale)))
        else:
            self._text(screen, self.font, "Choose single-player mode", TEXT_COLOR, (L.center_x, L.menu_sub_y))
            self._text(screen, self.font, "Press 1 for standard, 2 for probability hints", GREY,
                       (L.center_x, L.menu_hint_y))
