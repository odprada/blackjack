from pathlib import Path

from ..round import MAX_PLAYERS, OUTCOMES

DESIGN_W, DESIGN_H = 1440, 800

ASSETS = Path(__file__).resolve().parents[3] / "assets"
MAT_PATH = ASSETS / "mat.jpg"
MAT_PATHS = {n: ASSETS / f"mat_{n}.jpg" for n in range(1, MAX_PLAYERS + 1)}
CARDS_DIR = ASSETS / "cards"
CARDBACK_PATH = CARDS_DIR / "back.png"

PATHS = {
    f"{rank}{suit_symbol}": CARDS_DIR / f"{rank}{suit}.png"
    for rank in ["A", *map(str, range(2, 11)), "J", "Q", "K"]
    for suit_symbol, suit in [
        ("♠", "S"),
        ("♥", "H"),
        ("♦", "D"),
        ("♣", "C"),
    ]
}

CAPTION = "blackjack"
FPS = 165

FONT_NAMES = "georgia,dejavuserif,timesnewroman"

TEXT_COLOR = (244, 237, 218)
GOLD = (224, 184, 98)
GREEN = (132, 205, 145)
RED = (218, 112, 104)
GREY = (177, 171, 153)
OUTCOME_COLORS = {
    OUTCOMES["p_w"]: GREEN,
    OUTCOMES["p_b"]: GOLD,
    OUTCOMES["d_w"]: RED,
    OUTCOMES["t"]: GREY,
}

BUTTON_PALETTES = {
    "hit": ((24, 91, 61), (37, 125, 82), (14, 61, 43)),
    "stand": ((111, 35, 39), (151, 48, 51), (76, 24, 29)),
    "new": ((111, 83, 35), (151, 115, 52), (75, 55, 27)),
    "menu": ((31, 54, 49), (48, 78, 67), (20, 38, 34)),
    "default": ((25, 91, 62), (39, 124, 83), (15, 61, 43)),
}
BUTTON_DISABLED = (48, 57, 49)
BUTTON_SHADOW = (10, 20, 15)
BUTTON_TEXT_COLOR = (250, 241, 218)
BUTTON_TEXT_DISABLED = (133, 137, 121)
BUTTON_GOLD = (202, 164, 91)

DEAL_MS = 260
DEAL_STAGGER_MS = 140
FLIP_MS = 320
DEALER_PAUSE_MS = 450
DEALER_DRAW_MS = 650
BOT_THINK_MS = 1200
