from __future__ import annotations

from itertools import combinations
from random import Random
from typing import Iterable, Sequence

from bot import (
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
    """Determinization + tactical search + heuristic evaluation baseline."""

    def __init__(self, samples: int = 48, seed: int = 20261223) -> None:
        """Create the bot.

        ``samples`` controls how many plausible hidden states are evaluated
        per move. Keep it modest initially; tournament benchmarks will tell
        us whether extra samples are worth their runtime.
        """
        self.samples = max(8, samples)
        self.rng = Random(seed)

    def get_name(self) -> str:
        return "OscarDurak"

    def on_game_start(self, trump_suit: str, hand: tuple[Card, ...]) -> None:
        """Hook required by the supplied engine; state is observable directly."""
        del trump_suit, hand

    def on_round_start(self, round_number: int) -> None:
        del round_number

    def on_opponent_move(self, move: Move) -> None:
        """The supplied engine currently does not invoke this optional hook."""
        del move

    def make_move(self, state: GameState) -> Move:
        if state.is_attacking:
            return self._choose_attack(state)
        return self._choose_defence(state)

    # ---- Candidate generation -------------------------------------------------

    def _choose_attack(self, state: GameState) -> Move:
        hand = list(state.hand)
        room = 6 - len(state.table)
        if not hand or room <= 0:
            return PassMove()

        if state.table:
            ranks = {attack.rank for attack, _ in state.table}
            playable = [card for card in hand if card.rank in ranks]
        else:
            # This engine permits arbitrary ranks in a multi-card opening.
            playable = hand
        if not playable:
            return PassMove()

        worlds = self._sample_worlds(state)
        candidates: list[tuple[Card, ...]] = [
            combo
            for size in range(1, min(room, len(playable)) + 1)
            for combo in combinations(playable, size)
        ]

        best_move: Move = PassMove() if state.table else AttackMove((playable[0],))
        best_score = self._evaluate_pass(state, worlds) if state.table else float("-inf")
        for combo in candidates:
            remaining = [card for card in hand if card not in combo]
            score = 0.0
            for opp_hand, deck in worlds:
                table = list(state.table) + [(card, None) for card in combo]
                score += self._round_search(
                    our_hand=remaining.copy(), opp_hand=opp_hand.copy(),
                    table=table, deck=deck.copy(), our_role="attacker",
                    trump=state.trump_suit,
                )
            score /= len(worlds)
            # Small strategic tie-break: preserve scarce trumps and avoid
            # breaking useful rank pairs unless the immediate gain warrants it.
            score -= self._commitment_cost(combo, hand, state.trump_suit)
            if score > best_score:
                best_score = score
                best_move = AttackMove(cards=tuple(combo))
        return best_move

    def _choose_defence(self, state: GameState) -> Move:
        attacks = [attack for attack, defence in state.table if defence is None]
        if not attacks:
            return TakeMove()

        worlds = self._sample_worlds(state)
        options = self._defence_options(state.hand, attacks, state.trump_suit)
        # Taking is always a candidate, even if a full defence is possible.
        candidates: list[Move] = [TakeMove()]
        candidates.extend(DefendMove(beats=assignment) for assignment in options)

        best_move: Move = candidates[0]
        best_score = float("-inf")
        for move in candidates:
            score = 0.0
            for opp_hand, deck in worlds:
                our_hand = list(state.hand)
                table = list(state.table)
                if isinstance(move, TakeMove):
                    our_hand.extend(self._table_cards(table))
                    value = self._after_round(
                        our_hand, opp_hand.copy(), deck.copy(), state.trump_suit,
                        our_role="defender", next_role="attacker",
                    )
                else:
                    for attack, card in move.beats:
                        our_hand.remove(card)
                        self._set_defence(table, attack, card)
                    value = self._round_search(
                        our_hand=our_hand, opp_hand=opp_hand.copy(), table=table,
                        deck=deck.copy(), our_role="defender", trump=state.trump_suit,
                    )
                score += value
            score /= len(worlds)
            if score > best_score:
                best_score, best_move = score, move
        return best_move

    def _evaluate_pass(self, state: GameState, worlds: list[tuple[list[Card], list[Card]]]) -> float:
        total = 0.0
        for opp_hand, deck in worlds:
            total += self._after_round(
                list(state.hand), opp_hand.copy(), deck.copy(), state.trump_suit,
                our_role="attacker", next_role="defender",
            )
        return total / len(worlds)

    # ---- Determinization -------------------------------------------------------

    @staticmethod
    def _full_deck() -> list[Card]:
        return [Card(rank, suit) for rank in RANKS for suit in SUITS]

    @staticmethod
    def _table_cards(table: Sequence[tuple[Card, Card | None]]) -> list[Card]:
        cards: list[Card] = []
        for attack, defence in table:
            cards.append(attack)
            if defence is not None:
                cards.append(defence)
        return cards

    def _sample_worlds(self, state: GameState) -> list[tuple[list[Card], list[Card]]]:
        known = set(state.hand)
        known.update(self._table_cards(state.table))
        unseen = [card for card in self._full_deck() if card not in known]
        opp_n = min(state.opponent_card_count, len(unseen))
        deck_n = min(state.deck_size, max(0, len(unseen) - opp_n))
        worlds = []
        for _ in range(self.samples):
            cards = unseen.copy()
            self.rng.shuffle(cards)
            worlds.append((cards[:opp_n], cards[opp_n:opp_n + deck_n]))
        return worlds

    # ---- Tactical search -------------------------------------------------------

    def _round_search(
        self, our_hand: list[Card], opp_hand: list[Card],
        table: list[tuple[Card, Card | None]], deck: list[Card],
        our_role: str, trump: str,
    ) -> float:
        """Resolve the current round with adversarial tactical choices.

        The opponent is not assumed to be random: at each decision the policy
        chooses the locally best defense/take or throw-in according to the
        same evaluation function. This is a shallow round-level search; the
        sampled hidden state supplies uncertainty about unseen cards.
        """
        our_is_attacker = our_role == "attacker"
        attacker = our_hand if our_is_attacker else opp_hand
        defender = opp_hand if our_is_attacker else our_hand

        while True:
            undefended = [a for a, d in table if d is None]
            if undefended:
                assignments = self._defence_options(defender, undefended, trump)
                # Include taking as an explicit opponent response. A competent
                # defender may prefer the pickup to spending several trumps.
                take_hand = defender.copy() + self._table_cards(table)
                if our_is_attacker:
                    take_value = self._after_round(
                        attacker.copy(), take_hand, deck.copy(), trump,
                        our_role=our_role, next_role="attacker",
                    )
                else:
                    take_value = self._after_round(
                        take_hand, attacker.copy(), deck.copy(), trump,
                        our_role=our_role, next_role="attacker",
                    )
                responses: list[tuple[float, tuple[tuple[Card, Card], ...] | None]] = [
                    (take_value, None)
                ]
                for assignment in assignments:
                    trial_def = defender.copy()
                    trial_table = table.copy()
                    for attack, card in assignment:
                        trial_def.remove(card)
                        self._set_defence(trial_table, attack, card)
                    if our_is_attacker:
                        val = self._after_round(
                            attacker.copy(), trial_def, deck.copy(), trump,
                            our_role=our_role, next_role="defender",
                        )
                    else:
                        val = self._after_round(
                            trial_def, attacker.copy(), deck.copy(), trump,
                            our_role=our_role, next_role="defender",
                        )
                    responses.append((val, assignment))

                # The opponent chooses the response least favorable to us;
                # we choose the response most favorable to us.
                chosen_value = (min if our_is_attacker else max)(v for v, _ in responses)
                chosen = next(a for v, a in responses if v == chosen_value)
                if chosen is None:
                    defender.extend(self._table_cards(table))
                    return self._after_round(
                        our_hand, opp_hand, deck, trump,
                        our_role=our_role, next_role="attacker",
                    )
                for attack, card in chosen:
                    defender.remove(card)
                    self._set_defence(table, attack, card)

            room = 6 - len(table)
            ranks = {attack.rank for attack, _ in table}
            eligible = [card for card in attacker if card.rank in ranks][:room]
            if not eligible or room <= 0:
                return self._after_round(
                    our_hand, opp_hand, deck, trump,
                    our_role=our_role, next_role="defender",
                )
            # Add the cards that are hardest to defend first. This models a
            # competent attacker without an expensive full-game tree.
            eligible.sort(key=lambda c: self._attack_strength(c, trump), reverse=True)
            for card in eligible:
                attacker.remove(card)
                table.append((card, None))

    def _after_round(
        self, our_hand: list[Card], opp_hand: list[Card], deck: list[Card],
        trump: str, our_role: str, next_role: str,
    ) -> float:
        """Apply the engine's attacker-first draw order, then evaluate hands."""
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

    # ---- Card economics and exact matching ------------------------------------

    def _defence_options(
        self, hand: Sequence[Card], attacks: Sequence[Card], trump: str,
    ) -> list[tuple[tuple[Card, Card], ...]]:
        """Enumerate all legal one-to-one defenses (at most six attacks)."""
        if len(attacks) > len(hand):
            return []
        ordered = sorted(attacks, key=lambda a: sum(c.beats(a, trump) for c in hand))
        results: list[tuple[tuple[Card, Card], ...]] = []
        ordered_hand = tuple(sorted(hand, key=lambda c: self._card_cost(c, hand, trump)))
        limit = 128

        def visit(index: int, available: tuple[Card, ...], chosen: tuple[tuple[Card, Card], ...]) -> None:
            if len(results) >= limit:
                return
            if index == len(ordered):
                results.append(chosen)
                return
            attack = ordered[index]
            for card in available:
                if card.beats(attack, trump):
                    visit(index + 1, tuple(c for c in available if c != card), chosen + ((attack, card),))
                    if len(results) >= limit:
                        break

        visit(0, ordered_hand, ())
        return results

    @staticmethod
    def _set_defence(table: list[tuple[Card, Card | None]], attack: Card, card: Card) -> None:
        for i, (a, d) in enumerate(table):
            if a == attack and d is None:
                table[i] = (a, card)
                return

    def _card_cost(self, card: Card, hand: Sequence[Card], trump: str) -> float:
        rank = RANK_VALUES[card.rank]
        cost = 0.12 + 0.045 * rank
        if card.suit == trump:
            cost += 0.85 + 0.035 * rank
        # Keep the last card of a suit when possible: it preserves flexibility.
        if sum(c.suit == card.suit for c in hand) == 1:
            cost += 0.10
        return cost

    def _commitment_cost(self, combo: Sequence[Card], hand: Sequence[Card], trump: str) -> float:
        cost = sum(self._card_cost(c, hand, trump) for c in combo)
        # A pair is useful for future throw-ins; don't split it for a marginal gain.
        ranks = {c.rank for c in combo}
        for rank in ranks:
            if sum(c.rank == rank for c in hand) >= 2 and sum(c.rank == rank for c in combo) == 1:
                cost -= 0.035
        return 0.10 * cost

    @staticmethod
    def _attack_strength(card: Card, trump: str) -> float:
        return RANK_VALUES[card.rank] + (1.8 if card.suit == trump else 0.0)

    def _hand_score(self, hand: Sequence[Card], trump: str) -> float:
        """Lower is better: hand size dominates, then card/trump liabilities."""
        if not hand:
            return -1000.0
        score = 2.0 * len(hand)
        for card in hand:
            rank = RANK_VALUES[card.rank]
            # High cards are harder to shed; trumps are valuable resources,
            # so penalize losing them less in hand evaluation than high non-trumps.
            score += 0.055 * rank
            if card.suit == trump:
                score -= 0.18 + 0.018 * rank
        return score


# Friendly alias for scripts that expect a simple class name.
Bot = OscarDurak
