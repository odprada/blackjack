"""Progress of a round over time."""

from typing import TYPE_CHECKING

from ...classes.card import Card
from ...classes.deck import Deck
from ..probability_engine import Advice, ProbabilityEngine
from ..round import Round
from ..seat import Seat
from .config import (
    BOT_THINK_MS,
    DEAL_MS,
    DEAL_STAGGER_MS,
    DEALER_DRAW_MS,
    DEALER_PAUSE_MS,
    FLIP_MS,
)

if TYPE_CHECKING:
    from ..bot import BlackjackBot


class RoundFlowMixin:
    """Dealing, bot turns, dealer turn and probability advice."""

    # Attributes set by Game.__init__, declared here for type checkers.
    state: str
    round: Round | None
    bot: "BlackjackBot"
    bot_ready_at: int | None
    advice: Advice | None
    probability_hints: bool
    num_players: int
    num_human_players: int
    appear: dict[object, int]
    settle_at: int
    reveal_at: int | None
    dealer_ready_at: int
    finished: bool

    @staticmethod
    def is_bot_seat(seat: Seat | None) -> bool:
        """Return whether a seat belongs to an automatically controlled bot."""
        return seat is not None and seat.name.startswith("Bot ")

    def refresh_advice(self) -> None:
        """Recalculate the probability hint for the active player."""
        self.advice = None
        if (
            self.probability_hints
            and self.round
            and not self.round.dealer_turn
            and self.round.active_seat is not None
            and not self.round.active_seat.done
        ):
            try:
                self.advice = ProbabilityEngine(self.round).calculate()
            except ValueError:
                self.advice = None

    def new_round(self, now: int) -> None:
        """Deal a new round and schedule its animation."""
        deck = Deck()
        deck.shuffle()
        self.round = Round(deck, self.num_players)
        for index, seat in enumerate(self.round.seats[self.num_human_players:], start=1):
            seat.name = f"Bot {index}"
        self.bot_ready_at = None

        order: list[Card] = []
        for i in range(2):
            for seat in self.round.seats:
                order.append(seat.hand.cards[i])
            order.append(self.round.dealer_hand.cards[i])
        self.appear = {card: now + k * DEAL_STAGGER_MS for k, card in enumerate(order)}
        self.settle_at = now + (len(order) - 1) * DEAL_STAGGER_MS + DEAL_MS
        self.reveal_at = None
        self.dealer_ready_at = 0
        self.finished = False
        self.refresh_advice()

    def update(self, now: int) -> None:
        """Advance bot turns and the dealer's turn according to the clock."""
        if self.state != "table" or not self.round:
            return
        r = self.round

        if not r.dealer_turn and self.is_bot_seat(r.active_seat):
            if self.bot_ready_at is None:
                self.bot_ready_at = max(now, self.settle_at) + BOT_THINK_MS
            elif now >= self.bot_ready_at:
                action = self.bot.choose_action(r)
                if action == "hit":
                    r.hit()
                else:
                    r.stand()
                self.bot_ready_at = None
                self.refresh_advice()
        else:
            self.bot_ready_at = None

        if r.dealer_turn and self.reveal_at is None and now >= self.settle_at:
            self.reveal_at = now
            self.dealer_ready_at = now + FLIP_MS + DEALER_PAUSE_MS
        if self.reveal_at is not None:
            if r.dealer_must_draw and now >= self.dealer_ready_at:
                r.dealer_step()
                self.dealer_ready_at = now + DEALER_DRAW_MS
            self.finished = r.is_over and now >= self.reveal_at + FLIP_MS
