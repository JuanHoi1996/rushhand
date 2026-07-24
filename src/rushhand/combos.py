from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from itertools import combinations

from rushhand.cards import Card, Rank


class ComboKind(StrEnum):
    SINGLE = "single"
    PAIR = "pair"
    TRIPLE = "triple"
    STRAIGHT = "straight"
    PAIR_STRAIGHT = "pair_straight"
    BOMB = "bomb"
    ROCKET = "rocket"


@dataclass(frozen=True, slots=True)
class Combo:
    kind: ComboKind
    cards: tuple[Card, ...]
    # Comparison key: higher wins within same kind (or bomb hierarchy).
    key: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "cards", tuple(sorted(self.cards)))


def _rank_counts(cards: list[Card]) -> Counter[Rank]:
    return Counter(c.rank for c in cards)


def _cards_of_rank(cards: list[Card], rank: Rank, n: int) -> list[Card]:
    picked = [c for c in cards if c.rank is rank][:n]
    if len(picked) != n:
        raise ValueError(f"need {n} of {rank}")
    return picked


def classify(cards: list[Card]) -> Combo | None:
    """Return Combo if `cards` form exactly one legal play, else None."""
    if not cards:
        return None
    cards = sorted(cards)
    n = len(cards)
    ranks = [c.rank for c in cards]
    counts = _rank_counts(cards)

    # Rocket: both jokers
    if n == 2 and set(ranks) == {Rank.SJOKER, Rank.BJOKER}:
        return Combo(ComboKind.ROCKET, tuple(cards), key=1000)

    # No mixing jokers into other multi-card shapes
    if any(c.is_joker for c in cards) and n > 1:
        return None

    if n == 1:
        return Combo(ComboKind.SINGLE, tuple(cards), key=int(ranks[0]))

    if n == 2 and ranks[0] is ranks[1]:
        return Combo(ComboKind.PAIR, tuple(cards), key=int(ranks[0]))

    if n == 3 and len(set(ranks)) == 1:
        return Combo(ComboKind.TRIPLE, tuple(cards), key=int(ranks[0]))

    if n == 4 and len(set(ranks)) == 1:
        return Combo(ComboKind.BOMB, tuple(cards), key=int(ranks[0]))

    # Straight: >=5 consecutive ranks, no 2/jokers, one of each
    if n >= 5 and all(v == 1 for v in counts.values()):
        unique = sorted(counts)
        if Rank.R2 in unique or Rank.SJOKER in unique or Rank.BJOKER in unique:
            return None
        if unique[-1] - unique[0] == n - 1 and len(unique) == n:
            return Combo(ComboKind.STRAIGHT, tuple(cards), key=int(unique[-1]))

    # Pair straight: >=3 consecutive pairs, no 2/jokers
    if n >= 6 and n % 2 == 0 and all(v == 2 for v in counts.values()):
        unique = sorted(counts)
        if Rank.R2 in unique or Rank.SJOKER in unique or Rank.BJOKER in unique:
            return None
        if len(unique) >= 3 and unique[-1] - unique[0] == len(unique) - 1:
            return Combo(ComboKind.PAIR_STRAIGHT, tuple(cards), key=int(unique[-1]))

    return None


def beats(challenger: Combo, table: Combo) -> bool:
    if challenger.kind is ComboKind.ROCKET:
        return True
    if table.kind is ComboKind.ROCKET:
        return False
    if challenger.kind is ComboKind.BOMB and table.kind is not ComboKind.BOMB:
        return True
    if table.kind is ComboKind.BOMB and challenger.kind is not ComboKind.BOMB:
        return False
    if challenger.kind is not table.kind:
        return False
    if challenger.kind in (ComboKind.STRAIGHT, ComboKind.PAIR_STRAIGHT):
        if len(challenger.cards) != len(table.cards):
            return False
    return challenger.key > table.key


def _straight_ranks(min_len: int = 5) -> list[tuple[Rank, ...]]:
    chain = [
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
    ]
    out: list[tuple[Rank, ...]] = []
    for length in range(min_len, len(chain) + 1):
        for i in range(len(chain) - length + 1):
            out.append(tuple(chain[i : i + length]))
    return out


def enumerate_combos(hand: list[Card]) -> list[Combo]:
    """All legal combinations playable from `hand` (may be large)."""
    hand = list(hand)
    by_rank: dict[Rank, list[Card]] = {}
    for c in hand:
        by_rank.setdefault(c.rank, []).append(c)

    combos: list[Combo] = []

    # Singles
    for c in hand:
        combos.append(Combo(ComboKind.SINGLE, (c,), key=int(c.rank)))

    # Pairs / triples / bombs
    for rank, group in by_rank.items():
        if rank in (Rank.SJOKER, Rank.BJOKER):
            continue
        if len(group) >= 2:
            for pair in combinations(group, 2):
                combos.append(Combo(ComboKind.PAIR, pair, key=int(rank)))
        if len(group) >= 3:
            for trip in combinations(group, 3):
                combos.append(Combo(ComboKind.TRIPLE, trip, key=int(rank)))
        if len(group) >= 4:
            combos.append(Combo(ComboKind.BOMB, tuple(group[:4]), key=int(rank)))

    # Rocket
    if Rank.SJOKER in by_rank and Rank.BJOKER in by_rank:
        combos.append(
            Combo(
                ComboKind.ROCKET,
                (by_rank[Rank.SJOKER][0], by_rank[Rank.BJOKER][0]),
                key=1000,
            )
        )

    # Straights
    for ranks in _straight_ranks(5):
        if all(len(by_rank.get(r, [])) >= 1 for r in ranks):
            cards = [_cards_of_rank(by_rank[r], r, 1)[0] for r in ranks]
            combos.append(Combo(ComboKind.STRAIGHT, tuple(cards), key=int(ranks[-1])))

    # Pair straights
    for ranks in _straight_ranks(3):
        if all(len(by_rank.get(r, [])) >= 2 for r in ranks):
            cards: list[Card] = []
            for r in ranks:
                cards.extend(_cards_of_rank(by_rank[r], r, 2))
            combos.append(
                Combo(ComboKind.PAIR_STRAIGHT, tuple(cards), key=int(ranks[-1]))
            )

    # Deduplicate by card multiset identity
    seen: set[tuple[Card, ...]] = set()
    unique: list[Combo] = []
    for combo in combos:
        key = combo.cards
        if key not in seen:
            seen.add(key)
            unique.append(combo)
    return unique


def legal_plays(hand: list[Card], table: Combo | None) -> list[Combo]:
    all_combos = enumerate_combos(hand)
    if table is None:
        return all_combos
    return [c for c in all_combos if beats(c, table)]


def combo_sort_key(combo: Combo) -> tuple:
    """Smaller = prefer when following with minimal cards."""
    kind_order = {
        ComboKind.SINGLE: 0,
        ComboKind.PAIR: 1,
        ComboKind.TRIPLE: 2,
        ComboKind.STRAIGHT: 3,
        ComboKind.PAIR_STRAIGHT: 4,
        ComboKind.BOMB: 5,
        ComboKind.ROCKET: 6,
    }
    return (kind_order[combo.kind], combo.key, len(combo.cards))
