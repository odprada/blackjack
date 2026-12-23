"""A player's seat at the table."""

from dataclasses import dataclass
from ..classes.hand import Hand

TARGET: int = 21

@dataclass
class Seat:
    """
    One player's place at the table.

    Attributes:
        name: Display name.
        hand: The player's hand.
        stood: Whether the player has ended their turn.

    Properties:
        bust: Hand is over 21.
        done: Nothing left to do this round (stood, bust, or already on 21).
        live: Still has to be played against by the dealer (not bust, not a natural blackjack).
    """

    name: str
    hand: Hand
    stood: bool = False

    @property
    def bust(self) -> bool:
        """Whether the player busted."""
        return self.hand.value > TARGET

    @property
    def done(self) -> bool:
        """Whether the player has finished playing by either standing, busting or having a hand value of 21."""
        return self.stood or self.bust or self.hand.value == TARGET

    @property
    def live(self) -> bool:
        """Whether the player's hand is still yet to be compared to the dealer's (The player hasn't busted and doesn't have a blackjack)."""
        return not self.bust and not self.hand.is_blackjack
