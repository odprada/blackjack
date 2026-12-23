"""Tests for the card module."""

import dataclasses

import pytest

from src.classes.card import FACE_RANKS, RANKS, SUITS, Card


# --- card_value ------------------------------------------------------------

@pytest.mark.parametrize("rank, expected", [
    ("2", 2), ("3", 3), ("4", 4), ("5", 5), ("6", 6),
    ("7", 7), ("8", 8), ("9", 9), ("10", 10),
])
def test_number_cards_are_worth_their_face_value(rank: str, expected: int) -> None:
    """Check that number cards are worth their face value."""
    assert Card(rank, "♠").card_value == expected


@pytest.mark.parametrize("rank", ["J", "Q", "K"])
def test_face_cards_are_worth_10(rank: str) -> None:
    """Check that face cards are worth 10."""
    assert Card(rank, "♥").card_value == 10


def test_ace_is_worth_11() -> None:
    """Check that ace is worth 11."""
    assert Card("A", "♦").card_value == 11


@pytest.mark.parametrize("suit", SUITS)
def test_value_does_not_depend_on_suit(suit: str) -> None:
    """Check that value does not depend on suit."""
    assert Card("K", suit).card_value == 10
    assert Card("7", suit).card_value == 7


# --- validation ------------------------------------------------------------

@pytest.mark.parametrize("rank", ["1", "0", "11", "a", "k", "Joker", "", " A"])
def test_invalid_rank_raises(rank: str) -> None:
    """Check that invalid rank raises."""
    with pytest.raises(ValueError, match="Invalid rank"):
        Card(rank, "♠")


def test_non_string_rank_raises() -> None:
    """Check that non string rank raises."""
    with pytest.raises(ValueError, match="Invalid rank"):
        Card(10, "♠")  # type: ignore[arg-type]


@pytest.mark.parametrize("suit", ["S", "x", "", "♠♠"])
def test_invalid_suit_raises(suit: str) -> None:
    """Check that invalid suit raises."""
    with pytest.raises(ValueError, match="Invalid suit"):
        Card("A", suit)


def test_every_rank_and_suit_combination_is_valid() -> None:
    """Check that every rank and suit combination is valid."""
    cards = {Card(rank, suit) for rank in RANKS for suit in SUITS}
    assert len(cards) == 52


def test_constants_describe_a_standard_deck() -> None:
    """Check that constants describe a standard deck."""
    assert len(RANKS) == 13
    assert len(SUITS) == 4
    assert set(FACE_RANKS) <= set(RANKS)


# --- equality, hashing, immutability, str ----------------------------------

def test_cards_with_the_same_rank_and_suit_are_equal() -> None:
    """Check that cards with the same rank and suit are equal."""
    assert Card("A", "♠") == Card("A", "♠")


def test_cards_with_a_different_rank_or_suit_are_not_equal() -> None:
    """Check that cards with a different rank or suit are not equal."""
    assert Card("A", "♠") != Card("A", "♥")
    assert Card("A", "♠") != Card("K", "♠")


def test_equal_cards_hash_the_same() -> None:
    """Check that equal cards hash the same."""
    assert len({Card("Q", "♦"), Card("Q", "♦")}) == 1


def test_card_is_immutable() -> None:
    """Check that card is immutable."""
    card = Card("K", "♣")
    with pytest.raises(dataclasses.FrozenInstanceError):
        card.rank = "A"  # type: ignore[misc]


def test_str_is_rank_followed_by_suit() -> None:
    """Check that str is rank followed by suit."""
    assert str(Card("A", "♠")) == "A♠"
    assert str(Card("10", "♥")) == "10♥"