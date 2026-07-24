from __future__ import annotations

from rushhand.cards import Card, Rank, Suit
from rushhand.combos import ComboKind, beats, classify, legal_plays


def C(rank: Rank, suit: Suit = Suit.SPADE) -> Card:
    return Card(rank, suit)


def test_classify_single_pair_triple_bomb():
    assert classify([C(Rank.R5)]).kind is ComboKind.SINGLE
    assert classify([C(Rank.R5, Suit.HEART), C(Rank.R5, Suit.SPADE)]).kind is ComboKind.PAIR
    trip = [C(Rank.R7, s) for s in (Suit.DIAMOND, Suit.CLUB, Suit.HEART)]
    assert classify(trip).kind is ComboKind.TRIPLE
    bomb = [C(Rank.R9, s) for s in (Suit.DIAMOND, Suit.CLUB, Suit.HEART, Suit.SPADE)]
    assert classify(bomb).kind is ComboKind.BOMB


def test_rocket_and_joker_single():
    rocket = [Card(Rank.SJOKER, Suit.JOKER), Card(Rank.BJOKER, Suit.JOKER)]
    assert classify(rocket).kind is ComboKind.ROCKET
    assert classify([Card(Rank.BJOKER, Suit.JOKER)]).kind is ComboKind.SINGLE
    # joker + normal card invalid
    assert classify([Card(Rank.SJOKER, Suit.JOKER), C(Rank.R5)]) is None


def test_straight_and_rejects_two():
    cards = [C(r) for r in (Rank.R3, Rank.R4, Rank.R5, Rank.R6, Rank.R7)]
    assert classify(cards).kind is ComboKind.STRAIGHT
    bad = [C(r) for r in (Rank.R10, Rank.RJ, Rank.RQ, Rank.RK, Rank.RA, Rank.R2)]
    assert classify(bad) is None


def test_pair_straight():
    cards = [
        C(Rank.R4, Suit.HEART),
        C(Rank.R4, Suit.SPADE),
        C(Rank.R5, Suit.HEART),
        C(Rank.R5, Suit.SPADE),
        C(Rank.R6, Suit.HEART),
        C(Rank.R6, Suit.SPADE),
    ]
    assert classify(cards).kind is ComboKind.PAIR_STRAIGHT


def test_beats_hierarchy():
    single5 = classify([C(Rank.R5)])
    single7 = classify([C(Rank.R7)])
    assert beats(single7, single5)
    assert not beats(single5, single7)

    bomb = classify([C(Rank.R4, s) for s in Suit if s is not Suit.JOKER])
    assert beats(bomb, single7)

    rocket = classify([Card(Rank.SJOKER, Suit.JOKER), Card(Rank.BJOKER, Suit.JOKER)])
    assert beats(rocket, bomb)


def test_legal_plays_follow_same_length_straight():
    hand = [C(r) for r in (Rank.R4, Rank.R5, Rank.R6, Rank.R7, Rank.R8, Rank.R9)]
    table = classify([C(r, Suit.HEART) for r in (Rank.R3, Rank.R4, Rank.R5, Rank.R6, Rank.R7)])
    plays = legal_plays(hand, table)
    assert any(p.kind is ComboKind.STRAIGHT and p.key == int(Rank.R8) for p in plays)
    # length-6 straight should not beat length-5
    assert not any(len(p.cards) == 6 for p in plays if p.kind is ComboKind.STRAIGHT)
