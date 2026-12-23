"""Tests for the blackjack bot's hit/stand decisions."""

import pytest

from src.classes.card import Card
from src.classes.deck import Deck
from src.game.bot import BlackjackBot
from src.game.round import Round

Cards = tuple[str, str]


def stacked_deck(*ranks: str) -> Deck:
    """A deck that deals the given ranks in order (the first rank is drawn first)."""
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


@pytest.fixture
def bot() -> BlackjackBot:
    """A fresh bot."""
    return BlackjackBot()


# --- hard totals -----------------------------------------------------------

HARD_CASES = [
    (("2", "3"), "K", "hit"),        # 5 vs 10
    (("5", "6"), "A", "hit"),        # 11 vs Ace
    (("5", "6"), "6", "hit"),        # 11 vs 6
    (("K", "2"), "4", "stand"),      # hard 12 vs 4
    (("K", "2"), "5", "stand"),      # hard 12 vs 5
    (("K", "2"), "6", "stand"),      # hard 12 vs 6
    (("K", "2"), "2", "hit"),        # hard 12 vs 2
    (("K", "2"), "3", "hit"),        # hard 12 vs 3
    (("K", "2"), "7", "hit"),        # hard 12 vs 7
    (("K", "2"), "K", "hit"),        # hard 12 vs 10
    (("K", "2"), "A", "hit"),        # hard 12 vs Ace
    (("K", "6"), "2", "stand"),      # hard 16 vs 2
    (("K", "6"), "6", "stand"),      # hard 16 vs 6
    (("K", "6"), "7", "hit"),        # hard 16 vs 7
    (("K", "6"), "K", "hit"),        # hard 16 vs 10
    (("K", "6"), "A", "hit"),        # hard 16 vs Ace
    (("K", "3"), "5", "stand"),      # hard 13 vs 5
    (("K", "3"), "7", "hit"),        # hard 13 vs 7
    (("K", "7"), "A", "stand"),      # hard 17 always stands
    (("K", "7"), "K", "stand"),      # hard 17 always stands
    (("K", "Q"), "A", "stand"),      # hard 20 always stands
]


@pytest.mark.parametrize("player, upcard, expected", HARD_CASES)
def test_hard_hands_follow_basic_strategy(
    bot: BlackjackBot, player: Cards, upcard: str, expected: str
) -> None:
    """Hard totals use the hit/stand basic strategy table."""
    rnd = rigged_round([player], (upcard, "5"))
    assert rnd.active_seat is rnd.seats[0]
    assert bot.choose_action(rnd) == expected


# --- soft totals -----------------------------------------------------------

SOFT_CASES = [
    (("A", "9"), "K", "stand"),      # soft 20
    (("A", "9"), "A", "stand"),      # soft 20
    (("A", "8"), "A", "stand"),      # soft 19
    (("A", "8"), "K", "stand"),      # soft 19
    (("A", "7"), "2", "stand"),      # soft 18 vs 2..8 stands
    (("A", "7"), "8", "stand"),      # soft 18 vs 8 stands
    (("A", "7"), "9", "hit"),        # soft 18 vs 9 hits
    (("A", "7"), "K", "hit"),        # soft 18 vs 10 hits
    (("A", "7"), "A", "hit"),        # soft 18 vs Ace hits
    (("A", "6"), "2", "hit"),        # soft 17 always hits
    (("A", "6"), "A", "hit"),        # soft 17 always hits
    (("A", "5"), "6", "hit"),        # soft 16
    (("A", "2"), "6", "hit"),        # soft 13
    (("A", "A"), "6", "hit"),        # soft 12
]


@pytest.mark.parametrize("player, upcard, expected", SOFT_CASES)
def test_soft_hands_follow_basic_strategy(
    bot: BlackjackBot, player: Cards, upcard: str, expected: str
) -> None:
    """Soft totals use the soft hit/stand strategy table."""
    rnd = rigged_round([player], (upcard, "5"))
    assert rnd.active_seat is rnd.seats[0]
    assert bot.choose_action(rnd) == expected


# --- dealer's second card is ignored --------------------------------------

def test_dealer_hole_card_does_not_change_the_decision(bot: BlackjackBot) -> None:
    """Only the dealer's upcard (first card) is used."""
    one = rigged_round([("K", "6")], ("K", "2"))
    two = rigged_round([("K", "6")], ("K", "9"))
    assert bot.choose_action(one) == bot.choose_action(two) == "hit"


# --- multi-player rounds ---------------------------------------------------

def test_bot_acts_for_the_active_seat_of_a_multiplayer_round(bot: BlackjackBot) -> None:
    """Seat 0 is skipped because it has a blackjack; seat 1 must act."""
    rnd = rigged_round([("A", "K"), ("K", "6")], ("K", "5"))
    assert rnd.active_seat is rnd.seats[1]
    assert bot.choose_action(rnd) == "hit"


# --- invalid calls ---------------------------------------------------------

def test_raises_when_dealer_has_blackjack(bot: BlackjackBot) -> None:
    """The bot cannot act when the dealer has a blackjack."""
    rnd = rigged_round([("5", "6")], ("A", "K"))
    assert rnd.dealer_turn
    with pytest.raises(ValueError, match="active player turn"):
        bot.choose_action(rnd)


def test_raises_after_player_has_stood(bot: BlackjackBot) -> None:
    """The bot cannot act once the round is on the dealer."""
    rnd = rigged_round([("10", "8")], ("9", "7"))
    rnd.stand()
    with pytest.raises(ValueError, match="active player turn"):
        bot.choose_action(rnd)


def test_raises_when_active_seat_is_done(bot: BlackjackBot) -> None:
    """The bot refuses to act for a seat that has already finished."""
    rnd = rigged_round([("10", "8")], ("9", "7"))
    rnd.seats[0].stood = True
    with pytest.raises(ValueError, match="active player turn"):
        bot.choose_action(rnd)


# --- purity ----------------------------------------------------------------

def test_choose_action_does_not_modify_the_round(bot: BlackjackBot) -> None:
    """Choosing an action only reads the round state."""
    rnd = rigged_round([("10", "6")], ("9", "7"), draws=("2",))
    before = (
        list(rnd.seats[0].hand.cards),
        list(rnd.dealer_hand.cards),
        list(rnd.deck.cards),
        rnd.current,
        rnd.dealer_turn,
    )
    bot.choose_action(rnd)
    after = (
        list(rnd.seats[0].hand.cards),
        list(rnd.dealer_hand.cards),
        list(rnd.deck.cards),
        rnd.current,
        rnd.dealer_turn,
    )
    assert before == after