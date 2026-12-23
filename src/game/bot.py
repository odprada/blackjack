"""Rule-based blackjack bot using hit/stand basic strategy."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .round import Round


class BlackjackBot:
    """Choose hit or stand using basic strategy for the project's rules.

    The strategy assumes one standard deck, a dealer who stands on soft 17,
    and a game in which the only player decisions are hit and stand. It does
    not inspect the dealer's hidden card or the undealt deck.
    """

    def choose_action(self, round_state: Round) -> str:
        """Return ``"hit"`` or ``"stand"`` for the active seat.

        The active seat must have a live decision to make. The dealer's first
        card is used as the upcard; the second card is deliberately ignored.
        """
        seat = round_state.active_seat
        if seat is None or round_state.dealer_turn or seat.done:
            raise ValueError("The bot can only act during an active player turn.")

        player_hand = seat.hand
        dealer_upcard = round_state.dealer_hand.cards[0]
        dealer_value = dealer_upcard.card_value

        if player_hand.is_soft:
            return self._soft_action(player_hand.value, dealer_value)
        return self._hard_action(player_hand.value, dealer_value)

    @staticmethod
    def _hard_action(total: int, dealer_value: int) -> str:
        """Choose an action for a hard total under hit/stand-only rules."""
        if total >= 17:
            return "stand"
        if total <= 11:
            return "hit"
        if total == 12:
            return "stand" if 4 <= dealer_value <= 6 else "hit"
        return "stand" if 2 <= dealer_value <= 6 else "hit"

    @staticmethod
    def _soft_action(total: int, dealer_value: int) -> str:
        """Choose an action for a soft total under hit/stand-only rules."""
        if total >= 19:
            return "stand"
        if total == 18:
            return "stand" if dealer_value <= 8 else "hit"
        return "hit"
