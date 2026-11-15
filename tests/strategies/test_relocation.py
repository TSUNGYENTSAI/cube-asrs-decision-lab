from dataclasses import replace

from asrs.strategies.contracts import Candidate, DecisionContext
from asrs.strategies.relocation import Nearest, Emptiest, Random


def context(candidates):
    return DecisionContext(0, 0, "B00", "B03", "S0", {}, tuple(candidates))


def test_nearest_and_emptiest_make_different_choices_with_explicit_tie_breaks():
    decision = context(
        [
            Candidate("S8", free=3, distance=4, rank=8),
            Candidate("S6", free=1, distance=2, rank=6),
            Candidate("S4", free=1, distance=2, rank=4),
        ]
    )
    assert Nearest()(decision) == "S4"  # Same distance as S6; lower rank wins.
    assert Emptiest()(decision) == "S8"  # More room, even though farther away.
    equal_space = replace(
        decision, candidates=tuple(replace(c, free=3) for c in decision.candidates)
    )
    assert Emptiest()(equal_space) == "S4"  # Then distance, then rank.


def test_random_has_an_independent_reproducible_stream_per_instance():
    decision = context(
        [Candidate(f"S{i}", free=1, distance=i, rank=i) for i in range(1, 9)]
    )
    first, second = Random(7), Random(7)
    a, b = [], []
    for _ in range(30):
        a.append(first(decision))
        b.append(second(decision))
    assert a == b
    assert len(set(a)) > 1
    assert set(a) <= set(decision.legal_candidates)
    other = Random(8)
    assert a != [other(decision) for _ in range(30)]
