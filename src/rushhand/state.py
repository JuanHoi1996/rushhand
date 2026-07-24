from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from rushhand.cards import Card
from rushhand.combos import Combo
from rushhand.config import GameConfig


class Phase(StrEnum):
    SWAP = "swap"
    PLAY = "play"
    END = "end"


Seat = int


@dataclass(slots=True)
class GameState:
    config: GameConfig
    phase: Phase
    hands: dict[Seat, list[Card]]
    swap_offers: dict[Seat, list[Card] | None] = field(default_factory=dict)
    current: Seat = 0
    table: Combo | None = None
    table_owner: Seat | None = None
    consecutive_passes: int = 0
    winner: Seat | None = None
    message: str = ""

    def hand(self, seat: Seat) -> list[Card]:
        return self.hands[seat]

    def copy(self) -> GameState:
        return GameState(
            config=self.config,
            phase=self.phase,
            hands={s: list(cards) for s, cards in self.hands.items()},
            swap_offers={
                s: (None if offer is None else list(offer))
                for s, offer in self.swap_offers.items()
            },
            current=self.current,
            table=self.table,
            table_owner=self.table_owner,
            consecutive_passes=self.consecutive_passes,
            winner=self.winner,
            message=self.message,
        )


@dataclass(frozen=True, slots=True)
class SwapAction:
    cards: tuple[Card, ...]


@dataclass(frozen=True, slots=True)
class PlayAction:
    combo: Combo


@dataclass(frozen=True, slots=True)
class PassAction:
    pass


Action = SwapAction | PlayAction | PassAction
