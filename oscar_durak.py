from __future__ import annotations

from itertools import combinations
from random import Random
from typing import Sequence

from durak_bot.bot import (
    AttackMove,
    Card,
    DefendMove,
    DurakBot,
    GameState,
    Move,
    PassMove,
    TakeMove,
    RANKS,
    SUITS,
    RANK_VALUES,
)


class OscarDurak(DurakBot):
    """Fast determinization + shallow tactical evaluation baseline."""

    def __init__(self, samples: int = 12, seed: int = 20261223) -> None:
        self.samples = max(4, samples)
        self.rng = Random(seed)
        self._defence_cache: dict[tuple, list[tuple[tuple[Card, Card], ...]]] = {}

    def get_name(self) -> str:
        return "OscarDurak"

    # --- required hooks ---
    def on_game_start(self, trump_suit: str, hand: tuple[Card, ...]) -> None:
        self._defence_cache.clear()

    def on_round_start(self, round_number: int) -> None:
        pass

    def on_opponent_move(self, move: Move) -> None:
        pass

    def make_move(self, state: GameState) -> Move:
        if state.is_attacking:
            return self._choose_attack(state)
        return self._choose_defence(state)

    # ---------------------------------------------------------------- #
    #  Attack                                                           #
    # ---------------------------------------------------------------- #
    def _choose_attack(self, state: GameState) -> Move:
        hand = list(state.hand)
        room = 6 - len(state.table)
        if not hand or room <= 0:
            return PassMove()

        if state.table:
            ranks = {a.rank for a, _ in state.table}
            playable = [c for c in hand if c.rank in ranks]
        else:
            playable = hand
        if not playable:
            return PassMove()

        # Cap candidate combos: keep lowest few cards per rank.
        playable_sorted = sorted(playable, key=self._card_key)
        max_cards = min(room, len(playable_sorted), 4)
        candidates: list[tuple[Card, ...]] = []
        for size in range(1, max_cards + 1):
            candidates.extend(combinations(playable_sorted, size))
            if len(candidates) > 24:
                candidates = candidates[:24]
                break

        worlds = self._sample_worlds(state)

        best_move: Move = PassMove() if state.table else AttackMove((playable_sorted[0],))
        best_score = (
            self._eval_pass_shallow(state, worlds)
            if state.table
            else float("-inf")
        )

        trump = state.trump_suit
        for combo in candidates:
            remaining = [c for c in hand if c not in combo]
            score = 0.0
            for opp_hand, deck in worlds:
                score += self._eval_attack_shallow(
                    remaining, opp_hand, combo, deck, trump
                )
            score /= len(worlds)
            score -= self._commitment_cost(combo, hand, trump)
            if score > best_score:
                best_score = score
                best_move = AttackMove(cards=tuple(combo))
        return best_move

    def _eval_attack_shallow(
        self,
        our_hand: list[Card],
        opp_hand: list[Card],
        combo: tuple[Card, ...],
        deck: list[Card],
        trump: str,
    ) -> float:
        """Cheap 1-ply: assume opponent defends greedily or takes."""
        opp = list(opp_hand)
        table = [(c, None) for c in combo]

        # Greedy defense: for each attack, cheapest card that beats it.
        for atk in combo:
            best = None
            for c in opp:
                if c.beats(atk, trump):
                    if best is None or self._card_key(c) < self._card_key(best):
                        best = c
            if best is None:
                # Opponent takes; our hand stays short, opp bloats.
                return self._hand_score(opp_hand, trump) - self._hand_score(our_hand, trump) + 0.35
            opp.remove(best)

        # All defended: we keep the tempo, but spent cards.
        return self._hand_score(opp, trump) - self._hand_score(our_hand, trump) - 0.05

    def _eval_pass_shallow(
        self, state: GameState, worlds: list[tuple[list[Card], list[Card]]]
    ) -> float:
        trump = state.trump_suit
        ours = list(state.hand)
        total = 0.0
        for opp_hand, _ in worlds:
            total += self._hand_score(opp_hand, trump) - self._hand_score(ours, trump)
        return total / len(worlds) - 0.1

    # ---------------------------------------------------------------- #
    #  Defence                                                          #
    # ---------------------------------------------------------------- #
    def _choose_defence(self, state: GameState) -> Move:
        attacks = [a for a, d in state.table if d is None]
        if not attacks:
            return TakeMove()

        worlds = self._sample_worlds(state)
        trump = state.trump_suit
        hand = list(state.hand)

        # Take option.
        take_score = self._eval_take_shallow(hand, state, worlds)

        # Only consider the *cheapest* full defense assignment (greedy).
        assignment = self._greedy_defence(hand, attacks, trump)
        if assignment is None:
            return TakeMove()

        def_score = 0.0
        for opp_hand, _ in worlds:
            new_hand = hand[:]
            for _, card in assignment:
                new_hand.remove(card)
            def_score += self._hand_score(opp_hand, trump) - self._hand_score(new_hand, trump)
        def_score /= len(worlds)

        # Small bonus for shedding cards / denying opponent cards.
        def_score += 0.1 * len(assignment)

        if def_score >= take_score:
            return DefendMove(beats=tuple(assignment))
        return TakeMove()

    def _eval_take_shallow(
        self,
        hand: list[Card],
        state: GameState,
        worlds: list[tuple[list[Card], list[Card]]],
    ) -> float:
        trump = state.trump_suit
        table_cards = self._table_cards(state.table)
        new_hand = hand + table_cards
        total = 0.0
        for opp_hand, _ in worlds:
            total += self._hand_score(opp_hand, trump) - self._hand_score(new_hand, trump)
        return total / len(worlds) - 0.15

    def _greedy_defence(
        self, hand: Sequence[Card], attacks: Sequence[Card], trump: str
    ) -> list[tuple[Card, Card]] | None:
        """Greedy cheapest full defense; None if impossible."""
        remaining = list(hand)
        beats: list[tuple[Card, Card]] = []
        # Defend strongest attacks first (fewest options).
        for atk in sorted(attacks, key=lambda a: -RANK_VALUES[a.rank]):
            best = None
            for c in remaining:
                if c.beats(atk, trump):
                    if best is None or self._card_key(c) < self._card_key(best):
                        best = c
            if best is None:
                return None
            remaining.remove(best)
            beats.append((atk, best))
        return beats

    # ---------------------------------------------------------------- #
    #  Determinization                                                  #
    # ---------------------------------------------------------------- #
    @staticmethod
    def _full_deck() -> list[Card]:
        return [Card(rank, suit) for rank in RANKS for suit in SUITS]

    @staticmethod
    def _table_cards(table: Sequence[tuple[Card, Card | None]]) -> list[Card]:
        out: list[Card] = []
        for a, d in table:
            out.append(a)
            if d is not None:
                out.append(d)
        return out

    def _sample_worlds(self, state: GameState) -> list[tuple[list[Card], list[Card]]]:
        known = set(state.hand)
        known.update(self._table_cards(state.table))
        unseen = [c for c in self._full_deck() if c not in known]
        opp_n = min(state.opponent_card_count, len(unseen))
        deck_n = min(state.deck_size, max(0, len(unseen) - opp_n))
        worlds = []
        rng = self.rng
        for _ in range(self.samples):
            cards = unseen[:]
            rng.shuffle(cards)
            worlds.append((cards[:opp_n], cards[opp_n:opp_n + deck_n]))
        return worlds

    # ---------------------------------------------------------------- #
    #  Heuristics                                                       #
    # ---------------------------------------------------------------- #
    @staticmethod
    def _card_key(card: Card) -> tuple[int, int]:
        # Higher = more expensive to lose. Trumps and high ranks cost more.
        return (RANK_VALUES[card.rank], 0)

    def _card_cost(self, card: Card, trump: str) -> float:
        rv = RANK_VALUES[card.rank]
        cost = 0.12 + 0.045 * rv
        if card.suit == trump:
            cost += 0.85 + 0.035 * rv
        return cost

    def _commitment_cost(
        self, combo: Sequence[Card], hand: Sequence[Card], trump: str
    ) -> float:
        return 0.10 * sum(self._card_cost(c, trump) for c in combo)

    def _hand_score(self, hand: Sequence[Card], trump: str) -> float:
        if not hand:
            return -1000.0
        score = 2.0 * len(hand)
        rv = RANK_VALUES
        for card in hand:
            r = rv[card.rank]
            score += 0.055 * r
            if card.suit == trump:
                score -= 0.18 + 0.018 * r
        return score


Bot = OscarDurak