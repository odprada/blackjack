"""The Game class that ties menus, table and round flow together."""

import pygame

from ..bot import BlackjackBot
from ..probability_engine import Advice
from ..round import MAX_PLAYERS, Round
from .assets import load_image, load_mat
from .config import CARDBACK_PATH, FONT_NAMES, MAT_PATH, MAT_PATHS, PATHS
from .layout import Layout
from .menu_view import MenuViewMixin
from .round_flow import RoundFlowMixin
from .table_view import TableViewMixin
from .widgets import Button


class Game(RoundFlowMixin, MenuViewMixin, TableViewMixin):
    """Menu + table state, drawing and animation timing. All times are pygame ticks (ms)."""

    def __init__(self, layout: Layout) -> None:
        """Load the assets, create the buttons and open the setup menu."""
        self.L: Layout = layout
        L = layout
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
        self.advice: Advice | None = None
        self.round: Round | None = None
        self.bot: BlackjackBot = BlackjackBot()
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
        """Return the buttons of the current screen."""
        if self.state == "setup":
            return self.setup_buttons
        if self.state == "single_menu":
            return self.single_mode_buttons
        return self.table_buttons

    def key_actions(self) -> dict[int, str]:
        """Return the key-to-action map of the current screen."""
        if self.state == "setup":
            return self.setup_keys
        if self.state == "single_menu":
            return self.single_mode_keys
        return self.table_keys

    def enabled_actions(self) -> set[str]:
        """Return the actions that are currently allowed."""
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
        """Apply an action chosen by a button or key."""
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

    def draw(self, screen: pygame.Surface, mouse_pos: tuple[int, int], mouse_down: bool, now: int) -> None:
        """Draw the current screen and its buttons."""
        if self.state in ("setup", "single_menu"):
            self._draw_menu(screen)
        else:
            self._draw_table(screen, now)
        enabled = self.enabled_actions()
        for button in self.buttons():
            button.draw(screen, self.font, mouse_pos, mouse_down, button.action in enabled)

    def _text(self, screen: pygame.Surface, font: pygame.font.Font, text: str, color: tuple[int, int, int], center: tuple[int, int]) -> None:
        """Draw text centred on a point."""
        surface = font.render(text, True, color)
        screen.blit(surface, surface.get_rect(center=center))
