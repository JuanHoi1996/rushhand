from __future__ import annotations

from random import Random

from rushhand.cards import DIAMOND_3, Card, deal_hands, sorted_hand
from rushhand.combos import beats, classify, legal_plays
from rushhand.config import GameConfig
from rushhand.state import (
    Action,
    GameState,
    PassAction,
    Phase,
    PlayAction,
    Seat,
    SwapAction,
)


class IllegalMove(ValueError):
    pass


def next_seat(seat: Seat, num_players: int) -> Seat:
    return (seat + 1) % num_players


def seat_label(state: GameState, seat: Seat) -> str:
    if seat == state.config.human_seat:
        return "你"
    # Relative labels from human's view
    offset = (seat - state.config.human_seat) % state.config.num_players
    if state.config.num_players == 2:
        return "对家"
    if offset == 1:
        return "下家"
    if offset == state.config.num_players - 1:
        return "上家"
    return f"座位{seat}"


def _turn_message(state: GameState, seat: Seat) -> str:
    if seat == state.config.human_seat:
        return "你的回合"
    return f"{seat_label(state, seat)}出牌中"


def _find_starter(hands: dict[Seat, list[Card]], rng: Random) -> Seat:
    for seat, hand in hands.items():
        if DIAMOND_3 in hand:
            return seat
    return rng.choice(list(hands.keys()))


def _empty_swap_offers(config: GameConfig) -> dict[Seat, list[Card] | None]:
    return {s: None for s in config.seats}


def new_game(config: GameConfig | None = None, rng: Random | None = None) -> GameState:
    config = config or GameConfig()
    rng = rng or Random()
    hands = deal_hands(config.num_players, rng)

    if config.swap_enabled:
        return GameState(
            config=config,
            phase=Phase.SWAP,
            hands=hands,
            swap_offers=_empty_swap_offers(config),
            message=f"换牌中：选择 {config.swap_count} 张传给下家",
        )

    starter = _find_starter(hands, rng)
    state = GameState(
        config=config,
        phase=Phase.PLAY,
        hands=hands,
        swap_offers=_empty_swap_offers(config),
        current=starter,
    )
    state.message = _turn_message(state, starter)
    return state


def _remove_cards(hand: list[Card], cards: list[Card] | tuple[Card, ...]) -> list[Card]:
    remaining = list(hand)
    for card in cards:
        try:
            remaining.remove(card)
        except ValueError as exc:
            raise IllegalMove(f"card not in hand: {card.label()}") from exc
    return remaining


def _resolve_swap(state: GameState, rng: Random) -> GameState:
    config = state.config
    n = config.num_players
    # Clockwise: seat i gives offer to seat (i+1)
    new_hands: dict[Seat, list[Card]] = {}
    for seat in config.seats:
        offer = state.swap_offers[seat]
        assert offer is not None
        incoming = state.swap_offers[(seat - 1) % n]
        assert incoming is not None
        kept = _remove_cards(state.hands[seat], offer)
        new_hands[seat] = sorted_hand(kept + list(incoming))

    starter = _find_starter(new_hands, rng)
    new_state = GameState(
        config=config,
        phase=Phase.PLAY,
        hands=new_hands,
        swap_offers=_empty_swap_offers(config),
        current=starter,
        table=None,
        table_owner=None,
        consecutive_passes=0,
        winner=None,
    )
    new_state.message = _turn_message(new_state, starter)
    return new_state


def legal_actions(state: GameState, seat: Seat) -> list[Action]:
    if state.phase is not Phase.PLAY or state.current is not seat:
        return []
    actions: list[Action] = [
        PlayAction(c) for c in legal_plays(state.hands[seat], state.table)
    ]
    if state.table is not None:
        actions.append(PassAction())
    return actions


def apply(
    state: GameState, seat: Seat, action: Action, rng: Random | None = None
) -> GameState:
    rng = rng or Random()
    if state.phase is Phase.END:
        raise IllegalMove("game already ended")

    if state.phase is Phase.SWAP:
        if not isinstance(action, SwapAction):
            raise IllegalMove("expected swap action")
        if state.swap_offers[seat] is not None:
            raise IllegalMove("already submitted swap")
        cards = list(action.cards)
        need = state.config.swap_count
        if len(cards) != need:
            raise IllegalMove(f"must swap exactly {need} cards")
        if len(set(cards)) != need:
            raise IllegalMove("duplicate cards in swap")
        _remove_cards(state.hands[seat], cards)

        new_state = state.copy()
        new_state.swap_offers[seat] = cards
        if all(new_state.swap_offers[s] is not None for s in new_state.config.seats):
            return _resolve_swap(new_state, rng)
        if seat == state.config.human_seat:
            new_state.message = "等待他人换牌…"
        else:
            new_state.message = f"换牌中：选择 {need} 张传给下家"
        return new_state

    if state.current is not seat:
        raise IllegalMove("not your turn")

    if isinstance(action, PassAction):
        if state.table is None:
            raise IllegalMove("cannot pass when leading")
        last_owner = state.table_owner
        new_state = state.copy()
        new_state.consecutive_passes += 1
        if new_state.consecutive_passes >= state.config.passes_to_clear:
            new_state.table = None
            new_state.table_owner = None
            new_state.consecutive_passes = 0
            new_state.current = last_owner if last_owner is not None else seat
            new_state.message = _turn_message(new_state, new_state.current)
            return new_state
        nxt = next_seat(seat, state.config.num_players)
        new_state.current = nxt
        new_state.message = _turn_message(new_state, nxt)
        return new_state

    if not isinstance(action, PlayAction):
        raise IllegalMove("expected play or pass")

    combo = action.combo
    classified = classify(list(combo.cards))
    if (
        classified is None
        or classified.kind is not combo.kind
        or classified.key != combo.key
        or classified.cards != combo.cards
    ):
        raise IllegalMove("invalid combo")

    if state.table is not None and not beats(combo, state.table):
        raise IllegalMove("does not beat table")

    new_hand = _remove_cards(state.hands[seat], combo.cards)
    new_state = state.copy()
    new_state.hands[seat] = sorted_hand(new_hand)
    new_state.table = combo
    new_state.table_owner = seat
    new_state.consecutive_passes = 0

    if not new_hand:
        new_state.phase = Phase.END
        new_state.winner = seat
        if seat == state.config.human_seat:
            new_state.message = "你赢了！"
        else:
            new_state.message = f"{seat_label(state, seat)}赢了…"
        return new_state

    nxt = next_seat(seat, state.config.num_players)
    new_state.current = nxt
    new_state.message = _turn_message(new_state, nxt)
    return new_state
