from __future__ import annotations

from itertools import combinations
from random import Random
from typing import Sequence

from durak_bot.bot import (
    AttackMove, Card, DefendMove, DurakBot, GameState, Move,
    PassMove, TakeMove, RANKS, SUITS, RANK_VALUES,
)


class OscarDurak(DurakBot):
    """Determinization + round search. Original algorithm, bounded for speed."""

    def __init__(self, samples: int = 16, seed: int = 20261223) -> None:
        self.samples = max(8, samples)
        self.rng = Random(seed)
        self._def_cache: dict = {}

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

    # ---- Candidate generation (original logic) ------------------------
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
        # Cap: lowest cards, up to 4 cards, <= 24 combos.
        ps = sorted(playable, key=lambda c: RANK_VALUES[c.rank])
        candidates: list[tuple[Card, ...]] = []
        for size in range(1, min(room, len(ps), 4) + 1):
            for combo in combinations(ps, size):
                candidates.append(combo)
                if len(candidates) >= 24:
                    break
            if len(candidates) >= 24:
                break

        best_move: Move = PassMove() if state.table else AttackMove((ps[0],))
        best_score = self._evaluate_pass(state, worlds) if state.table else float("-inf")
        for combo in candidates:
            remaining = [c for c in hand if c not in combo]
            score = 0.0
            for opp_hand, deck in worlds:
                table = list(state.table) + [(c, None) for c in combo]
                score += self._round_search(
                    remaining, opp_hand, table, deck, "attacker", state.trump_suit,
                )
            score /= len(worlds)
            score -= self._commitment_cost(combo, hand, state.trump_suit)
            if score > best_score:
                best_score, best_move = score, AttackMove(cards=tuple(combo))
        return best_move

    def _choose_defence(self, state: GameState) -> Move:
        attacks = [a for a, d in state.table if d is None]
        if not attacks:
            return TakeMove()
        worlds = self._sample_worlds(state)
        options = self._defence_options(state.hand, attacks, state.trump_suit)
        candidates: list[Move] = [TakeMove()]
        candidates.extend(DefendMove(beats=o) for o in options)

        best_move: Move = candidates[0]
        best_score = float("-inf")
        for move in candidates:
            score = 0.0
            for opp_hand, deck in worlds:
                our_hand = list(state.hand)
                table = list(state.table)
                if isinstance(move, TakeMove):
                    our_hand.extend(self._table_cards(table))
                    val = self._after_round(
                        our_hand, opp_hand, deck, state.trump_suit,
                        "defender", "attacker",
                    )
                else:
                    for atk, card in move.beats:
                        our_hand.remove(card)
                        self._set_defence(table, atk, card)
                    val = self._round_search(
                        our_hand, opp_hand, table, deck,
                        "defender", state.trump_suit,
                    )
                score += val
            score /= len(worlds)
            if score > best_score:
                best_score, best_move = score, move
        return best_move

    def _evaluate_pass(self, state, worlds) -> float:
        total = 0.0
        for opp_hand, deck in worlds:
            total += self._after_round(
                list(state.hand), opp_hand, deck, state.trump_suit,
                "attacker", "defender",
            )
        return total / len(worlds)

    # ---- Determinization (unchanged) ---------------------------------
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

    def _sample_worlds(self, state):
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

    # ---- Round search: ORIGINAL, but greedy defense + bounded add-ons
    def _round_search(self, our_hand, opp_hand, table, deck, our_role, trump) -> float:
        our_is_attacker = our_role == "attacker"
        attacker = our_hand if our_is_attacker else opp_hand
        defender = opp_hand if our_is_attacker else our_hand

        while True:
            undefended = [a for a, d in table if d is None]
            if undefended:
                assignments = self._defence_options(defender, undefended, trump)
                take_hand = defender[:] + self._table_cards(table)
                if our_is_attacker:
                    take_value = self._after_round(
                        attacker[:], take_hand, deck[:], trump,
                        our_role, "attacker",
                    )
                else:
                    take_value = self._after_round(
                        take_hand, attacker[:], deck[:], trump,
                        our_role, "attacker",
                    )
                responses = [(take_value, None)]
                for assignment in assignments:
                    trial_def = defender[:]
                    trial_table = table[:]
                    for atk, card in assignment:
                        trial_def.remove(card)
                        self._set_defence(trial_table, atk, card)
                    if our_is_attacker:
                        val = self._after_round(
                            attacker[:], trial_def, deck[:], trump,
                            our_role, "defender",
                        )
                    else:
                        val = self._after_round(
                            trial_def, attacker[:], deck[:], trump,
                            our_role, "defender",
                        )
                    responses.append((val, assignment))
                chosen_value = (min if our_is_attacker else max)(v for v, _ in responses)
                chosen = next(a for v, a in responses if v == chosen_value)
                if chosen is None:
                    defender[:] = defender + self._table_cards(table)
                    return self._after_round(
                        our_hand, opp_hand, deck, trump, our_role, "attacker",
                    )
                for atk, card in chosen:
                    defender.remove(card)
                    self._set_defence(table, atk, card)

            room = 6 - len(table)
            ranks = {a.rank for a, _ in table}
            eligible = [c for c in attacker if c.rank in ranks][:room]
            if not eligible or room <= 0:
                return self._after_round(
                    our_hand, opp_hand, deck, trump, our_role, "defender",
                )
            eligible.sort(key=lambda c: self._attack_strength(c, trump), reverse=True)
            for card in eligible[:2]:  # BOUND: max 2 add-ons per pass
                attacker.remove(card)
                table.append((card, None))

    # ---- After round (unchanged) -------------------------------------
    def _after_round(self, our_hand, opp_hand, deck, trump, our_role, next_role):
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

    # ---- Defense options: greedy, cached ------------------------------
    def _defence_options(self, hand, attacks, trump):
        key = (frozenset(hand), tuple(attacks), trump)
        cached = self._def_cache.get(key)
        if cached is not None:
            return cached
        result = self._greedy_defence(hand, attacks, trump)
        options = [] if result is None else [tuple(result)]
        self._def_cache[key] = options
        return options

    def _greedy_defence(self, hand, attacks, trump):
        remaining = list(hand)
        beats = []
        for atk in sorted(attacks, key=lambda a: -RANK_VALUES[a.rank]):
            best = None
            for c in remaining:
                if c.beats(atk, trump):
                    if best is None or self._card_cost(c, trump) < self._card_cost(best, trump):
                        best = c
            if best is None:
                return None
            remaining.remove(best)
            beats.append((atk, best))
        return beats

    @staticmethod
    def _set_defence(table, attack, card):
        for i, (a, d) in enumerate(table):
            if a == attack and d is None:
                table[i] = (a, card)
                return

    # ---- Heuristics (same as your original) ---------------------------
    def _card_cost(self, card, trump):
        rank = RANK_VALUES[card.rank]
        cost = 0.12 + 0.045 * rank
        if card.suit == trump:
            cost += 0.85 + 0.035 * rank
        return cost

    def _commitment_cost(self, combo, hand, trump):
        cost = sum(self._card_cost(c, trump) for c in combo)
        ranks = {c.rank for c in combo}
        for rank in ranks:
            if sum(c.rank == rank for c in hand) >= 2 and sum(c.rank == rank for c in combo) == 1:
                cost -= 0.035
        return 0.10 * cost

    @staticmethod
    def _attack_strength(card, trump):
        return RANK_VALUES[card.rank] + (1.8 if card.suit == trump else 0.0)

    def _hand_score(self, hand, trump):
        if not hand:
            return -1000.0
        score = 2.0 * len(hand)
        for card in hand:
            rank = RANK_VALUES[card.rank]
            score += 0.055 * rank
            if card.suit == trump:
                score -= 0.18 + 0.018 * rank
        return score


Bot = OscarDurak