"""Constants of the interface: sizes, asset paths, colours and timings."""

from pathlib import Path

from ..round import MAX_PLAYERS, OUTCOMES

DESIGN_W: int
DESIGN_H: int
DESIGN_W, DESIGN_H = 1440, 800

ASSETS: Path = Path(__file__).resolve().parents[3] / "assets"
MAT_PATH: Path = ASSETS / "mat.jpg"
MAT_PATHS: dict[int, Path] = {n: ASSETS / f"mat_{n}.jpg" for n in range(1, MAX_PLAYERS + 1)}
CARDS_DIR: Path = ASSETS / "cards"
CARDBACK_PATH: Path = CARDS_DIR / "back.png"

PATHS: dict[str, Path] = {
    f"{rank}{suit_symbol}": CARDS_DIR / f"{rank}{suit}.png"
    for rank in ["A", *map(str, range(2, 11)), "J", "Q", "K"]
    for suit_symbol, suit in [
        ("♠", "S"),
        ("♥", "H"),
        ("♦", "D"),
        ("♣", "C"),
    ]
}

CAPTION: str = "blackjack"
FPS: int = 165

FONT_NAMES: str = "georgia,dejavuserif,timesnewroman"

TEXT_COLOR: tuple[int, int, int] = (244, 237, 218)
GOLD: tuple[int, int, int] = (224, 184, 98)
GREEN: tuple[int, int, int] = (132, 205, 145)
RED: tuple[int, int, int] = (218, 112, 104)
GREY: tuple[int, int, int] = (177, 171, 153)
OUTCOME_COLORS: dict[str, tuple[int, int, int]] = {
    OUTCOMES["p_w"]: GREEN,
    OUTCOMES["p_b"]: GOLD,
    OUTCOMES["d_w"]: RED,
    OUTCOMES["t"]: GREY,
}

BUTTON_PALETTES: dict[str, tuple[tuple[int, int, int], ...]] = {
    "hit": ((24, 91, 61), (37, 125, 82), (14, 61, 43)),
    "stand": ((111, 35, 39), (151, 48, 51), (76, 24, 29)),
    "new": ((111, 83, 35), (151, 115, 52), (75, 55, 27)),
    "menu": ((31, 54, 49), (48, 78, 67), (20, 38, 34)),
    "default": ((25, 91, 62), (39, 124, 83), (15, 61, 43)),
}
BUTTON_DISABLED: tuple[int, int, int] = (48, 57, 49)
BUTTON_SHADOW: tuple[int, int, int] = (10, 20, 15)
BUTTON_TEXT_COLOR: tuple[int, int, int] = (250, 241, 218)
BUTTON_TEXT_DISABLED: tuple[int, int, int] = (133, 137, 121)
BUTTON_GOLD: tuple[int, int, int] = (202, 164, 91)

DEAL_MS: int = 260
DEAL_STAGGER_MS: int = 140
FLIP_MS: int = 320
DEALER_PAUSE_MS: int = 450
DEALER_DRAW_MS: int = 650
BOT_THINK_MS: int = 1200
