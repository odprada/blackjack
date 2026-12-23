from math import comb

from durak_bot.bot import (
    AttackMove, Card, DefendMove, DurakBot, GameState, Move,
    PassMove, TakeMove, RANKS, SUITS, RANK_VALUES,
)

_RV = RANK_VALUES


class OscarDurak(DurakBot):
    """Policy bot with phase-aware strategy + endgame card counting."""

    def __init__(self) -> None:
        self._seen_played: set[Card] = set()

    def get_name(self) -> str:
        return "OscarDurak"

    def on_game_start(self, trump_suit, hand):
        self._seen_played = set()

    def on_round_start(self, round_number):
        pass

    def on_opponent_move(self, move):
        pass

    # ---------------------------------------------------------------- #
    #  Entry point                                                      #
    # ---------------------------------------------------------------- #
    def make_move(self, state: GameState) -> Move:
        # Track every card that has appeared on the table.
        self._seen_played |= self._table_cards_set(state.table)

        if state.is_attacking:
            move = self._attack(state)
            if isinstance(move, AttackMove):
                self._seen_played |= set(move.cards)
            return move
        else:
            move = self._defend(state)
            if isinstance(move, DefendMove):
                for _, card in move.beats:
                    self._seen_played.add(card)
            return move

    # ---------------------------------------------------------------- #
    #  Helpers                                                          #
    # ---------------------------------------------------------------- #
    @staticmethod
    def _full_deck() -> list[Card]:
        return [Card(r, s) for r in RANKS for s in SUITS]

    @staticmethod
    def _table_cards_set(table) -> set[Card]:
        out: set[Card] = set()
        for atk, dfn in table:
            out.add(atk)
            if dfn is not None:
                out.add(dfn)
        return out

    # ---------------------------------------------------------------- #
    #  Attack                                                           #
    # ---------------------------------------------------------------- #
    def _attack(self, state: GameState) -> Move:
        if state.deck_size == 0:
            return self._attack_endgame(state)
        return self._attack_midgame(state)

    def _attack_midgame(self, state: GameState) -> Move:
        """Unchanged from the version that scored 14."""
        hand = list(state.hand)
        room = 6 - len(state.table)
        if not hand or room <= 0:
            return PassMove()

        trump = state.trump_suit
        key = lambda c: (c.suit == trump, _RV[c.rank])

        if state.table:
            ranks = {a.rank for a, _ in state.table}
            matching = sorted((c for c in hand if c.rank in ranks), key=key)
            if not matching:
                return PassMove()
            return AttackMove(cards=tuple(matching[:room]))

        opening = sorted(hand, key=key)[: min(3, room)]
        return AttackMove(cards=tuple(opening))

    def _attack_endgame(self, state: GameState) -> Move:
        """Endgame attack. Uses card counting to force the opponent to take."""
        hand = list(state.hand)
        room = 6 - len(state.table)
        if not hand or room <= 0:
            return PassMove()

        trump = state.trump_suit
        our_hand = set(hand)
        table_set = self._table_cards_set(state.table)
        opp_n = state.opponent_card_count

        if state.table:
            ranks = {a.rank for a, _ in state.table}
            playable = [c for c in hand if c.rank in ranks]
        else:
            playable = hand
        if not playable:
            return PassMove()

        max_attack = min(room, len(playable))

        # ---- Priority 1: force take by card count. ----
        # If we can attack more cards than opp holds, opp cannot defend all
        # (partial defense is disallowed by the engine). Opp must take.
        # Attack the *cheapest* cards so we keep high cards and trumps.
        if max_attack > opp_n:
            ordered = sorted(
                playable, key=lambda c: (c.suit == trump, _RV[c.rank])
            )
            return AttackMove(cards=tuple(ordered[:max_attack]))

        # ---- Priority 2: force take by safety (card counting). ----
        # In endgame every card in `never_seen - our_hand` MUST be in opp's
        # hand: it was never played, so it can't be dead, and the deck is
        # empty, so it isn't in the deck either.
        never_seen = (
            set(self._full_deck()) - self._seen_played - our_hand - table_set
        )
        opp_definite = never_seen
        seen_not_visible = self._seen_played - our_hand - table_set
        opp_unknown_count = max(0, opp_n - len(opp_definite))

        def safety(card: Card) -> float:
            """Probability opp cannot beat `card`, under card counting."""
            # If opp definitely holds a beater, safety is zero.
            if any(c.beats(card, trump) for c in opp_definite):
                return 0.0
            # Otherwise, count potential beaters in the "played but not
            # visible" pool (dead-or-opp-hand). Hypergeometric.
            potential = sum(1 for c in seen_not_visible if c.beats(card, trump))
            if potential == 0:
                return 1.0
            total = len(seen_not_visible)
            if total == 0 or opp_unknown_count <= 0:
                return 1.0
            if opp_unknown_count > total:
                return 0.0
            non_beat = total - potential
            if non_beat < opp_unknown_count:
                return 0.0
            return comb(non_beat, opp_unknown_count) / comb(total, opp_unknown_count)

        safe_cards = [c for c in playable if safety(c) >= 0.9]
        if safe_cards:
            # Attack with the safe card(s) + fillers up to room.
            # Opp will take everything, so fillers are free growth for opp.
            attack = list(safe_cards[:room])
            for c in playable:
                if len(attack) >= room:
                    break
                if c not in attack:
                    attack.append(c)
            return AttackMove(cards=tuple(attack))

        # ---- Priority 3: empty our hand when opp is longer. ----
        # If hand < opp_n: attacking all forces opp to defend all (or take),
        # and either way our hand empties while opp still has cards -> we win.
        # If hand == opp_n: attacking all risks a both-empty draw (and the
        # engine will loop forever). Skip this branch to avoid that trap.
        if len(playable) == len(hand) and len(hand) != opp_n and len(hand) <= room:
            return AttackMove(cards=tuple(playable))

        # ---- Priority 4: conservative fallback. ----
        low = sorted(playable, key=lambda c: (c.suit == trump, _RV[c.rank]))
        return AttackMove(cards=tuple(low[: min(3, room)]))

    # ---------------------------------------------------------------- #
    #  Defense (unchanged, optimal policy)                              #
    # ---------------------------------------------------------------- #
    def _defend(self, state: GameState) -> Move:
        undefended = state.undefended_cards
        if not undefended:
            return TakeMove()

        trump = state.trump_suit
        remaining = list(state.hand)
        beats: list[tuple[Card, Card]] = []

        for atk in sorted(undefended, key=lambda a: -_RV[a.rank]):
            cands = sorted(
                (c for c in remaining if c.beats(atk, trump)),
                key=lambda c: (c.suit == trump, _RV[c.rank]),
            )
            if not cands:
                return TakeMove()
            chosen = cands[0]
            remaining.remove(chosen)
            beats.append((atk, chosen))

        return DefendMove(beats=tuple(beats))


Bot = OscarDurak