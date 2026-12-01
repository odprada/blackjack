## Tools

* ChatGPT, Claude and Gemini were used for this project.

## Useful prompts

### 1. Ace value handling (provided by Claude)

* I asked Claude to provide a solution for handling the cases where the A cards should have value 1, i.e., when having the ace as 11 would bust the hand. The solution provided handles these cases affecting only the value of the hand, and leaving the card's attributes intact. Aditionally, it included an attribute "is_soft" obtained from the same evaluations, which tells us whether we have any soft aces (and hence a soft hand), that is, any aces with value 11.

```python
def _evaluate(self) -> tuple[int, bool]:
        total = sum(c.cardvalue for c in self.cards)
        soft_aces = sum(1 for c in self.cards if c.rank == 'A')
        while total > 21 and soft_aces > 0:
            total -= 10
            soft_aces -= 1
        return total, soft_aces > 0
```
        
### 2. Tests (provided by Claude).

* I asked Claude to provide tests for all classes using pytest, which helped spotting edge cases that would have been hard for me to spot manually.

### 3. Fixing constants (by Claude).

* I asked Claude to take all constants out of the main code so that they sit at module level.

### 4. Adding type hints.

* I asked Gemini to add type hints to new functions.


## Bad prompts

### 1. Round and Seat classes.

* I asked ChatGPT to split the Round and Seat classes (previously both contained in the Round.py file) into two different files. It did split the classes, but it also modified the code without being asked to.

### 2. Generating specific mats that suit the game implementation.

* I asked different LLMs to generate game mats for different modes of play, and none of them gave good results. To deal with this I generated one mat with python and used it for every mode, only changing the details through the pygame GUI.

## AI usage volume

* Around 50% of the code was AI-written/assisted, with most of the volume concentrated in the GUI (pygame).