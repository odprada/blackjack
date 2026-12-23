## Tools

* ChatGPT, Claude and Gemini were used in this project both to write parts of the code and to generate some of the assets used for the graphical interface of the game.

## Useful prompts

### 1. Ace-value handling (Claude)

* I asked Claude to provide a solution for handling the cases where aces should have value 1, i.e., when having the ace as 11 would bust the hand. The solution provided handles these cases affecting only the value of the hand, and leaving the cards intact. Additionally, it included a property "is_soft" obtained from the same evaluations, which tells us whether we have any soft aces (and hence a soft hand), that is, any aces with value 11.

* Prompt: "Come up with a possible solution to handle the cases where the value of the aces changes after taking a card, that is, when the value of the ace is cut from 11 to 1."
Code provided to Claude (before updates):

```python
from dataclasses import dataclass
from .card import Card


@dataclass
class Hand:
    """
    Attributes:
        cards: Cards contained in the hand.

    Properties:
        card_number: Number of cards contained in the hand.
        is_blackjack: Indicates whether the hand is a blackjack.
        value: Sum of the values of all the hand's cards.
    """

    cards: list[Card]

    @property
    def card_number(self) -> int:
        return len(self.cards)

    @property
    def is_blackjack(self) -> bool:
        return self.card_number == 2 and self.value == 21

    @property
    def value(self) -> int:
        return sum(x.cardvalue for x in self.cards)

    def __post_init__(self) -> None:
        if self.card_number == 0:
            raise ValueError("Hand cannot be empty.")

    def add_card(self, new_card: Card) -> None:
        """Adds the card to the hand."""
        self.cards.append(new_card) 
```

* Code after Claude's modifications:

```python
from dataclasses import dataclass
from .card import Card


@dataclass
class Hand:
    """
    Attributes:
        cards: Cards contained in the hand.

    Properties:
        card_number: Number of cards contained in the hand.
        is_blackjack: Indicates whether the hand is a blackjack.
        value: Sum of the values of all the hand's cards.
    """

    cards: list[Card]

    @property
    def card_number(self) -> int:
        return len(self.cards)

    @property
    def is_blackjack(self) -> bool:
        return self.card_number == 2 and self.value == 21

    #evaluate function provided by Claude
    def _evaluate(self) -> tuple[int, bool]:
        total = sum(c.cardvalue for c in self.cards)
        soft_aces = sum(1 for c in self.cards if c.rank == 'A')
        while total > 21 and soft_aces > 0:
            total -= 10
            soft_aces -= 1
        return total, soft_aces > 0

    @property
    def value(self) -> int:
        return self._evaluate()[0]

    @property
    def is_soft(self) -> bool:
        return self._evaluate()[1]

    def __post_init__(self) -> None:
        if self.card_number == 0:
            raise ValueError("Hand cannot be empty.")

    def add_card(self, new_card: Card) -> None:
        """Adds the card to the hand."""
        self.cards.append(new_card)
```

* This prompt worked because all that was needed was to implement a simple function, which Claude managed to do both quickly and correctly.
        
### 2. Splitting the GUI file (Claude)

* The GUI file (gui.py) ended up having way too many responsibilities, so I decided it should be split into different files and asked Claude to split it without modifying how the code works.

* Prompt: "Split the GUI into different files which will be inside of a new gui subfolder inside of the game folder and send them to me. The code must remain as unchanged as possible since this is being done only to relieve the load on the gui.py file."

* Claude completed the task following my instructions and provided all the new files as a package.

* The results were good because this task was essentially copying the code that was already written and pasting it into different files, making sure it still works, and while it's a tedious task for a human, AI excels at this type of task.


### 3. Type hints and docstrings (Claude)

* I asked Claude to fill in type hints and docstrings wherever they were missing.

* Prompt: "Access the repository and add type hints and docstrings wherever they're missing. Send me the patch as a zip file so I can review everything."

* Claude successfully added what I asked, and it also added the following: "Please look at these in review, since they go slightly beyond adding annotations:
    round.py: hit and stand each gained an assert that there is an active seat.
    probability_engine.py: I renamed a temporary list variable so it no longer changes type from list to tuple.
    gui/game.py: self.L = L = layout is now two lines.
    GUI mixin classes: they now declare the attributes and methods they get from Game. It's verbose, but mypy needs it."

* This was the prompt that took the longest to complete, because Claude had to go through all the project files. This is a repetitive task and humans can miss some details, and Claude managed to find the missing type hints and docstrings in a shorter time than it would've taken me to.



## Bad prompts

### 1. Round and Seat classes (ChatGPT)

* I asked ChatGPT to split the Round and Seat classes (previously both contained in the Round.py file) into two different files. It did split the classes, but it also modified the code without being asked to.

* LLMs seem to often add features that were not requested, and this time ChatGPT implemented code that wasn't really useful or at least didn't seem so to me.

* To fix it I had to ask it specifically not to modify the features of the code. After the second prompt the task was completed successfully.

### 2. Game mats (ChatGPT, Gemini, Claude)

* I asked different LLMs to generate game mats for different modes of play, and none of them gave good results. To deal with this I obtained the python script for one of the mats Claude provided, and I modified it myself so it fits the project. After this I asked Claude to change the layout for the different amounts of players.

* This prompt seemed to hit some limitations of free models, which don't seem to be so good at generating graphics.


## Conclusions

* AI is good at clearly defined and repetitive tasks, and helps save time with those. It can also generate code it wasn't asked to write, so all the code has to be reviewed thoroughly in order to avoid unwanted lines.

* One major weakness of AI, or at least of thee free models I used during the project, was designing coherent and aesthetically pleasant graphics.


## AI usage volume

* Around 50% of the code was AI-written/assisted, with most of the usage concentrated in the GUI.
