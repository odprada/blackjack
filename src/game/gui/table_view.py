"""Table screen."""

from typing import TYPE_CHECKING

import pygame

from ...classes.hand import Hand
from ..probability_engine import Advice
from ..round import TARGET, Round
from ..seat import Seat
from .config import (
    DEAL_MS,
    FLIP_MS,
    FONT_NAMES,
    GOLD,
    GREY,
    OUTCOME_COLORS,
    TEXT_COLOR,
)
from .layout import Layout


def ease_out(t: float) -> float:
    """Cubic ease-out curve for animation progress between 0 and 1."""
    return 1 - (1 - t) ** 3


def hand_label(hand: Hand) -> str:
    """Return the text shown under a hand."""
    if hand.is_blackjack:
        return "Blackjack"
    if hand.value > TARGET:
        return f"{hand.value} Bust"
    return f"{'Soft ' if hand.is_soft else ''}{hand.value}"


class TableViewMixin:
    """Drawing of the table: hands, seat panels, probability hints and status."""

    # Provided by Game, declared here for type checkers.
    L: Layout
    mats: dict[int, pygame.Surface]
    fronts: dict[str, pygame.Surface]
    back: pygame.Surface
    shadow: pygame.Surface
    font: pygame.font.Font
    font_big: pygame.font.Font
    round: Round | None
    advice: Advice | None
    probability_hints: bool
    appear: dict[object, int]
    reveal_at: int | None
    finished: bool

    if TYPE_CHECKING:
        @staticmethod
        def is_bot_seat(seat: Seat | None) -> bool:
            """Tell whether a seat is a bot (implemented by RoundFlowMixin)."""
            ...

        def _text(self, screen: pygame.Surface, font: pygame.font.Font, text: str,
                  color: tuple[int, int, int], center: tuple[int, int]) -> None:
            """Draw centred text (implemented by Game)."""

    def _draw_hand(self, screen: pygame.Surface, hand: Hand, y: int, center_x: int, max_width: int, now: int, hide_second: bool = False, flip_t: float | None = None) -> None:
        """Draw a hand, including the dealing and card-flip animations."""
        L = self.L
        xs = L.hand_positions(len(hand.cards), center_x, max_width)
        for i, (card, x) in enumerate(zip(hand.cards, xs)):
            started = self.appear.setdefault(card, now)
            t = (now - started) / DEAL_MS
            if t < 0:
                continue
            e = ease_out(min(t, 1))
            px = L.deck_pos[0] + (x - L.deck_pos[0]) * e
            py = L.deck_pos[1] + (y - L.deck_pos[1]) * e

            front = self.fronts[f"{card.rank}{card.suit}"]
            image = front
            if i == 1 and hide_second:
                image = self.back
            elif i == 1 and flip_t is not None and flip_t < 1:
                image = self.back if flip_t < 0.5 else front
                width = max(1, int(L.card_w * abs(1 - 2 * flip_t)))
                image = pygame.transform.smoothscale(image, (width, L.card_h))
                px += (L.card_w - width) / 2

            screen.blit(self.shadow, (px + L.shadow_dx, py + L.shadow_dy))
            screen.blit(image, (px, py))

    def _draw_panel(self, screen: pygame.Surface, rect: pygame.Rect, active: bool) -> None:
        """Draw a seat panel, highlighted when it is that seat's turn."""
        L = self.L
        surface = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(surface, (5, 19, 14, 105), surface.get_rect(), border_radius=L.panel_radius)
        border = GOLD if active else (142, 119, 76)
        pygame.draw.rect(surface, (*border, 225 if active else 125), surface.get_rect(),
                         width=max(1, L.panel_border if active else 1),
                         border_radius=L.panel_radius)
        if active:
            inner = surface.get_rect().inflate(-L.panel_border * 4, -L.panel_border * 4)
            pygame.draw.rect(surface, (224, 184, 98, 55), inner, width=1,
                             border_radius=max(2, L.panel_radius - 3))
        screen.blit(surface, rect.topleft)

    def _draw_probability_hint(self, screen: pygame.Surface) -> None:
        """Draw the probability hint box if hints are on."""
        if not self.probability_hints or self.advice is None:
            return

        L = self.L
        scale = L.scale
        rect = pygame.Rect(round(24 * scale), round(300 * scale),
                           round(320 * scale), round(218 * scale))
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (5, 19, 14, 205), panel.get_rect(), border_radius=round(12 * scale))
        pygame.draw.rect(panel, (202, 164, 91, 190), panel.get_rect(), width=max(1, round(2 * scale)),
                         border_radius=round(12 * scale))
        screen.blit(panel, rect.topleft)

        small = pygame.font.SysFont(FONT_NAMES, max(14, round(19 * scale)))
        regular = pygame.font.SysFont(FONT_NAMES, max(15, round(21 * scale)))
        x = rect.x + round(18 * scale)
        y = rect.y + round(15 * scale)
        line = round(31 * scale)

        def write(value: str, font: pygame.font.Font,
                  color: tuple[int, int, int] = TEXT_COLOR) -> None:
            """Draw one line of the box and move down."""
            nonlocal y
            surface = font.render(value, True, color)
            screen.blit(surface, (x, y))
            y += line

        write("PROBABILITY HINTS", small, GOLD)
        write(f"HIT   Win: {self.advice.hit.win:.1%}", regular)
        write(f"      Push: {self.advice.hit.push:.1%}", small, GREY)
        write(f"STAND Win: {self.advice.stand.win:.1%}", regular)
        write(f"      Push: {self.advice.stand.push:.1%}", small, GREY)
        write(f"Suggested: {self.advice.recommended_action}", regular, GOLD)

    def _draw_table(self, screen: pygame.Surface, now: int) -> None:
        """Draw the dealer, all seats, results and the status line."""
        L = self.L
        r = self.round
        if not r:
            return
        screen.blit(self.mats[len(r.seats)], (0, 0))

        for k in (2, 1, 0):
            screen.blit(self.back, (L.deck_pos[0] + 2 * k * L.stack_offset,
                                    L.deck_pos[1] - 2 * k * L.stack_offset))

        revealed = self.reveal_at is not None and now >= self.reveal_at + FLIP_MS
        label = "Dealer" + (f"   {hand_label(r.dealer_hand)}" if revealed else "")
        self._text(screen, self.font, label, GOLD, (L.center_x, L.dealer_label_y))
        flip_t = None if self.reveal_at is None else (now - self.reveal_at) / FLIP_MS
        self._draw_hand(screen, r.dealer_hand, L.dealer_y, L.center_x, L.dealer_max_width, now,
                        hide_second=self.reveal_at is None, flip_t=flip_t)

        n = len(r.seats)
        col_w = L.width // n
        panel_w = min(col_w - L.panel_margin, L.panel_max_w)
        for i, seat in enumerate(r.seats):
            cx = col_w * i + col_w // 2
            panel = pygame.Rect(0, 0, panel_w, L.panel_h)
            panel.midtop = (cx, L.panel_y)
            active = r.active_seat is seat
            self._draw_panel(screen, panel, active)

            self._text(screen, self.font, seat.name, GOLD if active else (226, 218, 197),
                       (cx, panel.top + L.name_dy))
            cards_y = panel.top + L.cards_dy
            self._draw_hand(screen, seat.hand, cards_y, cx, panel_w - 2 * L.panel_pad, now)
            self._text(screen, self.font, hand_label(seat.hand), TEXT_COLOR,
                       (cx, cards_y + L.card_h + L.total_dy))
            if self.finished:
                result = r.outcome(seat)
                if result:
                    self._text(screen, self.font_big, result, OUTCOME_COLORS[result],
                               (cx, cards_y + L.card_h + L.result_dy))

        self._draw_probability_hint(screen)

        if self.finished:
            status, color = "Round over - press N for a new round", TEXT_COLOR
        elif r.dealer_turn:
            status, color = "Dealer's turn", TEXT_COLOR
        else:
            active_s = r.active_seat
            active_name = active_s.name if active_s else "Player"
            if self.is_bot_seat(active_s):
                status, color = f"{active_name} is thinking...", TEXT_COLOR
            else:
                status, color = f"{active_name}'s turn", GOLD
        self._text(screen, self.font, status, color, (L.center_x, L.status_y))
