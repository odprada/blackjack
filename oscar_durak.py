from __future__ import annotations

from itertools import combinations
from random import Random
from typing import Sequence

from durak_bot.bot import (
    AttackMove, Card, DefendMove, DurakBot, GameState, Move,
    PassMove, TakeMove, RANKS, SUITS, RANK_VALUES,
)

_RV = RANK_VALUES  # local alias


class OscarDurak(DurakBot):
    """Determinization + shallow round search + heuristic evaluation."""

    def __init__(self, samples: int = 16, seed: int = 20261223) -> None:
        self.samples = max(8, samples)
        self.rng = Random(seed)
        self._def_cache: dict[tuple, list[tuple[tuple[Card, Card], ...]]] = {}

    def get_name(self) -> str:
        return "OscarDurak"

    def on_game_start(self, trump_suit: str, hand: tuple[Card, ...]) -> None:
        self._def_cache.clear()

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

        worlds = self._sample_worlds(state)
        trump = state.trump_suit

        # Cap candidate combos: lowest cards per rank, up to 4 cards, <=20 combos.
        ps = sorted(playable, key=self._card_key)
        candidates: list[tuple[Card, ...]] = []
        max_cards = min(room, len(ps), 4)
        for size in range(1, max_cards + 1):
            for combo in combinations(ps, size):
                candidates.append(combo)
                if len(candidates) >= 20:
                    break
            if len(candidates) >= 20:
                break

        best_move: Move = PassMove() if state.table else AttackMove((ps[0],))
        best_score = self._eval_pass(state, worlds) if state.table else float("-inf")

        for combo in candidates:
            remaining = [c for c in hand if c not in combo]
            score = 0.0
            for opp_hand, deck in worlds:
                score += self._round_search(
                    our_hand=remaining, opp_hand=opp_hand,
                    table=[(c, None) for c in combo],
                    deck=deck, our_role="attacker", trump=trump,
                )
            score /= len(worlds)
            score -= self._commitment_cost(combo, hand, trump)
            if score > best_score:
                best_score, best_move = score, AttackMove(cards=tuple(combo))
        return best_move

    def _eval_pass(self, state: GameState, worlds) -> float:
        total = 0.0
        for opp_hand, deck in worlds:
            total += self._after_round(
                list(state.hand), opp_hand, deck, state.trump_suit,
                our_role="attacker", next_role="defender",
            )
        return total / len(worlds)

    # ---------------------------------------------------------------- #
    #  Defence                                                          #
    # ---------------------------------------------------------------- #
    def _choose_defence(self, state: GameState) -> Move:
        attacks = [a for a, d in state.table if d is None]
        if not attacks:
            return TakeMove()

        worlds = self._sample_worlds(state)
        trump = state.trump_suit
        options = self._defence_options(state.hand, attacks, trump)

        # Take is always a candidate.
        best_move: Move = TakeMove()
        best_score = float("-inf")

        for opt in [None] + options:  # None == take
            score = 0.0
            for opp_hand, deck in worlds:
                our_hand = list(state.hand)
                table = list(state.table)
                if opt is None:
                    our_hand.extend(self._table_cards(table))
                    val = self._after_round(
                        our_hand, opp_hand, deck, trump,
                        our_role="defender", next_role="attacker",
                    )
                else:
                    for atk, card in opt:
                        our_hand.remove(card)
                        self._set_defence(table, atk, card)
                    val = self._round_search(
                        our_hand=our_hand, opp_hand=opp_hand, table=table,
                        deck=deck, our_role="defender", trump=trump,
                    )
                score += val
            score /= len(worlds)
            if score > best_score:
                best_score, best_move = score, (TakeMove() if opt is None else DefendMove(beats=opt))
        return best_move

    # ---------------------------------------------------------------- #
    #  Round search (kept, but bounded)                                 #
    # ---------------------------------------------------------------- #
    def _round_search(self, our_hand, opp_hand, table, deck, our_role, trump) -> float:
        """Resolve current round with greedy-but-competent opponent modeling.

        Bounded: at most 6 table cards, one defense pass, one add-on pass.
        """
        our_is_attacker = our_role == "attacker"
        attacker = our_hand if our_is_attacker else opp_hand
        defender = opp_hand if our_is_attacker else our_hand

        # --- defense pass ---
        undefended = [a for a, d in table if d is None]
        if undefended:
            assignment = self._greedy_defence(defender, undefended, trump)
            take_hand = defender + self._table_cards(table)
            if our_is_attacker:
                take_val = self._after_round(
                    attacker, take_hand, deck, trump,
                    our_role=our_role, next_role="attacker",
                )
            else:
                take_val = self._after_round(
                    take_hand, attacker, deck, trump,
                    our_role=our_role, next_role="attacker",
                )
            if assignment is None:
                defender[:] = take_hand
                return take_val

            trial_def = defender[:]
            for atk, card in assignment:
                trial_def.remove(card)
            if our_is_attacker:
                def_val = self._after_round(
                    attacker, trial_def, deck, trump,
                    our_role=our_role, next_role="defender",
                )
            else:
                def_val = self._after_round(
                    trial_def, attacker, deck, trump,
                    our_role=our_role, next_role="defender",
                )
            # Opponent picks response worst for us; we pick best for us.
            chosen_val, chosen = (
                (min(take_val, def_val), "take" if take_val < def_val else "def")
                if our_is_attacker else
                (max(take_val, def_val), "take" if take_val > def_val else "def")
            )
            if chosen == "take":
                defender[:] = take_hand
                return chosen_val
            for atk, card in assignment:
                defender.remove(card)
                self._set_defence(table, atk, card)

        # --- add-on pass: attacker adds matching cards (once) ---
        room = 6 - len(table)
        ranks = {a.rank for a, _ in table}
        eligible = [c for c in attacker if c.rank in ranks][:room]
        eligible.sort(key=lambda c: self._attack_strength(c, trump), reverse=True)
        for card in eligible[:2]:  # cap add-ons to keep it cheap
            attacker.remove(card)
            table.append((card, None))

        # If we added cards, defender must respond once more (bounded).
        if eligible:
            new_undef = [a for a, d in table if d is None]
            if new_undef:
                assignment = self._greedy_defence(defender, new_undef, trump)
                if assignment is None:
                    defender.extend(self._table_cards(table))
                    return self._after_round(
                        our_hand, opp_hand, deck, trump,
                        our_role=our_role, next_role="attacker",
                    )
                for atk, card in assignment:
                    defender.remove(card)
                    self._set_defence(table, atk, card)

        return self._after_round(
            our_hand, opp_hand, deck, trump,
            our_role=our_role, next_role="defender",
        )

    def _after_round(self, our_hand, opp_hand, deck, trump, our_role, next_role) -> float:
        attacker = our_hand if our_role == "attacker" else opp_hand
        defender = opp_hand if our_role == "attacker" else our_hand
        for hand in (attacker, defender):
            while len(hand) < 6 and deck:
                hand.append(deck.pop(0))
        if not deck:
            if not our_hand and opp_hand:
                return 1000.0
            if not opp_hand and our_hand:
                return -1000.0
            if not our_hand and not opp_hand:
                return 0.0
        tempo = 0.08 if next_role == our_role else -0.08
        return self._hand_score(opp_hand, trump) - self._hand_score(our_hand, trump) + tempo

    # ---------------------------------------------------------------- #
    #  Defense matching (greedy, cached)                                #
    # ---------------------------------------------------------------- #
    def _greedy_defence(self, hand, attacks, trump):
        """Cheapest full matching, strongest attacks first. None if impossible."""
        key = (frozenset(hand), tuple(sorted(attacks, key=lambda c: (-_RV[c.rank], c.suit))), trump)
        cached = self._def_cache.get(key)
        if cached is not None:
            return cached[0] if cached else None

        remaining = list(hand)
        beats: list[tuple[Card, Card]] = []
        for atk in sorted(attacks, key=lambda a: -_RV[a.rank]):
            best = None
            for c in remaining:
                if c.beats(atk, trump):
                    if best is None or self._card_key(c) < self._card_key(best):
                        best = c
            if best is None:
                self._def_cache[key] = []
                return None
            remaining.remove(best)
            beats.append((atk, best))
        result = beats
        self._def_cache[key] = [tuple(result)]
        return result

    # ---------------------------------------------------------------- #
    #  Determinization                                                  #
    # ---------------------------------------------------------------- #
    @staticmethod
    def _full_deck():
        return [Card(r, s) for r in RANKS for s in SUITS]

    @staticmethod
    def _table_cards(table):
        out = []
        for a, d in table:
            out.append(a)
            if d is not None:
                out.append(d)
        return out

    def _sample_worlds(self, state: GameState):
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

    @staticmethod
    def _set_defence(table, attack, card):
        for i, (a, d) in enumerate(table):
            if a == attack and d is None:
                table[i] = (a, card)
                return

    # ---------------------------------------------------------------- #
    #  Heuristics (tuned)                                               #
    # ---------------------------------------------------------------- #
    @staticmethod
    def _card_key(card: Card):
        return (RANK_VALUES[card.rank], 0 if card.suit != "" else 0)

    def _card_cost(self, card: Card, trump: str) -> float:
        rv = _RV[card.rank]
        cost = 0.12 + 0.045 * rv
        if card.suit == trump:
            cost += 0.85 + 0.035 * rv
        return cost

    def _commitment_cost(self, combo, hand, trump):
        cost = sum(self._card_cost(c, trump) for c in combo)
        ranks = {c.rank for c in combo}
        for rank in ranks:
            if sum(c.rank == rank for c in hand) >= 2 and sum(c.rank == rank for c in combo) == 1:
                cost -= 0.035
        return 0.10 * cost

    @staticmethod
    def _attack_strength(card: Card, trump: str) -> float:
        return _RV[card.rank] + (1.8 if card.suit == trump else 0.0)

    def _hand_score(self, hand, trump) -> float:
        """Lower is better."""
        if not hand:
            return -1000.0
        score = 2.0 * len(hand)
        for card in hand:
            r = _RV[card.rank]
            score += 0.055 * r
            if card.suit == trump:
                score -= 0.18 + 0.018 * r
        return score


Bot = OscarDurak