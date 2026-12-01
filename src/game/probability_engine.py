from dataclasses import dataclass
from functools import lru_cache

from ..classes.card import RANKS


VALUES = {
    "A": 11,
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
    "10": 10,
    "J": 10,
    "Q": 10,
    "K": 10,
}

BUST = 22
DEALER_BLACKJACK = 23


@dataclass(frozen=True)
class OutcomeProbabilities:
    """Probabilities of winning, pushing, or losing from one decision."""

    win: float
    push: float
    loss: float

    @property
    def expected_score(self) -> float:
        """Expected result when a win is 1, a push is 0.5, and a loss is 0."""
        return self.win + 0.5 * self.push


@dataclass(frozen=True)
class Advice:
    """Probability results for the two available player actions."""

    hit: OutcomeProbabilities
    stand: OutcomeProbabilities
    recommended_action: str

    @property
    def hit_advantage(self) -> float:
        """Return the hit score minus the stand score."""
        return self.hit.expected_score - self.stand.expected_score


def _add_card(total: int, soft_aces: int, rank: str) -> tuple[int, int]:
    """Add a card and reduce aces from 11 to 1 when required."""
    total += VALUES[rank]
    if rank == "A":
        soft_aces += 1
    while total > 21 and soft_aces:
        total -= 10
        soft_aces -= 1
    return total, soft_aces


def _hand_state(cards) -> tuple[int, int]:
    """Calculate a hand total and the number of aces still counted as 11."""
    total = 0
    soft_aces = 0
    for card in cards:
        total, soft_aces = _add_card(total, soft_aces, card.rank)
    return total, soft_aces


class ProbabilityEngine:
    """
    Exact blackjack probabilities for one player against one dealer.

    The dealer's hidden card is treated as unknown. The unseen pool therefore
    consists of the actual undealt deck plus the dealer's face-down card.
    The supplied Round is only read; it is never modified.

    After the action being evaluated, the engine assumes optimal play under
    the objective win = 1, push = 0.5, loss = 0. This is not expected-money
    optimization and does not model betting, doubling, or splitting.
    """

    def __init__(self, round_state):
        """Build an evaluator from the current one-player round without mutating it."""
        if len(round_state.seats) != 1:
            raise ValueError("The probability engine is available only in one-player mode.")
        if round_state.dealer_turn or round_state.is_over:
            raise ValueError("The player's turn is over; no decision can be evaluated.")

        self.round = round_state
        self.player = round_state.active_seat
        if self.player is None:
            raise ValueError("There is no active player.")
        if self.player.hand.is_blackjack or self.player.hand.value >= 21:
            raise ValueError("There is no hit/stand decision for this hand.")

        dealer_cards = round_state.dealer_hand.cards
        if len(dealer_cards) != 2:
            raise ValueError("The dealer must have exactly two initial cards.")

        unseen = list(round_state.deck.cards) + [dealer_cards[1]]
        self.counts = tuple(sum(card.rank == rank for card in unseen) for rank in RANKS)
        self.upcard_rank = dealer_cards[0].rank
        self.player_total, self.player_soft_aces = _hand_state(self.player.hand.cards)

        self._dealer_distribution = self._build_dealer_distribution()
        self._stand_cache = {}
        self._optimal_cache = {}

    @staticmethod
    def _normalise(outcomes: tuple[float, float, float]) -> OutcomeProbabilities:
        """Normalize win, push, and loss weights into probabilities."""
        total = sum(outcomes)
        if total == 0:
            return OutcomeProbabilities(0.0, 0.0, 0.0)
        return OutcomeProbabilities(*(value / total for value in outcomes))

    def _build_dealer_distribution(self):
        """Create a cached function for the dealer final-total distribution."""
        @lru_cache(maxsize=None)
        def play(total: int, soft_aces: int, counts: tuple[int, ...]):
            """Recursively draw for the dealer until standing or busting."""
            if total >= 17:
                return ((total, 1.0),)

            remaining = sum(counts)
            if remaining == 0:
                return ((total, 1.0),)

            result = {}
            for index, count in enumerate(counts):
                if not count:
                    continue
                rank = RANKS[index]
                next_counts = list(counts)
                next_counts[index] -= 1
                next_total, next_soft = _add_card(total, soft_aces, rank)
                if next_total > 21:
                    branches = ((BUST, 1.0),)
                else:
                    branches = play(next_total, next_soft, tuple(next_counts))
                probability = count / remaining
                for outcome, branch_probability in branches:
                    result[outcome] = result.get(outcome, 0.0) + probability * branch_probability
            return tuple(result.items())

        @lru_cache(maxsize=None)
        def distribution(counts: tuple[int, ...]):
            """Average dealer outcomes over every possible hidden card."""
            remaining = sum(counts)
            if remaining == 0:
                return ((BUST, 1.0),)

            up_total, up_soft = _add_card(0, 0, self.upcard_rank)
            result = {}
            for index, count in enumerate(counts):
                if not count:
                    continue
                hole_rank = RANKS[index]
                next_counts = list(counts)
                next_counts[index] -= 1
                next_counts = tuple(next_counts)

                is_natural = (
                    (self.upcard_rank == "A" and VALUES[hole_rank] == 10)
                    or (VALUES[self.upcard_rank] == 10 and hole_rank == "A")
                )
                if is_natural:
                    branches = ((DEALER_BLACKJACK, 1.0),)
                else:
                    total, soft = _add_card(up_total, up_soft, hole_rank)
                    branches = play(total, soft, next_counts)

                probability = count / remaining
                for outcome, branch_probability in branches:
                    result[outcome] = result.get(outcome, 0.0) + probability * branch_probability
            return tuple(result.items())

        return distribution

    def _stand(self, total: int, counts: tuple[int, ...]) -> OutcomeProbabilities:
        """Calculate the player's outcome probabilities when standing."""
        key = (total, counts)
        cached = self._stand_cache.get(key)
        if cached is not None:
            return cached

        win = push = loss = 0.0
        for dealer_total, probability in self._dealer_distribution(counts):
            if dealer_total == DEALER_BLACKJACK:
                loss += probability
            elif dealer_total == BUST or total > dealer_total:
                win += probability
            elif total == dealer_total:
                push += probability
            else:
                loss += probability

        result = OutcomeProbabilities(win, push, loss)
        self._stand_cache[key] = result
        return result

    def _hit_then_optimal(
        self, total: int, soft_aces: int, counts: tuple[int, ...]
    ) -> OutcomeProbabilities:
        """Draw one card, then continue with the best hit/stand decisions."""
        remaining = sum(counts)
        if remaining == 0:
            return self._stand(total, counts)

        win = push = loss = 0.0
        for index, count in enumerate(counts):
            if not count:
                continue
            rank = RANKS[index]
            next_counts = list(counts)
            next_counts[index] -= 1
            next_counts = tuple(next_counts)
            next_total, next_soft = _add_card(total, soft_aces, rank)
            probability = count / remaining

            if next_total > 21:
                branch = OutcomeProbabilities(0.0, 0.0, 1.0)
            elif next_total == 21:
                branch = self._stand(next_total, next_counts)
            else:
                branch = self._optimal(next_total, next_soft, next_counts)

            win += probability * branch.win
            push += probability * branch.push
            loss += probability * branch.loss

        return OutcomeProbabilities(win, push, loss)

    def _optimal(
        self, total: int, soft_aces: int, counts: tuple[int, ...]
    ) -> OutcomeProbabilities:
        """Choose hit or stand recursively to maximize the expected score."""
        key = (total, soft_aces, counts)
        cached = self._optimal_cache.get(key)
        if cached is not None:
            return cached

        stand = self._stand(total, counts)
        if total >= 21 or sum(counts) == 0:
            self._optimal_cache[key] = stand
            return stand

        hit = self._hit_then_optimal(total, soft_aces, counts)
        result = hit if hit.expected_score > stand.expected_score else stand
        self._optimal_cache[key] = result
        return result

    def calculate(self) -> Advice:
        """Return exact outcome probabilities for hitting now and standing now."""
        stand = self._stand(self.player_total, self.counts)
        hit = self._hit_then_optimal(
            self.player_total, self.player_soft_aces, self.counts
        )

        if hit.expected_score > stand.expected_score:
            recommendation = "HIT"
        elif stand.expected_score > hit.expected_score:
            recommendation = "STAND"
        else:
            recommendation = "EITHER"

        return Advice(hit, stand, recommendation)
