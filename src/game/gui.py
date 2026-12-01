import ctypes
import os
import sys
from pathlib import Path

import pygame

from ..classes.deck import Deck
from ..classes.hand import Hand
from .round import MAX_PLAYERS, OUTCOMES, Round
from .round import TARGET
from .probability_engine import ProbabilityEngine
from .bot import BlackjackBot

DESIGN_W, DESIGN_H = 1440, 800

ASSETS = Path(__file__).resolve().parents[2] / "assets"
MAT_PATH = ASSETS / "mat.jpg"
MAT_PATHS = {n: ASSETS / f"mat_{n}.jpg" for n in range(1, MAX_PLAYERS + 1)}
CARDS_DIR = ASSETS / "cards"
CARDBACK_PATH = CARDS_DIR / "back.png"

PATHS = {
    f"{rank}{suit_symbol}": CARDS_DIR / f"{rank}{suit}.png"
    for rank in ["A", *map(str, range(2, 11)), "J", "Q", "K"]
    for suit_symbol, suit in [
        ("♠", "S"),
        ("♥", "H"),
        ("♦", "D"),
        ("♣", "C"),
    ]
}

CAPTION = "blackjack"
FPS = 165

FONT_NAMES = "georgia,dejavuserif,timesnewroman"

TEXT_COLOR = (244, 237, 218)
GOLD = (224, 184, 98)
GREEN = (132, 205, 145)
RED = (218, 112, 104)
GREY = (177, 171, 153)
OUTCOME_COLORS = {
    OUTCOMES["p_w"]: GREEN,
    OUTCOMES["p_b"]: GOLD,
    OUTCOMES["d_w"]: RED,
    OUTCOMES["t"]: GREY,
}

BUTTON_PALETTES = {
    "hit": ((24, 91, 61), (37, 125, 82), (14, 61, 43)),
    "stand": ((111, 35, 39), (151, 48, 51), (76, 24, 29)),
    "new": ((111, 83, 35), (151, 115, 52), (75, 55, 27)),
    "menu": ((31, 54, 49), (48, 78, 67), (20, 38, 34)),
    "default": ((25, 91, 62), (39, 124, 83), (15, 61, 43)),
}
BUTTON_DISABLED = (48, 57, 49)
BUTTON_SHADOW = (10, 20, 15)
BUTTON_TEXT_COLOR = (250, 241, 218)
BUTTON_TEXT_DISABLED = (133, 137, 121)
BUTTON_GOLD = (202, 164, 91)

DEAL_MS = 260
DEAL_STAGGER_MS = 140
FLIP_MS = 320
DEALER_PAUSE_MS = 450
DEALER_DRAW_MS = 650
BOT_THINK_MS = 1500


class Layout:
    """
    Every pixel size in one place, scaled from the DESIGN_W x DESIGN_H design by a single factor,
    so the game looks the same on a 1080p laptop and a 2560x1600 monitor.
    """

    def __init__(self, scale: float) -> None:
        def s(value: float) -> int:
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


def load_image(path: Path, size: tuple[int, int]) -> pygame.Surface:
    image = pygame.image.load(str(path)).convert_alpha()
    return pygame.transform.smoothscale(image, size)


def load_mat(path: Path, size: tuple[int, int]) -> pygame.Surface:
    image = pygame.image.load(str(path)).convert()
    return pygame.transform.smoothscale(image, size)


def ease_out(t: float) -> float:
    return 1 - (1 - t) ** 3


def hand_label(hand: Hand) -> str:
    if hand.is_blackjack:
        return "Blackjack"
    if hand.value > TARGET:
        return f"{hand.value} Bust"
    return f"{'Soft ' if hand.is_soft else ''}{hand.value}"


class Button:
    def __init__(self, action: str, label: str, rect: pygame.Rect, layout: Layout) -> None:
        self.action: str = action
        self.label: str = label
        self.rect: pygame.Rect = rect
        self.layout: Layout = layout

    def draw(self, screen: pygame.Surface, font: pygame.font.Font, mouse_pos: tuple[int, int], mouse_down: bool, enabled: bool) -> None:
        L = self.layout
        hover = enabled and self.rect.collidepoint(mouse_pos)
        pressed = hover and mouse_down
        action = self.action.split(":", 1)[0]
        base, highlight, shade = BUTTON_PALETTES.get(action, BUTTON_PALETTES["default"])
        if not enabled:
            base = BUTTON_DISABLED
            highlight = (62, 70, 59)
            shade = (34, 42, 35)
            text_color = BUTTON_TEXT_DISABLED
        else:
            text_color = BUTTON_TEXT_COLOR
            if hover:
                base = tuple(min(255, c + 12) for c in base)
                highlight = tuple(min(255, c + 12) for c in highlight)

        face = self.rect.move(0, L.button_press if pressed else 0)
        shadow = self.rect.move(0, L.button_depth)
        pygame.draw.rect(screen, BUTTON_SHADOW, shadow, border_radius=L.button_radius + 3)
        pygame.draw.rect(screen, BUTTON_GOLD, face.inflate(3, 3), border_radius=L.button_radius + 3)
        pygame.draw.rect(screen, shade, face, border_radius=L.button_radius)

        inner = face.inflate(-4, -4)
        if inner.width > 0 and inner.height > 0:
            gradient = pygame.Surface(inner.size, pygame.SRCALPHA)
            for y in range(inner.height):
                t = y / max(1, inner.height - 1)
                color = tuple(round(highlight[i] * (1 - t) + base[i] * t) for i in range(3))
                pygame.draw.line(gradient, (*color, 255), (0, y), (inner.width, y))
            screen.blit(gradient, inner.topleft)
            pygame.draw.rect(screen, tuple(min(255, c + 22) for c in highlight),
                             inner, width=1, border_radius=max(2, L.button_radius - 3))

        text = font.render(self.label, True, text_color)
        screen.blit(text, text.get_rect(center=face.center))


class Game:
    """Menu + table state, drawing and animation timing. All times are pygame ticks (ms)."""

    def __init__(self, layout: Layout) -> None:
        L = self.L = layout
        self.mat: pygame.Surface = load_mat(MAT_PATH, L.window)
        self.mats: dict[int, pygame.Surface] = {n: load_mat(path, L.window) for n, path in MAT_PATHS.items()}
        self.fronts: dict[str, pygame.Surface] = {card: load_image(path, L.card_size) for card, path in PATHS.items()}
        self.back: pygame.Surface = load_image(CARDBACK_PATH, L.card_size)
        self.shadow: pygame.Surface = pygame.Surface(L.card_size, pygame.SRCALPHA)
        pygame.draw.rect(self.shadow, (0, 0, 0, 90), self.shadow.get_rect(), border_radius=L.card_radius)

        self.font: pygame.font.Font = pygame.font.SysFont(FONT_NAMES, L.font_size)
        self.font_big: pygame.font.Font = pygame.font.SysFont(FONT_NAMES, L.font_big_size, bold=True)
        self.font_title: pygame.font.Font = pygame.font.SysFont(FONT_NAMES, L.font_title_size, bold=True)

        self.state: str = "setup"
        self.num_human_players: int = 1
        self.num_bots: int = 0
        self.num_players: int = 1
        self.probability_hints: bool = False
        self.advice = None
        self.round: Round | None = None
        self.bot = BlackjackBot()
        self.bot_ready_at: int | None = None

        self.appear: dict[object, int] = {}
        self.settle_at: int = 0
        self.reveal_at: int | None = None
        self.dealer_ready_at: int = 0
        self.finished: bool = False

        x0 = (L.width - (4 * L.button_w + 3 * L.button_gap)) // 2
        self.table_buttons: list[Button] = [
            Button(action, label,
                   pygame.Rect(x0 + i * (L.button_w + L.button_gap), L.button_y, L.button_w, L.button_h), L)
            for i, (action, label) in enumerate(
                [("hit", "Hit (H)"), ("stand", "Stand (S)"), ("new", "New (N)"), ("menu", "Menu (M)")]
            )
        ]
        setup_w, setup_h = round(100 * L.scale), round(58 * L.scale)
        action_w, action_h = round(200 * L.scale), round(65 * L.scale)
        cx = L.center_x
        self.setup_buttons: list[Button] = [
            Button("humans:-", "-", pygame.Rect(cx - round(190 * L.scale), round(400 * L.scale), setup_w, setup_h), L),
            Button("humans:+", "+", pygame.Rect(cx + round(90 * L.scale), round(400 * L.scale), setup_w, setup_h), L),
            Button("bots:-", "-", pygame.Rect(cx - round(190 * L.scale), round(495 * L.scale), setup_w, setup_h), L),
            Button("bots:+", "+", pygame.Rect(cx + round(90 * L.scale), round(495 * L.scale), setup_w, setup_h), L),
            Button("start", "Start", pygame.Rect(cx - round(210 * L.scale), round(665 * L.scale), action_w, action_h), L),
            Button("reset", "Reset", pygame.Rect(cx + round(10 * L.scale), round(665 * L.scale), action_w, action_h), L),
        ]
        mw, mh, mgap = L.menu_button_w, L.menu_button_h, L.menu_button_gap
        smx0 = (L.width - (3 * mw + 2 * mgap)) // 2
        self.single_mode_buttons: list[Button] = [
            Button("mode:standard", "Standard",
                   pygame.Rect(smx0, L.menu_button_y, mw, mh), L),
            Button("mode:hints", "Probability hints",
                   pygame.Rect(smx0 + mw + mgap, L.menu_button_y, mw, mh), L),
            Button("back", "Back",
                   pygame.Rect(smx0 + 2 * (mw + mgap), L.menu_button_y, mw, mh), L),
        ]
        self.setup_keys: dict[int, str] = {pygame.K_RETURN: "start"}
        self.single_mode_keys: dict[int, str] = {
            pygame.K_1: "mode:standard",
            pygame.K_2: "mode:hints",
            pygame.K_ESCAPE: "back",
        }
        self.table_keys: dict[int, str] = {pygame.K_h: "hit", pygame.K_s: "stand", pygame.K_n: "new", pygame.K_m: "menu"}

    def buttons(self) -> list[Button]:
        if self.state == "setup":
            return self.setup_buttons
        if self.state == "single_menu":
            return self.single_mode_buttons
        return self.table_buttons

    def key_actions(self) -> dict[int, str]:
        if self.state == "setup":
            return self.setup_keys
        if self.state == "single_menu":
            return self.single_mode_keys
        return self.table_keys

    def enabled_actions(self) -> set[str]:
        if self.state == "setup":
            actions = {"start", "reset"}
            if self.num_human_players > 1:
                actions.add("humans:-")
            if self.num_human_players + self.num_bots < MAX_PLAYERS:
                actions.add("humans:+")
                actions.add("bots:+")
            if self.num_bots > 0:
                actions.add("bots:-")
            return actions
        if self.state == "single_menu":
            return {b.action for b in self.single_mode_buttons}
        actions = {"menu"}
        if (
            self.round
            and not self.round.dealer_turn
            and not self.is_bot_seat(self.round.active_seat)
        ):
            actions |= {"hit", "stand"}
        if self.finished:
            actions.add("new")
        return actions

    def handle(self, action: str, now: int) -> None:
        if action == "humans:-" and self.num_human_players > 1:
            self.num_human_players -= 1
        elif action == "humans:+" and self.num_human_players + self.num_bots < MAX_PLAYERS:
            self.num_human_players += 1
        elif action == "bots:-" and self.num_bots > 0:
            self.num_bots -= 1
        elif action == "bots:+" and self.num_human_players + self.num_bots < MAX_PLAYERS:
            self.num_bots += 1
        elif action == "start":
            self.start_game(now)
        elif action == "reset":
            self.num_human_players = 1
            self.num_bots = 0
        elif action == "mode:standard":
            self.probability_hints = False
            self.state = "table"
            self.new_round(now)
        elif action == "mode:hints":
            self.probability_hints = True
            self.state = "table"
            self.new_round(now)
        elif action == "back":
            self.state = "setup"
        elif action == "menu":
            self.state = "setup"
        elif action == "new":
            self.new_round(now)
        elif action == "hit" and self.round and not self.is_bot_seat(self.round.active_seat):
            self.round.hit()
            self.bot_ready_at = None
            self.refresh_advice()
        elif action == "stand" and self.round and not self.is_bot_seat(self.round.active_seat):
            self.round.stand()
            self.bot_ready_at = None
            self.refresh_advice()

    def start_game(self, now: int) -> None:
        """Start a table using the selected human and bot seat counts."""
        self.num_players = self.num_human_players + self.num_bots
        if self.num_human_players == 1 and self.num_bots == 0:
            self.state = "single_menu"
            return

        self.probability_hints = False
        self.state = "table"
        self.new_round(now)

    @staticmethod
    def is_bot_seat(seat) -> bool:
        """Return whether a seat belongs to an automatically controlled bot."""
        return seat is not None and seat.name.startswith("Bot ")

    def refresh_advice(self) -> None:
        self.advice = None
        if (
            self.probability_hints
            and self.round
            and not self.round.dealer_turn
            and self.round.active_seat is not None
            and not self.round.active_seat.done
        ):
            try:
                self.advice = ProbabilityEngine(self.round).calculate()
            except ValueError:
                self.advice = None

    def new_round(self, now: int) -> None:
        deck = Deck()
        deck.shuffle()
        self.round = Round(deck, self.num_players)
        for index, seat in enumerate(self.round.seats[self.num_human_players:], start=1):
            seat.name = f"Bot {index}"
        self.bot_ready_at = None

        order = []
        for i in range(2):
            for seat in self.round.seats:
                order.append(seat.hand.cards[i])
            order.append(self.round.dealer_hand.cards[i])
        self.appear = {card: now + k * DEAL_STAGGER_MS for k, card in enumerate(order)}
        self.settle_at = now + (len(order) - 1) * DEAL_STAGGER_MS + DEAL_MS
        self.reveal_at = None
        self.dealer_ready_at = 0
        self.finished = False
        self.refresh_advice()

    def update(self, now: int) -> None:
        if self.state != "table" or not self.round:
            return
        r = self.round

        if not r.dealer_turn and self.is_bot_seat(r.active_seat):
            if self.bot_ready_at is None:
                self.bot_ready_at = max(now, self.settle_at) + BOT_THINK_MS
            elif now >= self.bot_ready_at:
                action = self.bot.choose_action(r)
                if action == "hit":
                    r.hit()
                else:
                    r.stand()
                self.bot_ready_at = None
                self.refresh_advice()
        else:
            self.bot_ready_at = None

        if r.dealer_turn and self.reveal_at is None and now >= self.settle_at:
            self.reveal_at = now
            self.dealer_ready_at = now + FLIP_MS + DEALER_PAUSE_MS
        if self.reveal_at is not None:
            if r.dealer_must_draw and now >= self.dealer_ready_at:
                r.dealer_step()
                self.dealer_ready_at = now + DEALER_DRAW_MS
            self.finished = r.is_over and now >= self.reveal_at + FLIP_MS

    def draw(self, screen: pygame.Surface, mouse_pos: tuple[int, int], mouse_down: bool, now: int) -> None:
        if self.state in ("setup", "single_menu"):
            self._draw_menu(screen)
        else:
            self._draw_table(screen, now)
        enabled = self.enabled_actions()
        for button in self.buttons():
            button.draw(screen, self.font, mouse_pos, mouse_down, button.action in enabled)

    def _text(self, screen: pygame.Surface, font: pygame.font.Font, text: str, color: tuple[int, int, int], center: tuple[int, int]) -> None:
        surface = font.render(text, True, color)
        screen.blit(surface, surface.get_rect(center=center))

    def _draw_menu(self, screen: pygame.Surface) -> None:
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

    def _draw_hand(self, screen: pygame.Surface, hand: Hand, y: int, center_x: int, max_width: int, now: int, hide_second: bool = False, flip_t: float | None = None) -> None:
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

        def write(value: str, font, color=TEXT_COLOR):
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


def main() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    pygame.init()
    arrow_cursor = pygame.cursors.Cursor(pygame.SYSTEM_CURSOR_ARROW)
    hand_cursor = pygame.cursors.Cursor(pygame.SYSTEM_CURSOR_HAND)
    current_cursor = arrow_cursor
    pygame.mouse.set_cursor(arrow_cursor)
    layout = Layout(choose_scale())
    screen = pygame.display.set_mode(layout.window)
    pygame.display.set_caption(CAPTION)
    clock = pygame.time.Clock()
    game = Game(layout)
    running = True

    while running:
        now = pygame.time.get_ticks()
        for event in pygame.event.get():
            action = None
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for button in game.buttons():
                    if button.rect.collidepoint(event.pos):
                        action = button.action
            elif event.type == pygame.KEYDOWN:
                action = game.key_actions().get(event.key)
            if action in game.enabled_actions():
                game.handle(action, now)

        game.update(now)
        mouse_pos = pygame.mouse.get_pos()
        enabled = game.enabled_actions()

        hovering = any(
            button.rect.collidepoint(mouse_pos) and button.action in enabled
            for button in game.buttons()
        )

        new_cursor = hand_cursor if hovering else arrow_cursor

        if new_cursor != current_cursor:
            pygame.mouse.set_cursor(new_cursor)
        current_cursor = new_cursor
        game.draw(screen, pygame.mouse.get_pos(), pygame.mouse.get_pressed()[0], now)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    main()
