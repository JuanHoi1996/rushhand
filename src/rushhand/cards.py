from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum
from random import Random


class Suit(StrEnum):
    DIAMOND = "D"
    CLUB = "C"
    HEART = "H"
    SPADE = "S"
    JOKER = "J"


class Rank(IntEnum):
    R3 = 3
    R4 = 4
    R5 = 5
    R6 = 6
    R7 = 7
    R8 = 8
    R9 = 9
    R10 = 10
    RJ = 11
    RQ = 12
    RK = 13
    RA = 14
    R2 = 15
    SJOKER = 16  # 小王
    BJOKER = 17  # 大王


RANK_LABEL: dict[Rank, str] = {
    Rank.R3: "3",
    Rank.R4: "4",
    Rank.R5: "5",
    Rank.R6: "6",
    Rank.R7: "7",
    Rank.R8: "8",
    Rank.R9: "9",
    Rank.R10: "10",
    Rank.RJ: "J",
    Rank.RQ: "Q",
    Rank.RK: "K",
    Rank.RA: "A",
    Rank.R2: "2",
    Rank.SJOKER: "小王",
    Rank.BJOKER: "大王",
}

SUIT_LABEL: dict[Suit, str] = {
    Suit.DIAMOND: "♦",
    Suit.CLUB: "♣",
    Suit.HEART: "♥",
    Suit.SPADE: "♠",
    Suit.JOKER: "",
}

SUIT_COLOR: dict[Suit, str] = {
    Suit.DIAMOND: "#c0392b",
    Suit.CLUB: "#1a1a1a",
    Suit.HEART: "#c0392b",
    Suit.SPADE: "#1a1a1a",
    Suit.JOKER: "#6c3483",
}


@dataclass(frozen=True, order=True, slots=True)
class Card:
    rank: Rank
    suit: Suit

    def label(self) -> str:
        if self.suit is Suit.JOKER:
            return RANK_LABEL[self.rank]
        return f"{SUIT_LABEL[self.suit]}{RANK_LABEL[self.rank]}"

    @property
    def is_joker(self) -> bool:
        return self.suit is Suit.JOKER


def full_deck() -> list[Card]:
    cards: list[Card] = [
        Card(rank, suit)
        for suit in (Suit.DIAMOND, Suit.CLUB, Suit.HEART, Suit.SPADE)
        for rank in (
            Rank.R3,
            Rank.R4,
            Rank.R5,
            Rank.R6,
            Rank.R7,
            Rank.R8,
            Rank.R9,
            Rank.R10,
            Rank.RJ,
            Rank.RQ,
            Rank.RK,
            Rank.RA,
            Rank.R2,
        )
    ]
    cards.append(Card(Rank.SJOKER, Suit.JOKER))
    cards.append(Card(Rank.BJOKER, Suit.JOKER))
    return cards


def sorted_hand(cards: list[Card]) -> list[Card]:
    return sorted(cards, key=lambda c: (c.rank, c.suit))


def deal_hands(num_players: int, rng: Random | None = None) -> dict[int, list[Card]]:
    """Split full 54-card deck evenly (2→27 each, 3→18 each)."""
    if 54 % num_players != 0:
        raise ValueError(f"cannot deal 54 cards to {num_players} players")
    rng = rng or Random()
    deck = full_deck()
    rng.shuffle(deck)
    per = 54 // num_players
    return {i: sorted_hand(deck[i * per : (i + 1) * per]) for i in range(num_players)}


def deal(rng: Random | None = None) -> tuple[list[Card], list[Card]]:
    """Backward-compatible 2-player deal."""
    hands = deal_hands(2, rng)
    return hands[0], hands[1]


DIAMOND_3 = Card(Rank.R3, Suit.DIAMOND)
