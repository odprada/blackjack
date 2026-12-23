"""A shuffleable 52-card deck."""

from .card import Card, RANKS, SUITS
import random

class Deck:
    """
    Attributes
    cards: List of cards contained in the deck, initially a standard 52-card deck.
    seed: Seed for the random module.
    rng: The deck's own random number generator.

    Methods:
    draw: Shows the top card (last element from the card list) and removes it from the deck.
    shuffle: Applies random.shuffle() to the deck's cards.

    """

    def __init__(self, seed: int | None = None) -> None:
        """Build an ordered deck; the seed makes later shuffles reproducible."""
        self.cards: list[Card] = [Card(rank, suit) for suit in SUITS for rank in RANKS]
        self.seed: int | None = seed
        self.rng: random.Random = random.Random(seed)

    def __len__(self) -> int:
        """Return the number of cards left."""
        return len(self.cards)

    def draw(self) -> Card:
        """Remove and return the top card; raise IndexError if the deck is empty."""
        if not self.cards:
            raise IndexError("Deck is already empty.")
        return self.cards.pop()


    def shuffle(self) -> None:
        """Shuffle the remaining cards in place."""
        self.rng.shuffle(self.cards)