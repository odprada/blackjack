"""Tests for the round-flow timing logic (no pygame drawing)."""

import pytest

from src.classes.card import Card
from src.classes.deck import Deck
from src.classes.hand import Hand
from src.game.gui.config import (
    BOT_THINK_MS,
    DEAL_MS,
    DEAL_STAGGER_MS,
    DEALER_DRAW_MS,
    DEALER_PAUSE_MS,
    FLIP_MS,
)
from src.game.gui.round_flow import RoundFlowMixin
from src.game.round import Round
from src.game.seat import Seat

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


class FakeBot:
    """Records the rounds it was asked about and returns a fixed action."""

    def __init__(self, action: str = "stand") -> None:
        self.action = action
        self.calls = 0

    def choose_action(self, round_state: Round) -> str:
        """Return the fixed action."""
        self.calls += 1
        return self.action


class FlowStub(RoundFlowMixin):
    """RoundFlowMixin with the attributes Game.__init__ would normally set."""

    def __init__(self) -> None:
        self.state = "table"
        self.round: Round | None = None
        self.bot: object = FakeBot()
        self.bot_ready_at: int | None = None
        self.advice = None
        self.probability_hints = False
        self.num_players = 1
        self.num_human_players = 1
        self.appear: dict[object, int] = {}
        self.settle_at = 0
        self.reveal_at: int | None = None
        self.dealer_ready_at = 0
        self.finished = False


# --- is_bot_seat -----------------------------------------------------------

def test_is_bot_seat() -> None:
    """Only seats named 'Bot ...' are bots."""
    hand = Hand([Card("2", "♠"), Card("3", "♥")])
    assert FlowStub.is_bot_seat(Seat("Bot 1", hand)) is True
    assert FlowStub.is_bot_seat(Seat("Player 1", hand)) is False
    assert FlowStub.is_bot_seat(None) is False


# --- new_round -------------------------------------------------------------

def test_new_round_deals_and_schedules_the_animation() -> None:
    """new_round builds a round, renames bot seats and fills the timing dict."""
    stub = FlowStub()
    stub.num_players = 2
    stub.num_human_players = 1
    stub.new_round(now=100)

    assert stub.round is not None
    assert len(stub.round.seats) == 2
    assert stub.round.seats[0].name == "Player 1"
    assert stub.round.seats[1].name == "Bot 1"
    assert len(stub.appear) == 2 * (2 + 1)
    assert stub.settle_at == 100 + (6 - 1) * DEAL_STAGGER_MS + DEAL_MS
    assert stub.reveal_at is None
    assert stub.finished is False
    assert stub.bot_ready_at is None


def test_new_round_numbers_multiple_bots() -> None:
    """With one human and two bots the bot names are Bot 1 and Bot 2."""
    stub = FlowStub()
    stub.num_players = 3
    stub.num_human_players = 1
    stub.new_round(now=0)
    assert [s.name for s in stub.round.seats] == ["Player 1", "Bot 1", "Bot 2"]


def test_refresh_advice_is_none_without_hints() -> None:
    """Hints off means no advice is calculated."""
    stub = FlowStub()
    stub.round = rigged_round([("10", "8")], ("9", "6"), draws=("2",))
    stub.refresh_advice()
    assert stub.advice is None


def test_refresh_advice_calculates_when_hints_are_on() -> None:
    """Hints on and a live human hand produce an Advice."""
    stub = FlowStub()
    stub.probability_hints = True
    stub.round = rigged_round([("10", "8")], ("9", "6"), draws=("2",))
    stub.refresh_advice()
    assert stub.advice is not None
    assert stub.advice.recommended_action in ("HIT", "STAND", "EITHER")


def test_refresh_advice_skips_when_dealer_is_playing() -> None:
    """No advice during the dealer's turn."""
    stub = FlowStub()
    stub.probability_hints = True
    rnd = rigged_round([("10", "8")], ("9", "6"), draws=("2",))
    rnd.stand()
    stub.round = rnd
    stub.refresh_advice()
    assert stub.advice is None


# --- update: bot turn ------------------------------------------------------

def test_update_ignores_non_table_states() -> None:
    """Nothing happens unless the game is on the table screen."""
    stub = FlowStub()
    stub.state = "setup"
    stub.round = rigged_round([("10", "8")], ("9", "6"))
    stub.update(now=10_000)
    assert stub.bot_ready_at is None
    assert stub.reveal_at is None


def test_bot_sits_for_the_think_delay_then_stands() -> None:
    """A bot seat acts only after BOT_THINK_MS."""
    stub = FlowStub()
    bot = FakeBot("stand")
    stub.bot = bot
    rnd = rigged_round([("10", "8")], ("9", "6"), draws=("2",))
    rnd.seats[0].name = "Bot 1"
    stub.round = rnd

    stub.update(now=0)
    assert stub.bot_ready_at == max(0, stub.settle_at) + BOT_THINK_MS
    assert bot.calls == 0

    stub.update(now=BOT_THINK_MS - 1)
    assert bot.calls == 0

    stub.update(now=BOT_THINK_MS)
    assert bot.calls == 1
    assert rnd.seats[0].stood
    assert stub.bot_ready_at is None


def test_bot_hit_keeps_the_same_seat_active() -> None:
    """After a hit the bot must think again before acting."""
    stub = FlowStub()
    bot = FakeBot("hit")
    stub.bot = bot
    rnd = rigged_round([("10", "6")], ("9", "6"), draws=("2",))
    rnd.seats[0].name = "Bot 1"
    stub.round = rnd

    stub.update(now=0)
    stub.update(now=BOT_THINK_MS)
    assert bot.calls == 1
    assert rnd.seats[0].hand.card_number == 3
    assert rnd.seats[0].hand.value == 18
    assert not rnd.dealer_turn
    assert stub.bot_ready_at is None

    stub.update(now=BOT_THINK_MS)
    assert stub.bot_ready_at == 2 * BOT_THINK_MS
    assert bot.calls == 1


def test_human_turn_leaves_the_bot_idle() -> None:
    """A human active seat never schedules a bot decision."""
    stub = FlowStub()
    bot = FakeBot("hit")
    stub.bot = bot
    stub.round = rigged_round([("10", "6")], ("9", "6"), draws=("2",))

    stub.update(now=0)
    assert stub.bot_ready_at is None
    assert bot.calls == 0


# --- update: dealer turn ---------------------------------------------------

def test_dealer_reveal_and_draw_timing() -> None:
    """The dealer reveals, then draws one card per DEALER_DRAW_MS."""
    stub = FlowStub()
    rnd = rigged_round([("10", "8")], ("9", "6"), draws=("2",))
    rnd.stand()
    assert rnd.dealer_turn and rnd.dealer_must_draw
    stub.round = rnd
    stub.settle_at = 0

    stub.update(now=1200)
    assert stub.reveal_at == 1200
    assert stub.dealer_ready_at == 1200 + FLIP_MS + DEALER_PAUSE_MS
    assert rnd.dealer_hand.card_number == 2
    assert stub.finished is False

    stub.update(now=1200 + FLIP_MS + DEALER_PAUSE_MS - 1)
    assert rnd.dealer_hand.card_number == 2

    draw_at = 1200 + FLIP_MS + DEALER_PAUSE_MS
    stub.update(now=draw_at)
    assert rnd.dealer_hand.card_number == 3
    assert rnd.dealer_hand.value == 17
    assert rnd.is_over
    assert stub.dealer_ready_at == draw_at + DEALER_DRAW_MS
    assert stub.finished is True


def test_dealer_waits_for_settle_before_revealing() -> None:
    """The reveal cannot start before the deal animation settles."""
    stub = FlowStub()
    rnd = rigged_round([("10", "8")], ("9", "6"), draws=("2",))
    rnd.stand()
    stub.round = rnd
    stub.settle_at = 500

    stub.update(now=300)
    assert stub.reveal_at is None


def test_finished_waits_for_the_flip_to_complete() -> None:
    """A finished round only sets finished after the reveal flip ends."""
    stub = FlowStub()
    rnd = rigged_round([("10", "8")], ("K", "7"))  # dealer already stands on 17
    rnd.stand()
    assert rnd.is_over
    stub.round = rnd

    stub.update(now=1000)
    assert stub.reveal_at == 1000
    assert stub.finished is False               # flip still running

    stub.update(now=1000 + FLIP_MS)
    assert stub.finished is True