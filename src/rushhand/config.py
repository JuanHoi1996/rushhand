from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GameConfig:
    num_players: int = 3
    swap_enabled: bool = True
    human_seat: int = 0

    def __post_init__(self) -> None:
        if self.num_players not in (2, 3):
            raise ValueError("num_players must be 2 or 3")
        if not (0 <= self.human_seat < self.num_players):
            raise ValueError("human_seat out of range")

    @property
    def swap_count(self) -> int:
        return 3 if self.num_players == 3 else 5

    @property
    def passes_to_clear(self) -> int:
        return self.num_players - 1

    @property
    def seats(self) -> range:
        return range(self.num_players)
