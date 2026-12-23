# Blackjack

A Blackjack game with a graphical interface, built with Python and [pygame-ce](https://github.com/pygame-community/pygame-ce). Up to four players, combining human players and algorithmic bots, play against the dealer.

## Features

- One to four players at the table, with at least one human player.
- Local multiplayer: human players take turns on the same computer.
- Algorithmic Blackjack opponents using hit/stand basic strategy.
- Optional probability hints in single-player mode.
- Exact calculations of winning, pushing and losing probabilities.
- Animated card dealing and card flips.
- Automatically scaled interface with adjustable window size.

## Getting Started

### Requirements

- Python 3.10 or newer (developed and tested with Python 3.14).
- pygame-ce.
- pytest (for running the tests).

### Installation

Clone the repository:

```bash
git clone https://github.com/odprada/blackjack.git
cd blackjack
```

Create and activate a virtual environment:

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

Install the dependencies:

```bash
pip install pygame-ce pytest
```

**Important:** Install `pygame-ce` only. The original `pygame` package and `pygame-ce` both provide the `pygame` module and can conflict if installed together.

### Running the game

From the repository root:

```bash
python run_main.py
```

## How to Play

### Setting up the table

The game opens on the setup screen.

Use the `+` and `-` buttons to choose the number of human players and bots. The table supports up to four players in total and requires at least one human player.

Press **Start** to begin. **Reset** returns the setup to one human player and no bots.

When playing with one human player and no bots, you can choose between two modes:

- **Standard:** Play Blackjack normally.
- **Probability hints:** See the probabilities of winning, pushing and losing when choosing Hit or Stand, together with a recommended action.

### Controls

| Screen | Key | Action |
|---|---|---|
| Setup | `Enter` | Start the game |
| Single-player mode | `1` | Select Standard mode |
| Single-player mode | `2` | Select Probability hints |
| Single-player mode | `Esc` | Return to setup |
| Table | `H` | Hit |
| Table | `S` | Stand |
| Table | `N` | Start a new round after the current round ends |
| Table | `M` | Return to setup |

All actions are also available through on-screen buttons.

The window automatically adapts to the screen size. You can manually adjust the scale using the `BLACKJACK_SCALE` environment variable:

```bash
BLACKJACK_SCALE=1.2 python run_main.py
```

## Rules

### Cards and hand values

The game uses a standard 52-card deck, which is shuffled before every round.

- Number cards (2–10) are worth their face value.
- Jacks, Queens and Kings are worth 10.
- Aces are worth either 1 or 11, whichever produces the highest hand value without exceeding 21 when possible.
- A hand exceeding 21 is bust.

A **Blackjack** is a two-card hand consisting of an Ace and a 10-value card. A 21 made with three or more cards is not a Blackjack.

### Starting a round

Each player and the dealer receive two cards.

The dealer's first card is visible, while the second card remains hidden until the dealer's turn.

Players take their turns in order.

### Player actions

During their turn, a player can:

- **Hit:** Draw another card.
- **Stand:** Keep their current hand value and end their turn.

A player's turn ends automatically if they bust or reach 21.

### Dealer's turn

After all players have finished, the dealer reveals the hidden card.

- The dealer draws while their hand value is below 17.
- The dealer stands on all 17s, including soft 17.
- The dealer does not need to draw if every remaining player hand has already busted or has a Blackjack.

### Determining the outcome

Each player's hand is evaluated independently against the dealer's hand.

- **Blackjack:** A natural Blackjack beats any non-Blackjack hand.
- **Push:** If both the player and dealer have Blackjack, the result is a tie.
- **Bust:** A player who exceeds 21 loses.
- **Dealer bust:** A player who has not busted wins if the dealer exceeds 21.
- **Higher hand:** If neither hand busts, the higher total wins.
- **Equal hands:** Equal totals result in a push.

The game does not implement betting or monetary payouts.

## Probability Hints

Probability hints are available in single-player mode.

The probability engine calculates the chances of winning, pushing and losing for both possible actions:

- Hitting once and then following the engine's optimal hit/stand decisions.
- Standing immediately.

The dealer's hidden card is treated as unknown, and the engine uses the remaining unseen cards to calculate the probabilities.

The recommendation maximizes the expected score, where a win is worth 1, a push is worth 0.5 and a loss is worth 0.

The probability engine does not modify the current game state.

## Algorithmic Opponents

The game includes an algorithmic Blackjack opponent that follows a hit/stand basic strategy.

The bot considers the player's hand total, whether the hand is soft, and the dealer's visible card. It does not inspect the dealer's hidden card or the undealt deck.


## Durak Competition Bot

The repository also includes `OscarDurak`, an implementation of the `DurakBot` interface for the course tournament.

The tournament runner supports loading bots from external Python files.


## Project Structure

```text
blackjack/
├── assets/                 # Card images and table backgrounds
├── durak_bot/              # Durak game engine, interface and tournament runner
├── src/
│   ├── classes/            # Cards, decks and hands
│   └── game/
│       ├── gui/             # Graphical interface
│       ├── bot.py           # Blackjack bot
│       ├── probability_engine.py
│       ├── round.py         # Blackjack round logic
│       └── seat.py          # Player seat
├── tests/                  # Unit tests
├── oscar_durak.py          # Durak competition bot
├── run_main.py             # Blackjack entry point
├── README.md
└── PROMPTS.md              # AI tools, prompts and conclusions
```