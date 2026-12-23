"""Pure helpers used by the table view, plus config sanity checks."""

import pytest

from src.classes.card import Card
from src.classes.hand import Hand
from src.game.gui.config import BUTTON_PALETTES, OUTCOME_COLORS, PATHS
from src.game.gui.table_view import ease_out, hand_label
from src.game.round import OUTCOMES


def hand(*ranks: str) -> Hand:
    """Build a hand from ranks only."""
    return Hand([Card(r, "♠") for r in ranks])


# --- ease_out --------------------------------------------------------------

def test_ease_out_endpoints_and_midpoint() -> None:
    """ease_out maps 0 to 0, 1 to 1 and 0.5 to 0.875."""
    assert ease_out(0.0) == pytest.approx(0.0)
    assert ease_out(1.0) == pytest.approx(1.0)
    assert ease_out(0.5) == pytest.approx(0.875)


def test_ease_out_is_monotonic() -> None:
    """The curve never goes backwards."""
    values = [ease_out(t / 10) for t in range(11)]
    assert values == sorted(values)


# --- hand_label ------------------------------------------------------------

@pytest.mark.parametrize("ranks, expected", [
    (("A", "K"), "Blackjack"),
    (("K", "7"), "17"),
    (("A", "6"), "Soft 17"),
    (("A", "7"), "Soft 18"),
    (("K", "Q", "5"), "25 Bust"),
    (("A", "6", "10"), "17"),          # ace forced down: hard
    (("5", "6", "10"), "21"),
])
def test_hand_label(ranks: tuple[str, ...], expected: str) -> None:
    """hand_label distinguishes blackjack, soft, hard and bust."""
    assert hand_label(hand(*ranks)) == expected


# --- config sanity ---------------------------------------------------------

def test_paths_cover_all_52_cards() -> None:
    """There is one image path for every rank and suit symbol."""
    assert len(PATHS) == 52
    assert all(path.name.endswith(".png") for path in PATHS.values())
    assert PATHS["A♠"].name == "AS.png"
    assert PATHS["10♣"].name == "10C.png"
    assert PATHS["K♥"].name == "KH.png"
    assert PATHS["2♦"].name == "2D.png"


def test_outcome_colors_cover_every_outcome() -> None:
    """Each OUTCOMES message has a colour."""
    assert set(OUTCOME_COLORS) == set(OUTCOMES.values())


def test_button_palettes_have_base_highlight_and_shade() -> None:
    """Every palette entry has three RGB triples, including the default."""
    assert {"hit", "stand", "new", "menu", "default"} <= set(BUTTON_PALETTES)
    for palette in BUTTON_PALETTES.values():
        assert len(palette) == 3
        assert all(len(rgb) == 3 for rgb in palette)