"""Tests for the Game state machine (no pygame surfaces)."""

from types import SimpleNamespace

import pytest

from src.classes.card import Card
from src.classes.deck import Deck
from src.game.gui.game import Game
from src.game.round import MAX_PLAYERS, Round

Cards = tuple[str, str]


def stacked_deck(*ranks: str) -> Deck:
    """A deck that deals the given ranks in order (first rank drawn first)."""
    deck = Deck()
    deck.cards = [Card(rank, "♠") for rank in reversed(ranks)]
    return deck


def rigged_round(players: list[Cards], dealer: Cards, draws: tuple[str, ...] = ()) -> Round:
    """Start a round with fixed hands; dealer[0] is the upcard."""
    order = (
        [first for first, _ in players] + [dealer[0]]
        + [second for _, second in players] + [dealer[1]]
        + list(draws)
    )
    return Round(stacked_deck(*order), len(players))


def make_game(**overrides) -> Game:
    """A Game with only the state attributes the non-drawing methods use."""
    g = Game.__new__(Game)
    defaults = dict(
        state="setup",
        num_human_players=1,
        num_bots=0,
        num_players=1,
        probability_hints=False,
        advice=None,
        round=None,
        bot=SimpleNamespace(choose_action=lambda r: "stand"),
        bot_ready_at=None,
        appear={},
        settle_at=0,
        reveal_at=None,
        dealer_ready_at=0,
        finished=False,
        setup_buttons=[SimpleNamespace(action="start")],
        single_mode_buttons=[
            SimpleNamespace(action="mode:standard"),
            SimpleNamespace(action="mode:hints"),
            SimpleNamespace(action="back"),
        ],
        table_buttons=[SimpleNamespace(action="hit"), SimpleNamespace(action="menu")],
        setup_keys={1: "start"},
        single_mode_keys={2: "mode:hints"},
        table_keys={3: "hit"},
    )
    defaults.update(overrides)
    for key, value in defaults.items():
        setattr(g, key, value)
    return g


# --- enabled_actions: setup ------------------------------------------------

def test_setup_allows_adding_bots_and_humans() -> None:
    """With one human and no bots, plus-buttons and start are enabled."""
    g = make_game(num_human_players=1, num_bots=0)
    assert g.enabled_actions() == {"start", "reset", "humans:+", "bots:+"}


def test_setup_minus_is_enabled_for_existing_bots_and_humans() -> None:
    """Minus-buttons require something to remove."""
    g = make_game(num_human_players=2, num_bots=1)
    assert g.enabled_actions() == {"start", "reset", "humans:-", "bots:-", "humans:+", "bots:+"}


def test_setup_blocks_adding_when_the_table_is_full() -> None:
    """A full table disables both plus-buttons."""
    g = make_game(num_human_players=2, num_bots=MAX_PLAYERS - 2)
    actions = g.enabled_actions()
    assert "humans:+" not in actions and "bots:+" not in actions
    assert "humans:-" in actions and "bots:-" in actions


def test_setup_with_a_single_human_cannot_remove_the_human() -> None:
    """There is always at least one human seat."""
    g = make_game(num_human_players=1, num_bots=0)
    assert "humans:-" not in g.enabled_actions()


# --- enabled_actions: single menu -----------------------------------------

def test_single_menu_enables_every_button_action() -> None:
    """The single-player menu enables standard, hints and back."""
    g = make_game(state="single_menu")
    assert g.enabled_actions() == {"mode:standard", "mode:hints", "back"}


# --- enabled_actions: table -----------------------------------------------

def test_table_only_allows_menu_when_no_round_exists() -> None:
    """Menu is always available on the table screen."""
    g = make_game(state="table", round=None)
    assert g.enabled_actions() == {"menu"}


def test_table_enables_hit_and_stand_for_a_human_turn() -> None:
    """A live human seat can hit and stand."""
    g = make_game(state="table", round=rigged_round([("10", "6")], ("9", "7"), draws=("2",)))
    assert g.enabled_actions() == {"menu", "hit", "stand"}


def test_table_disables_hit_and_stand_for_a_bot_turn() -> None:
    """Bot seats are played by the flow, not the buttons."""
    rnd = rigged_round([("10", "6")], ("9", "7"), draws=("2",))
    rnd.seats[0].name = "Bot 1"
    g = make_game(state="table", round=rnd)
    assert g.enabled_actions() == {"menu"}


def test_table_disables_hit_and_stand_during_the_dealer_turn() -> None:
    """Once the player has stood, only menu remains."""
    rnd = rigged_round([("10", "6")], ("9", "7"), draws=("2",))
    rnd.stand()
    g = make_game(state="table", round=rnd)
    assert g.enabled_actions() == {"menu"}


def test_table_adds_new_when_finished() -> None:
    """A finished round allows dealing a new one."""
    g = make_game(state="table", round=rigged_round([("10", "6")], ("9", "7")), finished=True)
    assert "new" in g.enabled_actions()


# --- handle: setup adjustments --------------------------------------------

def test_handle_increments_and_decrements_humans() -> None:
    """humans:+ and humans:- change the human count within limits."""
    g = make_game(num_human_players=1, num_bots=0)
    g.handle("humans:+", 0)
    assert g.num_human_players == 2
    g.handle("humans:-", 0)
    assert g.num_human_players == 1
    g.handle("humans:-", 0)          # already at minimum
    assert g.num_human_players == 1


def test_handle_increments_and_decrements_bots() -> None:
    """bots:+ and bots:- change the bot count within limits."""
    g = make_game(num_human_players=1, num_bots=0)
    g.handle("bots:+", 0)
    assert g.num_bots == 1
    g.handle("bots:-", 0)
    assert g.num_bots == 0
    g.handle("bots:-", 0)
    assert g.num_bots == 0


def test_handle_respects_the_seat_limit() -> None:
    """The total number of seats never exceeds MAX_PLAYERS."""
    g = make_game(num_human_players=MAX_PLAYERS - 1, num_bots=1)
    g.handle("humans:+", 0)
    g.handle("bots:+", 0)
    assert g.num_human_players + g.num_bots == MAX_PLAYERS


def test_handle_reset_restores_the_default_setup() -> None:
    """Reset returns to one human and no bots."""
    g = make_game(num_human_players=3, num_bots=1)
    g.handle("reset", 0)
    assert (g.num_human_players, g.num_bots) == (1, 0)


# --- handle: start / menus -------------------------------------------------

def test_start_with_a_single_human_opens_the_single_menu() -> None:
    """One human and no bots goes to the standard/hints choice."""
    g = make_game(num_human_players=1, num_bots=0)
    g.handle("start", 0)
    assert g.state == "single_menu"
    assert g.round is None


def test_start_with_bots_opens_the_table() -> None:
    """Any bot seat starts the table directly."""
    g = make_game(num_human_players=1, num_bots=1)
    g.handle("start", 0)
    assert g.state == "table"
    assert g.round is not None
    assert g.probability_hints is False
    assert len(g.round.seats) == 2


def test_mode_standard_starts_a_round_without_hints() -> None:
    """Standard mode opens the table with hints off."""
    g = make_game(state="single_menu")
    g.handle("mode:standard", 0)
    assert g.state == "table"
    assert g.probability_hints is False
    assert g.round is not None


def test_mode_hints_starts_a_round_with_hints() -> None:
    """Hints mode opens the table with probability hints on."""
    g = make_game(state="single_menu")
    g.handle("mode:hints", 0)
    assert g.state == "table"
    assert g.probability_hints is True
    assert g.round is not None


def test_back_and_menu_return_to_the_setup_screen() -> None:
    """Back from the single menu and Menu from the table both go to setup."""
    g = make_game(state="single_menu")
    g.handle("back", 0)
    assert g.state == "setup"

    g = make_game(state="table")
    g.handle("menu", 0)
    assert g.state == "setup"


# --- handle: table actions -------------------------------------------------

def test_handle_hit_draws_for_the_human_and_clears_bot_timer() -> None:
    """Hit advances the round and cancels any pending bot delay."""
    rnd = rigged_round([("10", "6")], ("9", "7"), draws=("2",))
    g = make_game(state="table", round=rnd, bot_ready_at=123)
    g.handle("hit", 0)
    assert rnd.seats[0].hand.card_number == 3
    assert rnd.seats[0].hand.value == 18
    assert g.bot_ready_at is None


def test_handle_stand_marks_the_seat_and_hands_over_to_the_dealer() -> None:
    """Stand ends the human turn."""
    rnd = rigged_round([("10", "8")], ("9", "7"))
    g = make_game(state="table", round=rnd, bot_ready_at=99)
    g.handle("stand", 0)
    assert rnd.seats[0].stood
    assert rnd.dealer_turn
    assert g.bot_ready_at is None


def test_handle_hit_and_stand_ignore_bot_seats() -> None:
    """Button/key actions cannot act for a bot seat."""
    rnd = rigged_round([("10", "6")], ("9", "7"), draws=("2",))
    rnd.seats[0].name = "Bot 1"
    g = make_game(state="table", round=rnd)
    g.handle("hit", 0)
    g.handle("stand", 0)
    assert rnd.seats[0].hand.card_number == 2
    assert not rnd.seats[0].stood


def test_handle_new_deals_another_round() -> None:
    """New replaces the round."""
    g = make_game(state="table", round=rigged_round([("10", "6")], ("9", "7")))
    old = g.round
    g.handle("new", 0)
    assert g.round is not None and g.round is not old


def test_handle_unknown_action_changes_nothing() -> None:
    """Unknown or currently-irrelevant actions are ignored."""
    g = make_game(num_human_players=1, num_bots=0)
    g.handle("nonexistent", 0)
    assert g.state == "setup"
    assert (g.num_human_players, g.num_bots) == (1, 0)


# --- screen dispatch -------------------------------------------------------

def test_buttons_and_keys_follow_the_current_screen() -> None:
    """Each screen exposes its own buttons and key map."""
    g = make_game(state="setup")
    assert g.buttons() is g.setup_buttons
    assert g.key_actions() is g.setup_keys

    g.state = "single_menu"
    assert g.buttons() is g.single_mode_buttons
    assert g.key_actions() is g.single_mode_keys

    g.state = "table"
    assert g.buttons() is g.table_buttons
    assert g.key_actions() is g.table_keys