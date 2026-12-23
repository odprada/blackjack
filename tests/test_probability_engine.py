"""Tests for the exact blackjack probability engine."""

import pytest

from src.classes.card import Card, RANKS
from src.classes.deck import Deck
from src.game.probability_engine import (
    Advice,
    OutcomeProbabilities,
    ProbabilityEngine,
    _add_card,
    _hand_state,
)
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


# --- small helpers ---------------------------------------------------------

def test_expected_score_counts_a_push_as_half_a_win() -> None:
    """expected_score = win + push/2."""
    probs = OutcomeProbabilities(win=0.5, push=0.2, loss=0.3)
    assert probs.expected_score == pytest.approx(0.6)


def test_advice_hit_advantage_is_the_difference_in_expected_scores() -> None:
    """hit_advantage compares the expected scores of hitting and standing."""
    hit = OutcomeProbabilities(0.6, 0.2, 0.2)
    stand = OutcomeProbabilities(0.4, 0.1, 0.5)
    advice = Advice(hit=hit, stand=stand, recommended_action="HIT")
    assert advice.hit_advantage == pytest.approx(hit.expected_score - stand.expected_score)


@pytest.mark.parametrize("total, soft, rank, expected", [
    (0, 0, "A", (11, 1)),
    (10, 0, "A", (21, 1)),
    (11, 1, "A", (12, 1)),        # two soft aces: one drops to 1
    (16, 1, "10", (16, 0)),       # soft 16 + 10 becomes hard 16
    (10, 0, "K", (20, 0)),
    (10, 0, "5", (15, 0)),
    (21, 0, "5", (26, 0)),        # bust, no aces to help
    (5, 0, "A", (16, 1)),
])
def test_add_card(total: int, soft: int, rank: str, expected: tuple[int, int]) -> None:
    """_add_card updates total and soft-ace count correctly."""
    assert _add_card(total, soft, rank) == expected


def test_hand_state_tracks_soft_aces() -> None:
    """_hand_state sums cards and counts soft aces."""
    assert _hand_state([]) == (0, 0)
    assert _hand_state([Card("A", "♠"), Card("6", "♥")]) == (17, 1)
    assert _hand_state([Card("A", "♠"), Card("6", "♥"), Card("10", "♦")]) == (17, 0)
    assert _hand_state([Card("K", "♠"), Card("Q", "♥")]) == (20, 0)


def test_normalise_scales_weights_to_probabilities() -> None:
    """_normalise divides by the total."""
    result = ProbabilityEngine._normalise((1.0, 1.0, 2.0))
    assert result == OutcomeProbabilities(0.25, 0.25, 0.5)


def test_normalise_handles_zero_total() -> None:
    """_normalise returns zeros if the weights sum to zero."""
    assert ProbabilityEngine._normalise((0.0, 0.0, 0.0)) == OutcomeProbabilities(0.0, 0.0, 0.0)


# --- validation ------------------------------------------------------------

def test_requires_a_single_player_round() -> None:
    """Only one-player rounds are supported."""
    rnd = rigged_round([("5", "6"), ("7", "8")], ("9", "7"))
    with pytest.raises(ValueError, match="one-player mode"):
        ProbabilityEngine(rnd)


def test_requires_an_active_player_turn() -> None:
    """A round on the dealer's turn cannot be evaluated."""
    rnd = rigged_round([("10", "8")], ("9", "7"))
    rnd.stand()
    with pytest.raises(ValueError, match="turn is over"):
        ProbabilityEngine(rnd)


def test_rejects_a_finished_round() -> None:
    """A round that is over cannot be evaluated."""
    rnd = rigged_round([("10", "8")], ("9", "7"), draws=("2",))
    rnd.stand()
    rnd.play_dealer()
    assert rnd.is_over
    with pytest.raises(ValueError, match="turn is over"):
        ProbabilityEngine(rnd)


def test_rejects_a_dealer_blackjack() -> None:
    """A natural blackjack for the dealer ends the player's turn immediately."""
    rnd = rigged_round([("5", "6")], ("A", "K"))
    with pytest.raises(ValueError, match="turn is over"):
        ProbabilityEngine(rnd)


def test_rejects_a_player_blackjack() -> None:
    """A natural blackjack leaves no hit/stand decision."""
    rnd = rigged_round([("10", "8")], ("9", "7"))
    rnd.seats[0].hand.cards = [Card("A", "♠"), Card("K", "♥")]
    with pytest.raises(ValueError, match="no hit/stand decision"):
        ProbabilityEngine(rnd)


def test_rejects_a_player_hand_of_21() -> None:
    """A three-card 21 also leaves no decision."""
    rnd = rigged_round([("7", "7")], ("9", "7"))
    rnd.seats[0].hand.add_card(Card("7", "♥"))
    assert rnd.seats[0].hand.value == 21
    with pytest.raises(ValueError, match="no hit/stand decision"):
        ProbabilityEngine(rnd)


def test_rejects_a_dealer_with_more_than_two_cards() -> None:
    """The dealer must have exactly two initial cards."""
    rnd = rigged_round([("10", "8")], ("9", "7"))
    rnd.dealer_hand.add_card(Card("2", "♥"))
    with pytest.raises(ValueError, match="exactly two"):
        ProbabilityEngine(rnd)


# --- state extraction ------------------------------------------------------

def test_reads_upcard_unseen_cards_and_player_hand() -> None:
    """The unseen pool is the remaining deck plus the dealer's hole card."""
    rnd = rigged_round([("K", "Q")], ("10", "7"), draws=("2",))
    engine = ProbabilityEngine(rnd)

    assert engine.upcard_rank == "10"
    assert engine.player_total == 20
    assert engine.player_soft_aces == 0

    counts = dict(zip(RANKS, engine.counts))
    assert counts["2"] == 1      # still in the deck
    assert counts["7"] == 1      # the dealer's hole card
    assert counts["K"] == counts["Q"] == counts["10"] == 0
    assert sum(engine.counts) == 2


def test_recognises_a_soft_player_hand_and_an_ace_upcard() -> None:
    """Soft hands and an ace upcard are parsed correctly."""
    rnd = rigged_round([("A", "7")], ("A", "5"))
    engine = ProbabilityEngine(rnd)
    assert engine.player_total == 18
    assert engine.player_soft_aces == 1
    assert engine.upcard_rank == "A"


# --- deterministic calculations --------------------------------------------

def test_player_20_stands_against_a_dealer_on_17_or_19() -> None:
    """Dealer ends on 17 (hole 7) or 19 (hole 2 then 7) half the time each."""
    rnd = rigged_round([("K", "Q")], ("10", "7"), draws=("2",))
    advice = ProbabilityEngine(rnd).calculate()

    assert advice.stand == OutcomeProbabilities(1.0, 0.0, 0.0)
    assert advice.hit == OutcomeProbabilities(0.0, 0.0, 1.0)
    assert advice.recommended_action == "STAND"
    assert advice.hit_advantage == pytest.approx(-1.0)


def test_hitting_11_beats_a_dealer_16_when_only_a_ten_is_left() -> None:
    """Hitting 11 draws the last ten, makes 21, and the empty dealer busts."""
    rnd = rigged_round([("5", "6")], ("6", "10"))
    advice = ProbabilityEngine(rnd).calculate()

    assert advice.stand.expected_score == 0.0
    assert advice.hit == OutcomeProbabilities(1.0, 0.0, 0.0)
    assert advice.recommended_action == "HIT"


def test_dealer_blackjack_is_counted_when_the_hole_is_unknown() -> None:
    """With an ace upcard and an unknown hole, a natural is one possible outcome."""
    rnd = rigged_round([("K", "Q")], ("A", "5"), draws=("10",))
    advice = ProbabilityEngine(rnd).calculate()

    # half the time the hole is the ten (natural), otherwise the dealer ends on 16
    assert advice.stand == OutcomeProbabilities(0.5, 0.0, 0.5)
    assert advice.hit == OutcomeProbabilities(0.0, 0.0, 1.0)
    assert advice.recommended_action == "STAND"


def test_dealer_bust_is_a_win_for_a_standing_18() -> None:
    """The dealer always draws to a bust here, so standing wins with certainty."""
    rnd = rigged_round([("10", "8")], ("6", "10"), draws=("10",))
    advice = ProbabilityEngine(rnd).calculate()

    assert advice.stand == OutcomeProbabilities(1.0, 0.0, 0.0)
    assert advice.recommended_action == "STAND"


def test_pushing_is_half_a_point() -> None:
    """Standing on 18 against a dealer on 18 is a certain push."""
    rnd = rigged_round([("10", "8")], ("10", "8"))
    advice = ProbabilityEngine(rnd).calculate()

    assert advice.stand == OutcomeProbabilities(0.0, 1.0, 0.0)
    assert advice.stand.expected_score == pytest.approx(0.5)
    assert advice.recommended_action == "STAND"


def test_hit_then_optimal_continues_when_cards_remain() -> None:
    """After a hit, the engine keeps hitting/standing optimally."""
    rnd = rigged_round([("2", "3")], ("6", "10"), draws=("2",))
    advice = ProbabilityEngine(rnd).calculate()

    assert advice.hit == OutcomeProbabilities(1.0, 0.0, 0.0)
    assert advice.stand == OutcomeProbabilities(0.0, 0.0, 1.0)
    assert advice.recommended_action == "HIT"


def test_hitting_when_no_cards_remain_falls_back_to_standing() -> None:
    """If the hit consumes the last unseen card, the engine stands."""
    rnd = rigged_round([("2", "3")], ("6", "9"))
    advice = ProbabilityEngine(rnd).calculate()

    assert advice.stand == OutcomeProbabilities(0.0, 0.0, 1.0)
    assert advice.hit == OutcomeProbabilities(1.0, 0.0, 0.0)
    assert advice.recommended_action == "HIT"


def test_equal_hit_and_stand_scores_recommend_either() -> None:
    """Both actions always win here, so the recommendation is EITHER."""
    rnd = rigged_round([("5", "6")], ("6", "10"), draws=("10",))
    advice = ProbabilityEngine(rnd).calculate()

    assert advice.hit == OutcomeProbabilities(1.0, 0.0, 0.0)
    assert advice.stand == OutcomeProbabilities(1.0, 0.0, 0.0)
    assert advice.recommended_action == "EITHER"


# --- invariants ------------------------------------------------------------

@pytest.mark.parametrize("players, dealer, draws", [
    ([("K", "Q")], ("10", "7"), ("2",)),
    ([("5", "6")], ("6", "10"), ()),
    ([("K", "Q")], ("A", "5"), ("10",)),
    ([("10", "8")], ("6", "10"), ("10",)),
    ([("10", "8")], ("10", "8"), ()),
    ([("2", "3")], ("6", "10"), ("2",)),
    ([("A", "7")], ("9", "7"), ("2", "3")),
])
def test_outcome_probabilities_are_valid_distributions(
    players: list[Cards], dealer: Cards, draws: tuple[str, ...]
) -> None:
    """Each option's win/push/loss values are non-negative and sum to 1."""
    rnd = rigged_round(players, dealer, draws)
    advice = ProbabilityEngine(rnd).calculate()

    for probs in (advice.hit, advice.stand):
        assert probs.win >= 0.0 and probs.push >= 0.0 and probs.loss >= 0.0
        assert probs.win + probs.push + probs.loss == pytest.approx(1.0)

    assert advice.recommended_action in ("HIT", "STAND", "EITHER")
    assert advice.hit_advantage == pytest.approx(
        advice.hit.expected_score - advice.stand.expected_score
    )


def test_engine_does_not_modify_the_round() -> None:
    """Evaluating a decision must leave the round untouched."""
    rnd = rigged_round([("10", "8")], ("6", "10"), draws=("10", "5"))
    deck_before = list(rnd.deck.cards)
    hand_before = list(rnd.seats[0].hand.cards)
    dealer_before = list(rnd.dealer_hand.cards)
    current_before = rnd.current
    dealer_turn_before = rnd.dealer_turn

    ProbabilityEngine(rnd).calculate()

    assert rnd.deck.cards == deck_before
    assert rnd.seats[0].hand.cards == hand_before
    assert rnd.dealer_hand.cards == dealer_before
    assert rnd.current == current_before
    assert rnd.dealer_turn == dealer_turn_before


def test_calculate_is_deterministic() -> None:
    """Repeated calculations on the same round return the same advice."""
    rnd = rigged_round([("A", "7")], ("9", "7"), draws=("2", "3"))
    engine = ProbabilityEngine(rnd)
    assert engine.calculate() == engine.calculate()


# --- caches and internal branches -----------------------------------------

def test_cached_results_are_reused() -> None:
    """_stand and _optimal return the cached object on repeated calls."""
    rnd = rigged_round([("5", "6")], ("6", "10"))
    engine = ProbabilityEngine(rnd)

    first_stand = engine._stand(engine.player_total, engine.counts)
    second_stand = engine._stand(engine.player_total, engine.counts)
    assert first_stand is second_stand

    first_optimal = engine._optimal(5, 0, engine.counts)
    second_optimal = engine._optimal(5, 0, engine.counts)
    assert first_optimal is second_optimal


def test_hitting_with_an_empty_pool_stands() -> None:
    """_hit_then_optimal returns the standing outcome when nothing is left to draw."""
    rnd = rigged_round([("5", "6")], ("6", "10"))
    engine = ProbabilityEngine(rnd)
    zero_counts = tuple(0 for _ in RANKS)
    result = engine._hit_then_optimal(11, 0, zero_counts)
    assert result == OutcomeProbabilities(1.0, 0.0, 0.0)


def test_optimal_stands_on_a_total_of_21() -> None:
    """_optimal short-circuits to standing once the total reaches 21."""
    rnd = rigged_round([("5", "6")], ("6", "10"))
    engine = ProbabilityEngine(rnd)
    assert engine._optimal(21, 0, engine.counts) == engine._stand(21, engine.counts)