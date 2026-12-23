# Blackjack

A Blackjack game with a graphical interface, built with Python and [pygame-ce](https://github.com/pygame-community/pygame-ce), the community edition of pygame. Up to four seats, filled by human players and algorithmic bots, play against the dealer.

## Features

* One to four seats at the table, with at least one human player.
* Human players take turns on the same computer.
* Algorithmic bots that follow a hit/stand basic strategy.
* Optional probability hints in single-player games.
* Animated dealing and card flips.

## Getting Started

### Requirements

* Python 3.10 or newer (developed and tested with Python 3.14)
* pygame-ce (the community fork of pygame; it is still imported as `pygame`)

### Installation

```bash
git clone https://github.com/odprada/blackjack.git
cd blackjack

python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

pip install pygame-ce
```

Install `pygame-ce` only. Having the original `pygame` installed next to it can cause conflicts, since both provide the same `pygame` module.

### Running the game

Run this from the repository root:

```bash
python run_main.py
```

## How to Play

### Setting up the table

The game opens on the setup screen. Use the `+` and `-` buttons to choose the number of human players and bots (four seats in total at most), then press **Start**. **Reset** returns to one human and no bots.

With one human and no bots, you then choose a single-player mode:

* **Standard**: a normal game.
* **Probability hints**: shows the chances of winning and of a push for Hit and for Stand, with a suggested action.

### Controls

| Screen | Key | Action |
|--------|-----|--------|
| Setup | `Enter` | Start |
| Single-player mode | `1` | Standard |
| Single-player mode | `2` | Probability hints |
| Single-player mode | `Esc` | Back to setup |
| Table | `H` | Hit |
| Table | `S` | Stand |
| Table | `N` | New round (once the current round is over) |
| Table | `M` | Back to setup |

Every action on the table and in the menus also has an on-screen button.

The window size adapts to your screen. To set the scale yourself, set the `BLACKJACK_SCALE` environment variable, for example `BLACKJACK_SCALE=1.2 python run_main.py`.

## Rules

### Cards

* Standard 52-card deck, shuffled anew each round.
* Cards 2–10 have their face value.
* J, Q, and K are worth 10.
* An Ace is worth 1 or 11, whichever gives the hand the highest value without exceeding 21 when possible.
* A hand consisting of an Ace and a 10-value card is a **Blackjack**.
* A hand exceeding 21 **busts**.
* A 21 made with three or more cards