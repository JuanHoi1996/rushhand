from __future__ import annotations

from rushhand.cards import Card, Rank
from rushhand.combos import Combo, ComboKind, combo_sort_key, legal_plays
from rushhand.state import (
    Action,
    GameState,
    PassAction,
    Phase,
    PlayAction,
    Seat,
    SwapAction,
)


def choose_swap(hand: list[Card], count: int) -> list[Card]:
    """Pick cards to give away: prefer isolated low singles; keep bombs/rocket."""
    by_rank: dict[Rank, list[Card]] = {}
    for c in hand:
        by_rank.setdefault(c.rank, []).append(c)

    protected: set[Card] = set()
    for rank, group in by_rank.items():
        if rank in (Rank.SJOKER, Rank.BJOKER):
            continue
        if len(group) >= 4:
            protected.update(group[:4])
    if Rank.SJOKER in by_rank and Rank.BJOKER in by_rank:
        protected.add(by_rank[Rank.SJOKER][0])
        protected.add(by_rank[Rank.BJOKER][0])

    def discard_score(card: Card) -> tuple:
        group = by_rank[card.rank]
        n = len(group)
        if card in protected:
            return (-1000, 0, int(card.rank))
        if n == 1 and not card.is_joker:
            return (100, -int(card.rank), 0)
        if n == 2:
            return (40, -int(card.rank), 0)
        if n == 3:
            return (10, -int(card.rank), 0)
        if card.is_joker:
            return (-50, int(card.rank), 0)
        return (20, -int(card.rank), 0)

    candidates = sorted(hand, key=discard_score, reverse=True)
    chosen: list[Card] = []
    for card in candidates:
        if card in protected:
            continue
        if card not in chosen:
            chosen.append(card)
        if len(chosen) >= count:
            break

    if len(chosen) < count:
        for card in candidates:
            if card not in chosen:
                chosen.append(card)
            if len(chosen) >= count:
                break
    return chosen[:count]


def choose_play(state: GameState, seat: Seat) -> Action:
    hand = state.hands[seat]
    min_opp = min(
        (len(state.hands[s]) for s in state.config.seats if s != seat),
        default=0,
    )
    plays = legal_plays(hand, state.table)

    if not plays:
        if state.table is None:
            raise RuntimeError("no legal lead — hand empty?")
        return PassAction()

    for combo in plays:
        if len(combo.cards) == len(hand):
            return PlayAction(combo)

    def is_bombish(c: Combo) -> bool:
        return c.kind in (ComboKind.BOMB, ComboKind.ROCKET)

    non_bombs = [c for c in plays if not is_bombish(c)]
    bombs = [c for c in plays if is_bombish(c)]

    if state.table is not None:
        pool = non_bombs if non_bombs else bombs
        if bombs and min_opp <= 2 and not non_bombs:
            pool = bombs
        best = min(pool, key=combo_sort_key)
        return PlayAction(best)

    pool = non_bombs if non_bombs else bombs

    def lead_key(c: Combo) -> tuple:
        if c.kind is ComboKind.STRAIGHT:
            return (0, -len(c.cards), c.key)
        if c.kind is ComboKind.PAIR_STRAIGHT:
            return (1, -len(c.cards), c.key)
        if c.kind is ComboKind.SINGLE:
            return (2, c.key, 0)
        if c.kind is ComboKind.PAIR:
            return (3, c.key, 0)
        if c.kind is ComboKind.TRIPLE:
            return (4, c.key, 0)
        return (9, c.key, 0)

    return PlayAction(min(pool, key=lead_key))


def choose_action(state: GameState, seat: Seat) -> Action:
    if state.phase is Phase.SWAP:
        return SwapAction(tuple(choose_swap(state.hands[seat], state.config.swap_count)))
    if state.phase is Phase.PLAY and state.current is seat:
        return choose_play(state, seat)
    raise RuntimeError(f"AI has no action in phase={state.phase} current={state.current}")
