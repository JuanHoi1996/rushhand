from __future__ import annotations

from random import Random

from rushhand.ai import choose_action, choose_swap
from rushhand.cards import DIAMOND_3, Card, Rank, Suit, deal, deal_hands
from rushhand.combos import classify
from rushhand.config import GameConfig
from rushhand.engine import IllegalMove, apply, new_game
from rushhand.state import PassAction, Phase, PlayAction, SwapAction


def test_deal_2_and_3():
    h2 = deal_hands(2, Random(0))
    assert len(h2) == 2 and all(len(h) == 27 for h in h2.values())
    assert len(set(h2[0] + h2[1])) == 54

    h3 = deal_hands(3, Random(1))
    assert len(h3) == 3 and all(len(h) == 18 for h in h3.values())
    assert len(set(h3[0] + h3[1] + h3[2])) == 54


def test_deal_legacy_tuple():
    a, b = deal(Random(2))
    assert len(a) == 27 and len(b) == 27


def test_three_player_swap_clockwise():
    rng = Random(10)
    cfg = GameConfig(num_players=3, swap_enabled=True)
    state = new_game(cfg, rng)
    assert state.phase is Phase.SWAP
    assert all(len(state.hands[s]) == 18 for s in cfg.seats)

    offers = {}
    for seat in cfg.seats:
        offers[seat] = tuple(choose_swap(state.hands[seat], cfg.swap_count))
        state = apply(state, seat, SwapAction(offers[seat]), rng)

    assert state.phase is Phase.PLAY
    # Each seat received previous seat's offer
    for seat in cfg.seats:
        incoming = offers[(seat - 1) % 3]
        for card in incoming:
            assert card in state.hands[seat]


def test_two_player_one_pass_clears():
    cfg = GameConfig(num_players=2, swap_enabled=False)
    state = new_game(cfg, Random(3))
    # Force play state with table
    from rushhand.state import GameState

    state = GameState(
        config=cfg,
        phase=Phase.PLAY,
        hands={
            0: [Card(Rank.R5, Suit.SPADE), Card(Rank.R9, Suit.HEART)],
            1: [Card(Rank.R6, Suit.SPADE), Card(Rank.R3, Suit.DIAMOND)],
        },
        swap_offers={0: None, 1: None},
        current=0,
        table=classify([Card(Rank.R4, Suit.CLUB)]),
        table_owner=1,
    )
    state = apply(state, 0, PassAction())
    assert state.table is None
    assert state.current == 1


def test_three_player_two_passes_clear():
    cfg = GameConfig(num_players=3, swap_enabled=False)
    from rushhand.state import GameState

    state = GameState(
        config=cfg,
        phase=Phase.PLAY,
        hands={
            0: [Card(Rank.R8, Suit.SPADE)],
            1: [Card(Rank.R6, Suit.HEART)],
            2: [Card(Rank.R7, Suit.CLUB)],
        },
        swap_offers={0: None, 1: None, 2: None},
        current=1,
        table=classify([Card(Rank.R4, Suit.DIAMOND)]),
        table_owner=0,
        consecutive_passes=0,
    )
    state = apply(state, 1, PassAction())
    assert state.table is not None
    assert state.consecutive_passes == 1
    assert state.current == 2
    state = apply(state, 2, PassAction())
    assert state.table is None
    assert state.current == 0


def test_swap_and_diamond3_lead():
    rng = Random(1)
    cfg = GameConfig(num_players=2, swap_enabled=True)
    state = new_game(cfg, rng)
    for seat in cfg.seats:
        cards = choose_swap(state.hands[seat], cfg.swap_count)
        state = apply(state, seat, SwapAction(tuple(cards)), rng)
    assert state.phase is Phase.PLAY
    holders = [s for s in cfg.seats if DIAMOND_3 in state.hands[s]]
    if holders:
        assert state.current == holders[0]


def test_win_by_emptying_hand():
    cfg = GameConfig(num_players=2, swap_enabled=False)
    from rushhand.state import GameState

    human = [Card(Rank.R8, Suit.SPADE)]
    state = GameState(
        config=cfg,
        phase=Phase.PLAY,
        hands={
            0: list(human),
            1: [Card(Rank.R3, Suit.DIAMOND), Card(Rank.R4, Suit.HEART)],
        },
        swap_offers={0: None, 1: None},
        current=0,
        table=None,
    )
    state = apply(state, 0, PlayAction(classify(human)))
    assert state.phase is Phase.END
    assert state.winner == 0


def test_rocket_beats_bomb():
    cfg = GameConfig(num_players=2, swap_enabled=False)
    from rushhand.state import GameState

    bomb_cards = [Card(Rank.R5, s) for s in (Suit.DIAMOND, Suit.CLUB, Suit.HEART, Suit.SPADE)]
    rocket = [Card(Rank.SJOKER, Suit.JOKER), Card(Rank.BJOKER, Suit.JOKER)]
    state = GameState(
        config=cfg,
        phase=Phase.PLAY,
        hands={0: list(rocket), 1: [Card(Rank.R3, Suit.DIAMOND)]},
        swap_offers={0: None, 1: None},
        current=0,
        table=classify(bomb_cards),
        table_owner=1,
    )
    state = apply(state, 0, PlayAction(classify(rocket)))
    assert state.winner == 0


def test_illegal_swap_count():
    cfg = GameConfig(num_players=3, swap_enabled=True)
    state = new_game(cfg, Random(2))
    bad = SwapAction(tuple(state.hands[0][:2]))
    try:
        apply(state, 0, bad)
        assert False, "expected IllegalMove"
    except IllegalMove:
        pass


def test_ai_swap_count_matches_config():
    hands = deal_hands(3, Random(3))
    chosen = choose_swap(hands[0], 3)
    assert len(chosen) == 3


def test_three_ai_self_play_finishes():
    rng = Random(42)
    cfg = GameConfig(num_players=3, swap_enabled=True)
    state = new_game(cfg, rng)
    for seat in cfg.seats:
        state = apply(state, seat, choose_action(state, seat), rng)
    steps = 0
    while state.phase is Phase.PLAY and steps < 800:
        state = apply(state, state.current, choose_action(state, state.current), rng)
        steps += 1
    assert state.phase is Phase.END
    assert state.winner in (0, 1, 2)


def test_no_swap_starts_in_play():
    cfg = GameConfig(num_players=3, swap_enabled=False)
    state = new_game(cfg, Random(7))
    assert state.phase is Phase.PLAY
    assert all(len(state.hands[s]) == 18 for s in cfg.seats)
